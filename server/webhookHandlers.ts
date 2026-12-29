import type Stripe from 'stripe';

import { storage } from './storage';
import { db } from './db';
import { sql } from 'drizzle-orm';
import { getUncachableStripeClient } from './stripeClient';

export class WebhookHandlers {
  static async processWebhook(payload: Buffer, signature: string): Promise<Stripe.Event> {
    if (!Buffer.isBuffer(payload)) {
      throw new Error(
        'STRIPE WEBHOOK ERROR: Payload must be a Buffer. ' +
        'Received type: ' + typeof payload + '. ' +
        'Ensure webhook route is registered BEFORE app.use(express.json()).'
      );
    }

    const webhookSecret = process.env.STRIPE_WEBHOOK_SECRET;
    if (!webhookSecret) throw new Error('STRIPE_WEBHOOK_SECRET is not configured.');
    const stripe = await getUncachableStripeClient();
    const event = stripe.webhooks.constructEvent(payload, signature, webhookSecret);
    await storage.upsertSetting('stripe_last_webhook_event', {
      id: event.id,
      type: event.type,
      created: event.created,
      livemode: event.livemode,
      processedAt: new Date().toISOString(),
    });

    // Only signed provider events can move a sales packet into settled revenue.
    const object = event.data.object as unknown as Record<string, any>;
    const packetId = typeof object.metadata?.sale_packet_id === 'string'
      ? object.metadata.sale_packet_id
      : null;
    if (packetId && ['checkout.session.completed', 'payment_intent.succeeded', 'invoice.paid'].includes(event.type)) {
      const amount = event.type === 'checkout.session.completed'
        ? Number(object.amount_total)
        : event.type === 'payment_intent.succeeded'
          ? Number(object.amount_received)
          : Number(object.amount_paid);
      const currency = typeof object.currency === 'string' ? object.currency.toUpperCase() : '';
      const paid = event.type !== 'checkout.session.completed' || object.payment_status === 'paid';
      const selected = await db.execute(sql`
        SELECT id, total_amount_minor, currency, packet
        FROM sales_action_packets
        WHERE id = ${packetId}::uuid
        LIMIT 1
      `);
      const sale = selected.rows[0] as { id: string; total_amount_minor: number | string; currency: string; packet?: Record<string, unknown> } | undefined;
      if (sale) {
        const amountMatches = Number(sale.total_amount_minor) === amount
          && String(sale.currency).trim().toUpperCase() === currency;
        const matches = paid && amountMatches;
        const eventStatus = matches
          ? 'verified_payment'
          : !paid && amountMatches
            ? 'awaiting_payment'
            : 'reconciliation_exception';
        await db.execute(sql`
          INSERT INTO sales_action_events (
            packet_id, provider, provider_event_id, event_type, event_status,
            amount_minor, currency, livemode, evidence
          ) VALUES (
            ${packetId}::uuid, 'stripe', ${event.id}, ${event.type},
            ${eventStatus},
            ${Number.isFinite(amount) ? amount : null}, ${currency || null},
            ${event.livemode}, ${JSON.stringify({ stripeObjectId: object.id, paid, eventCreated: event.created, opportunityId: typeof sale.packet?.opportunityId === 'string' ? sale.packet.opportunityId : null })}::jsonb
          )
          ON CONFLICT (provider_event_id) DO NOTHING
        `);
        if (eventStatus === 'reconciliation_exception') {
          await db.execute(sql`
            INSERT INTO sales_action_reconciliation_exceptions (
              provider, provider_event_id, event_type, packet_id, opportunity_id,
              livemode, reason, evidence
            ) VALUES (
              'stripe', ${event.id}, ${event.type}, ${packetId}::uuid,
              ${typeof sale.packet?.opportunityId === 'string' ? sale.packet.opportunityId : null},
              ${event.livemode}, 'Signed payment event did not reconcile to the approved packet amount/currency or paid state',
              ${JSON.stringify({ stripeObjectId: object.id, amount, currency, paid })}::jsonb
            )
            ON CONFLICT (provider_event_id) DO NOTHING
          `);
        }
        if (matches) {
          await db.execute(sql`
            UPDATE sales_action_packets
            SET payment_status = 'settled', approval_status = 'settled',
                updated_at = NOW()
            WHERE id = ${packetId}::uuid
              AND payment_status IN ('pending', 'settled')
          `);
        } else if (eventStatus === 'reconciliation_exception') {
          await db.execute(sql`
            UPDATE sales_action_packets
            SET payment_status = 'reconciliation_exception', updated_at = NOW()
            WHERE id = ${packetId}::uuid
          `);
        }
      }
    }

    // Signed Stripe refund events update the same immutable settlement ledger.
    // amount_refunded is cumulative for a Charge, so consumers must use MAX per
    // packet rather than summing successive charge.refunded snapshots.
    if (event.type === 'charge.refunded') {
      const paymentIntentId = typeof object.payment_intent === 'string'
        ? object.payment_intent
        : typeof object.payment_intent?.id === 'string'
          ? object.payment_intent.id
          : null;
      const refundedMinor = Number(object.amount_refunded);
      const refundCurrency = typeof object.currency === 'string' ? object.currency.toUpperCase() : '';
      if (paymentIntentId) {
        const existingPacketResult = await db.execute(sql`
          SELECT p.id
          FROM sales_action_packets p
          JOIN sales_action_events e ON e.packet_id = p.id
          WHERE e.provider = 'stripe'
            AND e.event_status = 'verified_payment'
            AND e.event_type = 'payment_intent.succeeded'
            AND e.evidence->>'stripeObjectId' = ${paymentIntentId}
          ORDER BY e.created_at DESC
          LIMIT 1
        `);
        let refundPacketId = typeof object.metadata?.sale_packet_id === 'string' ? object.metadata.sale_packet_id : String(existingPacketResult.rows[0]?.id || '');
        if (!refundPacketId) {
          const paymentIntent = await stripe.paymentIntents.retrieve(paymentIntentId);
          refundPacketId = typeof paymentIntent.metadata?.sale_packet_id === 'string' ? paymentIntent.metadata.sale_packet_id : '';
        }
        const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
        const refundPacketResult = uuidPattern.test(refundPacketId) ? await db.execute(sql`
          SELECT id, total_amount_minor, currency, packet
          FROM sales_action_packets
          WHERE id = ${refundPacketId}::uuid
          LIMIT 1
        `) : { rows: [] };
        const refundPacket = refundPacketResult.rows[0] as {
          id: string; total_amount_minor: number | string; currency: string; packet?: Record<string, unknown>;
        } | undefined;
        if (refundPacket) {
          const amountValid = Number.isSafeInteger(refundedMinor) && refundedMinor > 0;
          const currencyMatches = Boolean(refundCurrency) && refundPacket.currency.toUpperCase() === refundCurrency;
          const refundMatchesSale = amountValid && currencyMatches && refundedMinor <= Number(refundPacket.total_amount_minor);
          const opportunityId = typeof refundPacket.packet?.opportunityId === 'string' ? refundPacket.packet.opportunityId : null;
          await db.execute(sql`
            INSERT INTO sales_action_events (
              packet_id, provider, provider_event_id, event_type, event_status,
              amount_minor, currency, livemode, evidence
            ) VALUES (
              ${refundPacket.id}::uuid, 'stripe', ${event.id}, ${event.type},
              ${refundMatchesSale ? 'refund_verified' : 'reconciliation_exception'},
              ${amountValid ? refundedMinor : null}, ${refundCurrency || null}, ${event.livemode},
              ${JSON.stringify({
                stripeObjectId: object.id,
                paymentIntentId,
                amountRefundedCumulative: amountValid ? refundedMinor : null,
                opportunityId,
                eventCreated: event.created,
              })}::jsonb
            )
            ON CONFLICT (provider_event_id) DO NOTHING
          `);
          if (!refundMatchesSale) {
            await db.execute(sql`
              INSERT INTO sales_action_reconciliation_exceptions (
                provider, provider_event_id, event_type, packet_id, opportunity_id,
                livemode, reason, evidence
              ) VALUES (
                'stripe', ${event.id}, ${event.type}, ${refundPacket.id}::uuid,
                ${opportunityId}, ${event.livemode},
                'Signed refund event did not reconcile to the approved sale amount or currency',
                ${JSON.stringify({ stripeObjectId: object.id, paymentIntentId, refundedMinor, refundCurrency })}::jsonb
              )
              ON CONFLICT (provider_event_id) DO NOTHING
            `);
          } else {
            const fullRefund = refundedMinor >= Number(refundPacket.total_amount_minor);
            await db.execute(sql`
              UPDATE sales_action_packets
              SET payment_status = ${fullRefund ? 'refunded' : 'partially_refunded'},
                  updated_at = NOW()
              WHERE id = ${refundPacket.id}::uuid
                AND payment_status IN ('pending', 'settled', 'partially_refunded', 'refunded')
            `);
          }
        }
      }
    }
    return event;
  }
}

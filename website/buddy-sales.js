(() => {
  const byId = (id) => document.getElementById(id);
  const money = (minor, currency) => new Intl.NumberFormat(undefined, { style: "currency", currency }).format(Number(minor) / 100);
  const status = (message) => { byId("buddy-sales-status").textContent = message; };
  let currentPacket = null;

  byId("buddy-sales-open")?.addEventListener("click", () => {
    const panel = byId("buddy-sales-form");
    panel.hidden = !panel.hidden;
  });

  byId("buddy-sales-preview")?.addEventListener("click", async () => {
    currentPacket = null;
    byId("buddy-sales-approval").hidden = true;
    const token = byId("buddy-sales-token").value;
    const quantity = Number(byId("buddy-sales-quantity").value);
    const unitPriceMinor = Number(byId("buddy-sales-unit-price").value);
    const taxAmountMinor = Number(byId("buddy-sales-tax").value || 0);
    const totalAmountMinor = quantity * unitPriceMinor + taxAmountMinor;
    const payload = {
      merchantId: byId("buddy-sales-merchant").value.trim(),
      actionType: "generate_payment_link",
      customer: { email: byId("buddy-sales-email").value.trim() },
      lineItems: [{
        sku: byId("buddy-sales-sku").value.trim(),
        description: byId("buddy-sales-description").value.trim(),
        quantity,
        unitPriceMinor
      }],
      currency: byId("buddy-sales-currency").value,
      taxAmountMinor,
      totalAmountMinor,
      processorFeeAmountMinor: Number(byId("buddy-sales-fee").value),
      processorFeeBasis: byId("buddy-sales-fee-basis").value.trim(),
      provider: "stripe"
    };
    if (!token) return status("Enter the owner billing token to prepare a sales packet.");
    if (!Number.isSafeInteger(totalAmountMinor)) return status("Check quantity and amounts; total is outside the supported range.");
    status("Preparing preview. No payment provider will be contacted.");
    try {
      const response = await fetch("/api/sales/packets/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Sales preview failed.");
      currentPacket = result.packet;
      byId("buddy-sales-preview-summary").textContent =
        `Recipient: ${payload.customer.email}\n` +
        `Item: ${payload.lineItems[0].description} (SKU ${payload.lineItems[0].sku})\n` +
        `Quantity: ${quantity}\nSubtotal: ${money(currentPacket.subtotalMinor, payload.currency)}\n` +
        `Tax: ${money(taxAmountMinor, payload.currency)}\nTotal to charge: ${money(totalAmountMinor, payload.currency)}\n` +
        `Estimated processor fee (merchant estimate): ${money(payload.processorFeeAmountMinor, payload.currency)}\n` +
        `Fee basis: ${payload.processorFeeBasis}\nApproval status: ${currentPacket.approvalStatus}`;
      byId("buddy-sales-approval").hidden = false;
      status("Review every detail. Nothing has been sent or charged.");
    } catch (error) {
      status(error instanceof Error ? error.message : "Sales preview failed.");
    }
  });

  byId("buddy-sales-approve")?.addEventListener("click", async () => {
    if (!currentPacket) return status("Create and review a preview first.");
    const token = byId("buddy-sales-token").value;
    if (!window.confirm("Approve this exact sales packet and create its Stripe payment link? No card will be charged by creating the link.")) return;
    status("Submitting the exact approved packet…");
    try {
      const response = await fetch(`/api/sales/packets/${encodeURIComponent(currentPacket.packetId)}/approve-and-send`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ approvalDigest: currentPacket.approvalDigest })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Approval was not accepted.");
      byId("buddy-sales-approval").hidden = true;
      const link = byId("buddy-sales-payment-link");
      link.href = result.paymentUrl;
      link.hidden = false;
      status("Payment link created after owner approval. Revenue remains pending until Stripe confirms payment.");
      currentPacket = null;
    } catch (error) {
      status(error instanceof Error ? error.message : "Payment link creation failed.");
    }
  });
})();

import test from 'node:test';
import assert from 'node:assert/strict';
import { searchDuffelFlights, refreshDuffelFlightOffer } from '../src/travel-duffel.js';

const future = '2099-01-01T12:00:00Z';
const offer = {
  id: 'off_123abc', total_amount: '450.00', total_currency: 'USD',
  base_amount: '400.00', tax_amount: '50.00', expires_at: future,
  live_mode: true, owner: { name: 'Example Airline' },
  slices: [{ origin: { iata_code: 'JFK' }, destination: { iata_code: 'MCO' }, segments: [{
    operating_carrier: { name: 'Example Operating Carrier' }, operating_carrier_flight_number: 'EX123',
    origin: { iata_code: 'JFK' }, destination: { iata_code: 'MCO' },
    departing_at: future, arriving_at: future
  }]}],
  passengers: [{ id: 'pas_123', cabin_class: 'economy', baggages: [{ type: 'checked', quantity: 1 }] }],
  available_services: [{ id: 'ase_123', type: 'baggage', total_amount: '35.00', total_currency: 'USD', maximum_quantity: 1 }]
};

test('Duffel search returns live flight fares without booking or implying all-in pricing', async () => {
  const prior = process.env.DUFFEL_READONLY_ACCESS_TOKEN;
  process.env.DUFFEL_READONLY_ACCESS_TOKEN = 'test-readonly-token';
  try {
    let request;
    const result = await searchDuffelFlights({
      origin: 'JFK', destination: 'MCO', departure_date: '2098-03-10',
      return_date: '2098-03-17', adults: 2, child_ages: [8], cabin_class: 'economy',
      max_connections: 1
    }, { fetchImpl: async (url, options) => {
      request = { url, options };
      return new Response(JSON.stringify({ data: { id: 'orq_123', live_mode: true, offers: [offer] } }), { status: 200 });
    }});
    assert.equal(result.ok, true);
    assert.equal(result.offers.length, 1);
    assert.equal(result.offers[0].total_amount, 450);
    assert.equal(result.offers[0].operating_carriers[0], 'Example Operating Carrier');
    assert.equal(result.offers[0].quote_completeness, 'flight_fare_only_addons_and_ground_costs_not_all_in');
    assert.equal(result.booking_executed, false);
    assert.equal(result.payment_executed, false);
    assert.equal(request.options.headers['Duffel-Version'], 'v2');
    assert.equal(JSON.parse(request.options.body).data.passengers.length, 3);
  } finally {
    if (prior === undefined) delete process.env.DUFFEL_READONLY_ACCESS_TOKEN;
    else process.env.DUFFEL_READONLY_ACCESS_TOKEN = prior;
  }
});

test('Duffel search rejects invalid trip constraints before making a request', async () => {
  const result = await searchDuffelFlights({ origin: 'JFK', destination: 'JFK', departure_date: 'yesterday' }, {
    fetchImpl: async () => { throw new Error('must not call provider'); }
  });
  assert.equal(result.ok, false);
  assert.ok(result.errors.length > 0);
});

test('Duffel offer refresh returns currently priced services and never books', async () => {
  const prior = process.env.DUFFEL_READONLY_ACCESS_TOKEN;
  process.env.DUFFEL_READONLY_ACCESS_TOKEN = 'test-readonly-token';
  try {
    const result = await refreshDuffelFlightOffer('off_123abc', {
      fetchImpl: async (url, options) => {
        assert.match(url, /return_available_services=true/);
        assert.equal(options.method, 'GET');
        return new Response(JSON.stringify({ data: offer }), { status: 200 });
      }
    });
    assert.equal(result.ok, true);
    assert.equal(result.offer.available_services[0].total_amount, 35);
    assert.equal(result.booking_executed, false);
  } finally {
    if (prior === undefined) delete process.env.DUFFEL_READONLY_ACCESS_TOKEN;
    else process.env.DUFFEL_READONLY_ACCESS_TOKEN = prior;
  }
});

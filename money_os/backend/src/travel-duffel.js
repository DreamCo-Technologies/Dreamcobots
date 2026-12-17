const API = 'https://api.duffel.com';
const VERSION = 'v2';

function parseMoney(value) {
  const n = Number(value);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

function validateTrip(input) {
  const errors = [];
  const origin = String(input?.origin || '').trim().toUpperCase();
  const destination = String(input?.destination || '').trim().toUpperCase();
  const departure = String(input?.departure_date || '');
  const returnDate = input?.return_date == null || input.return_date === '' ? null : String(input.return_date);
  const adults = Number(input?.adults ?? 1);
  const childAges = Array.isArray(input?.child_ages) ? input.child_ages : [];
  const cabin = input?.cabin_class || 'economy';
  const connections = Number(input?.max_connections ?? 1);
  if (!/^[A-Z]{3}$/.test(origin) || !/^[A-Z]{3}$/.test(destination) || origin === destination) errors.push('origin and destination must be different three-letter IATA codes');
  const validDate = value => {
    if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(value)) return false;
    const [year, month, day] = value.split('-').map(Number);
    const date = new Date(Date.UTC(year, month - 1, day));
    return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
  };
  if (!validDate(departure) || Date.parse(departure + 'T00:00:00Z') <= Date.now()) errors.push('departure_date must be a future YYYY-MM-DD date');
  if (returnDate && (!validDate(returnDate) || Date.parse(returnDate + 'T00:00:00Z') <= Date.parse(departure + 'T00:00:00Z'))) errors.push('return_date must be after departure_date');
  if (!Number.isInteger(adults) || adults < 1 || adults > 9 || adults + childAges.length > 9) errors.push('passengers must total between 1 and 9 with at least one adult');
  if (childAges.some(age => !Number.isInteger(age) || age < 0 || age > 17)) errors.push('child_ages must contain integers from 2 through 17');
  if (!['economy', 'premium_economy', 'business', 'first'].includes(cabin)) errors.push('cabin_class is not supported');
  if (!Number.isInteger(connections) || connections < 0 || connections > 3) errors.push('max_connections must be between 0 and 3');
  return { errors, value: { origin, destination, departure, returnDate, adults, childAges, cabin, connections } };
}

function summarizeOffer(offer, fallbackLiveMode) {
  const total = parseMoney(offer.total_amount);
  const currency = String(offer.total_currency || '').toUpperCase();
  const expires = offer.expires_at || null;
  const liveMode = typeof offer.live_mode === 'boolean' ? offer.live_mode : fallbackLiveMode === true;
  const slices = (offer.slices || []).map(slice => ({
    origin: slice.origin?.iata_code || null,
    destination: slice.destination?.iata_code || null,
    segments: (slice.segments || []).map(segment => ({
      operating_carrier: segment.operating_carrier?.name || null,
      marketing_carrier: segment.marketing_carrier?.name || null,
      flight_number: segment.operating_carrier_flight_number || segment.marketing_carrier_flight_number || null,
      origin: segment.origin?.iata_code || null,
      destination: segment.destination?.iata_code || null,
      departing_at: segment.departing_at || null,
      arriving_at: segment.arriving_at || null,
      duration: segment.duration || null
    }))
  }));
  const carriers = [...new Set(slices.flatMap(slice => slice.segments.map(segment => segment.operating_carrier).filter(Boolean)))];
  const baggage = (offer.passengers || []).map(passenger => ({
    passenger_id: passenger.id || null,
    cabin_class: passenger.cabin_class || null,
    baggage: (passenger.baggages || []).map(bag => ({ type: bag.type || null, quantity: bag.quantity ?? null }))
  }));
  const services = (offer.available_services || []).map(service => ({
    id: service.id,
    type: service.type || null,
    total_amount: parseMoney(service.total_amount),
    total_currency: service.total_currency || currency,
    quantity: service.maximum_quantity ?? null,
    segment_ids: service.segment_ids || []
  }));
  return {
    offer_id: offer.id,
    supplier: offer.owner?.name || carriers.join(', ') || 'Airline supplier',
    operating_carriers: carriers,
    total_amount: total,
    currency,
    base_amount: parseMoney(offer.base_amount),
    tax_amount: parseMoney(offer.tax_amount),
    expires_at: expires,
    expired: !expires || !Number.isFinite(Date.parse(expires)) || Date.parse(expires) <= Date.now(),
    live_mode: liveMode,
    slices,
    baggage_allowances: baggage,
    available_services: services,
    quote_completeness: 'flight_fare_only_addons_and_ground_costs_not_all_in',
    unknown_cost_components: ['selected checked baggage if not included', 'seat selection', 'airport transfers and local transit', 'hotel and resort fees', 'travel insurance', 'foreign transaction and card FX fees', 'payment-method surcharges'],
    booking_executed: false,
    payment_executed: false
  };
}

async function duffelRequest(path, { method = 'GET', body, fetchImpl = fetch } = {}) {
  const token = process.env.DUFFEL_READONLY_ACCESS_TOKEN;
  if (!token) throw new Error('DUFFEL_READONLY_ACCESS_TOKEN is not configured');
  const response = await fetchImpl(API + path, {
    method, redirect: 'error',
    headers: {
      authorization: 'Bearer ' + token,
      accept: 'application/json',
      'content-type': 'application/json',
      'Duffel-Version': VERSION
    },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(25000)
  });
  if (!response.ok) throw new Error('Duffel API returned HTTP ' + response.status);
  return response.json();
}

export async function searchDuffelFlights(input, { fetchImpl = fetch } = {}) {
  const validated = validateTrip(input || {});
  if (validated.errors.length) return { ok: false, errors: validated.errors };
  const t = validated.value;
  const passengers = [
    ...Array.from({ length: t.adults }, () => ({ type: 'adult' })),
    ...t.childAges.map(age => ({ age }))
  ];
  const slices = [{ origin: t.origin, destination: t.destination, departure_date: t.departure }];
  if (t.returnDate) slices.push({ origin: t.destination, destination: t.origin, departure_date: t.returnDate });
  const payload = { data: { slices, passengers, cabin_class: t.cabin, max_connections: t.connections } };
  const response = await duffelRequest('/air/offer_requests?return_offers=true&supplier_timeout=15000&view=offers', { method: 'POST', body: payload, fetchImpl });
  const request = response.data || {};
  const offers = (request.offers || []).map(offer => summarizeOffer(offer, request.live_mode))
    .filter(offer => offer.offer_id && offer.total_amount !== null && /^[A-Z]{3}$/.test(offer.currency) && !offer.expired);
  if (process.env.NODE_ENV === 'production' && request.live_mode !== true) {
    return { ok: false, errors: ['Duffel returned sandbox offers; production travel quotes require live mode.'] };
  }
  return {
    ok: true,
    provider: 'Duffel',
    offer_request_id: request.id || null,
    created_at: request.created_at || new Date().toISOString(),
    live_mode: request.live_mode === true,
    offers: offers.slice(0, 100),
    quote_class: 'live_supplier_fare_not_all_in_trip_price',
    booking_executed: false,
    payment_executed: false,
    source_documentation: 'https://duffel.com/docs/api/v2/offer-requests'
  };
}

export async function refreshDuffelFlightOffer(offerId, { fetchImpl = fetch } = {}) {
  if (typeof offerId !== 'string' || !/^off_[A-Za-z0-9]+$/.test(offerId)) throw new Error('Invalid Duffel offer ID');
  const response = await duffelRequest('/air/offers/' + encodeURIComponent(offerId) + '?return_available_services=true', { fetchImpl });
  const offer = response.data || {};
  const result = summarizeOffer(offer, offer.live_mode);
  if (result.expired) return { ok: false, error: 'The airline offer has expired; search again for a current fare.' };
  if (process.env.NODE_ENV === 'production' && !result.live_mode) return { ok: false, error: 'Sandbox offers cannot be used as live travel quotes.' };
  return { ok: true, provider: 'Duffel', offer: result, quote_class: 'revalidated_fare_not_all_in_trip_price', booking_executed: false, payment_executed: false };
}

export function duffelConfigurationReady() {
  return Boolean(process.env.DUFFEL_READONLY_ACCESS_TOKEN);
}

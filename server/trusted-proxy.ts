/**
 * How many reverse proxies stand in front of the app, so `req.ip` is the visitor
 * and each visitor gets their own rate limit.
 *
 * Cloud Run (which always sets K_SERVICE) adds one hop. Anywhere else the
 * forwarded headers could be forged by the visitor, so they are ignored unless
 * the host sets TRUST_PROXY_HOPS.
 */
export function trustedProxyHops(env: NodeJS.ProcessEnv = process.env): number {
  const configured = env.TRUST_PROXY_HOPS?.trim();
  if (configured && /^[0-5]$/.test(configured)) return Number(configured);
  return env.K_SERVICE ? 1 : 0;
}

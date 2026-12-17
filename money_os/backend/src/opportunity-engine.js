import { createHash, randomUUID } from 'node:crypto';
import { mkdir, open, readFile, rename, stat, unlink, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const DEFAULT_SOURCES = resolve(process.env.MONEY_OS_SOURCES_PATH || join(REPO_ROOT, 'money_os/config/opportunity_sources.runtime.json'));
const DATA_DIR = resolve(process.env.MONEY_OS_PERSISTENT_DATA_DIR || join(REPO_ROOT, 'money_os/data'));
const DEFAULT_STORE = resolve(process.env.MONEY_OS_STORE_PATH || join(DATA_DIR, 'opportunities.json'));
let activeDiscovery = null;
const at = (obj, path) => String(path || '').split('.').filter(Boolean).reduce((v, k) => v?.[k], obj);
const SHORTENERS = new Set(['bit.ly', 'tinyurl.com', 't.co', 'goo.gl', 'ow.ly', 'buff.ly', 'rebrand.ly', 'cutt.ly', 'shorturl.at']);
const REDIRECT_KEYS = new Set(['url', 'u', 'redirect', 'redirect_url', 'target', 'dest', 'destination', 'aff', 'affiliate', 'ref', 'referrer']);
const safeUrl = value => {
  try {
    const u = new URL(value);
    const host = u.hostname.toLowerCase().replace(/\\.$/, '');
    if (u.protocol !== 'https:' || !host || u.username || u.password || u.port && u.port !== '443') return null;
    if (SHORTENERS.has(host) || [...SHORTENERS].some(domain => host.endsWith('.' + domain))) return null;
    if (['localhost', '127.0.0.1', '::1'].includes(host) || host.endsWith('.local')) return null;
    if ([...u.searchParams.keys()].some(key => REDIRECT_KEYS.has(key.toLowerCase()))) return null;
    if (/^\\/(redirect|out|click|go)(\\/|$)/i.test(u.pathname)) return null;
    return u.toString();
  } catch { return null; }
};

function normalize(item, source) {
  const title = String(item.title || '').trim();
  const grantsId = source.type === 'grants_gov' ? String(item.id || item.opportunityId || '') : '';
  const url = safeUrl(item.url || item.link || (grantsId ? 'https://www.grants.gov/search-results-detail/' + encodeURIComponent(grantsId) : null));
  if (!title || !url) return null;
  const externalId = String(item.external_id || item.id || url);
  const published = item.published_at || item.publishedAt || item.date || null;
  const publishedAt = published && !Number.isNaN(Date.parse(published)) ? new Date(published).toISOString() : null;
  const description = String(item.description || item.summary || '').replace(/\s+/g, ' ').trim().slice(0, 8000);
  return {
    id: createHash('sha256').update(source.id + '\n' + externalId).digest('hex'),
    source_id: source.id, source_name: source.name || source.id, source_type: source.type,
    external_id: externalId, title: title.slice(0, 500), description, url, published_at: publishedAt,
    category: item.category || source.category || 'general', location: item.location || '',
    deadline: item.deadline || item.closeDate || null,
    status: item.status || (item.oppStatus ? (['closed', 'archived'].includes(String(item.oppStatus).toLowerCase()) ? 'closed' : String(item.oppStatus).toLowerCase() === 'posted' ? 'open' : 'unverified') : 'unverified'),
    eligibility_tags: Array.isArray(item.eligibility_tags) ? item.eligibility_tags : [],
    eligibility_source_codes: Array.isArray(item.eligibility_source_codes) ? item.eligibility_source_codes : [],
    eligibility_status: item.eligibility_status || 'unverified',
    funding_floor: item.funding_floor || null, funding_ceiling: item.funding_ceiling || null,
    agency: item.agency || null, attribution: source.attribution_text || null,
    last_checked_at: new Date().toISOString(),
    discovered_at: new Date().toISOString(), verified: false, revenue_status: 'not_realized'
  };
}

function itemsFrom(payload, path) {
  const v = path ? at(payload, path) : payload;
  if (Array.isArray(v)) return v;
  for (const key of ['items', 'results', 'opportunitiesData', 'oppHits', 'data']) if (Array.isArray(v?.[key])) return v[key];
  if (Array.isArray(v?.data?.oppHits)) return v.data.oppHits;
  return [];
}

function parseRss(xml, source) {
  return [...xml.matchAll(/<(item|entry)(?:\s[^>]*)?>([\s\S]*?)<\/\1>/gi)].map((m, i) => {
    const block = m[2];
    const tag = name => {
      const hit = block.match(new RegExp('<' + name + '(?:\\s[^>]*)?>([\\s\\S]*?)</' + name + '>', 'i'));
      return hit ? hit[1].replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1').replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').trim() : '';
    };
    const link = tag('link') || block.match(/<link[^>]+href=["']([^"']+)["']/i)?.[1];
    return normalize({ id: tag('guid') || tag('id') || link || i, title: tag('title'), description: tag('description') || tag('summary'), url: link, published_at: tag('pubDate') || tag('published') || tag('updated'), category: tag('category') }, source);
  }).filter(Boolean);
}

async function fetchSource(source, env, fetchImpl) {
  let url = safeUrl(source.url);
  if (!url) throw new Error('source URL must be a direct HTTPS endpoint without redirects or shorteners');
  const headers = { accept: source.type === 'rss' ? 'application/rss+xml, application/atom+xml, application/xml' : 'application/json', ...(source.headers || {}) };
  const options = { method: 'GET', headers, redirect: 'error', signal: AbortSignal.timeout(source.timeout_ms || 15000) };
  if (source.type === 'sam_gov') {
    const key = env[source.api_key_env || 'SAM_GOV_API_KEY'];
    if (!key) throw new Error('missing ' + (source.api_key_env || 'SAM_GOV_API_KEY'));
    const q = new URLSearchParams({ api_key: key, postedFrom: source.posted_from || new Date(Date.now() - 7 * 86400000).toLocaleDateString('en-US'), postedTo: source.posted_to || new Date().toLocaleDateString('en-US'), limit: String(source.limit || 100), offset: '0' });
    if (source.keyword) q.set('keyword', source.keyword);
    url += '?' + q;
  } else if (source.type === 'grants_gov') {
    options.method = 'POST'; headers['content-type'] = 'application/json';
    options.body = JSON.stringify({ keyword: source.keyword || '', rows: Math.min(50, source.limit || 20), oppStatuses: source.statuses || 'posted' });
  } else if (source.type === 'usajobs') {
    const key = env[source.api_key_env || 'USAJOBS_API_KEY'];
    const email = env[source.email_env || 'USAJOBS_USER_AGENT'];
    if (!key || !email) throw new Error('missing ' + (!key ? (source.api_key_env || 'USAJOBS_API_KEY') : (source.email_env || 'USAJOBS_USER_AGENT')));
    headers.Host = 'data.usajobs.gov'; headers['User-Agent'] = email; headers['Authorization-Key'] = key;
    const u = new URL(url); if (source.keyword) u.searchParams.set('Keyword', source.keyword); if (source.location) u.searchParams.set('LocationName', source.location); url = u.toString();
  } else if (source.type === 'youtube_channel') {
    const key = env[source.api_key_env || 'YOUTUBE_DATA_API_KEY'];
    if (!key) throw new Error('missing ' + (source.api_key_env || 'YOUTUBE_DATA_API_KEY'));
    const u = new URL(url); for (const [k, v] of Object.entries({ part: 'snippet', channelId: source.channel_id, type: 'video', order: 'date', maxResults: String(source.limit || 25), key })) u.searchParams.set(k, v); url = u.toString();
  } else if (!['rss', 'json'].includes(source.type)) throw new Error('unsupported source type: ' + source.type);

  const response = await fetchImpl(url, options);
  if (!response.ok) throw new Error('HTTP ' + response.status);
  if (source.type === 'rss') return parseRss(await response.text(), source);
  const payload = await response.json();
  if (source.type === 'grants_gov' && payload?.errorcode != null && Number(payload.errorcode) !== 0) throw new Error('Grants.gov search API reported an error');
  if (source.type === 'sam_gov') return itemsFrom(payload, source.items_path || 'opportunitiesData').map(x => normalize({ id: x.noticeId || x.solicitationNumber, title: x.title, description: x.description, url: x.uiLink || x.additionalInfoLink, published_at: x.postedDate, category: 'federal_contract', location: x.placeOfPerformance?.city?.name || x.placeOfPerformance?.state?.name }, source)).filter(Boolean);
  if (source.type === 'grants_gov') {
    const hits = itemsFrom(payload, source.items_path || 'data.oppHits')
      .filter(hit => Number.isSafeInteger(Number(hit?.id)) && Number(hit.id) > 0)
      .slice(0, Math.min(50, source.detail_limit || 20));
    const eligibilityMap = {
      '00': 'state_government', '01': 'county_government', '02': 'local_government',
      '04': 'special_district', '05': 'school_district', '06': 'public_higher_education',
      '07': 'federally_recognized_tribe', '08': 'public_housing_authority',
      '11': 'tribal_organization', '12': '501c3_nonprofit', '13': 'nonprofit',
      '20': 'private_higher_education', '21': 'individual', '22': 'for_profit_organization',
      '23': 'small_business', '25': 'other_eligibility', '99': 'unrestricted'
    };
    const enrichHit = async hit => {
      let detail = {};
      try {
        const detailResponse = await fetchImpl('https://api.grants.gov/v1/api/fetchOpportunity', {
          method: 'POST', redirect: 'error',
          headers: { accept: 'application/json', 'content-type': 'application/json' },
          body: JSON.stringify({ opportunityId: Number(hit.id) }),
          signal: AbortSignal.timeout(source.timeout_ms || 15000)
        });
        if (detailResponse.ok) {
          const detailPayload = await detailResponse.json();
          detail = detailPayload?.data || {};
        }
      } catch { /* preserve the signal but keep eligibility unverified */ }
      const synopsis = detail.synopsis || {};
      const applicantTypes = Array.isArray(synopsis.applicantTypes) ? synopsis.applicantTypes : [];
      const eligibilityTags = applicantTypes.map(item => {
        const rawCode = item.id == null ? '' : String(item.id).trim();
        return rawCode ? eligibilityMap[rawCode.padStart(2, '0')] : null;
      }).filter(Boolean);
      const closeDate = hit.closeDate || synopsis.closeDate || null;
      const closeMatch = typeof closeDate === 'string' ? closeDate.match(/^(\\d{1,2})\\/(\\d{1,2})\\/(\\d{4})/) : null;
      const closeDateIso = closeMatch ? closeMatch[3] + '-' + closeMatch[1].padStart(2, '0') + '-' + closeMatch[2].padStart(2, '0') : closeDate && Number.isFinite(Date.parse(closeDate)) ? new Date(closeDate).toISOString().slice(0, 10) : null;
      const todayEastern = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
      const sourceStatus = String(hit.oppStatus || '').toLowerCase();
      const status = ['closed', 'archived'].includes(sourceStatus) || (closeDateIso && closeDateIso < todayEastern)
        ? 'closed'
        : sourceStatus === 'posted' && !closeDate
          ? 'rolling'
          : sourceStatus === 'posted' && closeDateIso
            ? 'open'
            : 'unverified';
      return normalize({
        id: hit.id, title: detail.opportunityTitle || hit.title,
        description: synopsis.synopsisDesc || '',
        url: 'https://www.grants.gov/search-results-detail/' + encodeURIComponent(String(hit.id)),
        published_at: hit.openDate || synopsis.postingDate || null,
        deadline: closeDateIso, closeDate: closeDateIso, status, oppStatus: sourceStatus,
        eligibility_tags: eligibilityTags,
        eligibility_source_codes: applicantTypes.map(item => item.id == null ? null : String(item.id)).filter(Boolean),
        eligibility_labels: applicantTypes.map(item => item.description).filter(Boolean),
        eligibility_status: eligibilityTags.length ? 'source_listed' : 'unverified',
        funding_floor: synopsis.awardFloorFormatted || synopsis.awardFloor || null,
        funding_ceiling: synopsis.awardCeilingFormatted || synopsis.awardCeiling || null,
        agency: synopsis.agencyName || hit.agencyName || null,
        external_id: hit.id
      }, source);
    };
    const enriched = [];
    for (let index = 0; index < hits.length; index += 5) {
      enriched.push(...await Promise.all(hits.slice(index, index + 5).map(enrichHit)));
    }
    return enriched.filter(Boolean);
  }
  if (source.type === 'usajobs') return itemsFrom(payload, source.items_path || 'SearchResult.SearchResultItems').map(x => { const j = x.MatchedObjectDescriptor || x; return normalize({ id: j.PositionID, title: j.PositionTitle, description: j.UserArea?.Details?.JobSummary, url: j.PositionURI, published_at: j.PublicationStartDate, category: 'federal_job', location: j.PositionLocationDisplay }, source); }).filter(Boolean);
  if (source.type === 'youtube_channel') return itemsFrom(payload, 'items').map(x => normalize({ id: x.id?.videoId, title: x.snippet?.title, description: x.snippet?.description, url: x.id?.videoId ? 'https://www.youtube.com/watch?v=' + x.id.videoId : null, published_at: x.snippet?.publishedAt, category: 'creator_video' }, source)).filter(Boolean);
  return itemsFrom(payload, source.items_path).map(x => normalize({
    id: at(x, source.fields?.id) || x.id, title: at(x, source.fields?.title) || x.title,
    description: at(x, source.fields?.description) || x.description, url: at(x, source.fields?.url) || x.url,
    published_at: at(x, source.fields?.published_at) || x.published_at,
    category: at(x, source.fields?.category) || source.category, location: at(x, source.fields?.location)
  }, source)).filter(Boolean);
}

export function scoreOpportunity(item, now = Date.now()) {
  let score = 20;
  if (item.title) score += 15;
  if ((item.description || '').length >= 120) score += 15;
  if (item.url) score += 10;
  if (['sam_gov', 'grants_gov'].includes(item.source_type)) score += 20;
  if (item.published_at) { const age = Math.max(0, (now - Date.parse(item.published_at)) / 86400000); score += age <= 7 ? 20 : age <= 30 ? 12 : age <= 90 ? 5 : 0; }
  return Math.min(100, score);
}

async function readStore(path) {
  try { const v = JSON.parse(await readFile(path, 'utf8')); return { opportunities: Array.isArray(v.opportunities) ? v.opportunities : [], last_run: v.last_run || null }; }
  catch (e) { if (e.code !== 'ENOENT') throw e; return { opportunities: [], last_run: null }; }
}
async function withFileLock(path, operation) {
  const lockPath = path + '.lock';
  const expiresAt = Date.now() + 30000;
  let handle;
  while (!handle) {
    let candidate;
    try {
      candidate = await open(lockPath, 'wx', 0o600);
      await candidate.writeFile(JSON.stringify({ pid: process.pid, created_at: new Date().toISOString() }));
      handle = candidate;
    } catch (error) {
      if (candidate) {
        await candidate.close().catch(() => {});
        await unlink(lockPath).catch(() => {});
        throw error;
      }
      if (error.code !== 'EEXIST') throw error;
      try {
        const lockStat = await stat(lockPath);
        if (Date.now() - lockStat.mtimeMs > 300000) {
          await unlink(lockPath).catch(() => {});
          continue;
        }
      } catch (statError) {
        if (statError.code === 'ENOENT') continue;
        throw statError;
      }
      if (Date.now() >= expiresAt) throw new Error('Timed out waiting for opportunity store lock');
      await new Promise(resolve => setTimeout(resolve, 100));
    }
  }
  try { return await operation(); }
  finally {
    await handle.close().catch(() => {});
    await unlink(lockPath).catch(() => {});
  }
}

async function writeStore(path, value) {
  await mkdir(dirname(path), { recursive: true });
  return withFileLock(path, async () => {
    const existing = await readStore(path);
    const merged = new Map(existing.opportunities.map(item => [item.id, item]));
    for (const item of value.opportunities || []) merged.set(item.id, { ...merged.get(item.id), ...item });
    const cutoff = Date.now() - 90 * 24 * 60 * 60 * 1000;
    const retained = [...merged.values()].filter(item => {
      const timestamp = Date.parse(item.last_checked_at || item.discovered_at || '');
      return Number.isFinite(timestamp) && timestamp >= cutoff;
    }).sort((a, b) => Date.parse(b.last_checked_at || b.discovered_at) - Date.parse(a.last_checked_at || a.discovered_at)).slice(0, 5000);
    const report = { ...value, opportunities: retained };
    const temp = path + '.' + randomUUID() + '.tmp';
    try {
      await writeFile(temp, JSON.stringify(report, null, 2) + '\n', { encoding: 'utf8', mode: 0o600 });
      await rename(temp, path);
    } finally {
      await unlink(temp).catch(() => {});
    }
  });
}

async function performDiscovery({ sourcesPath = DEFAULT_SOURCES, storePath = DEFAULT_STORE, env = process.env, fetchImpl = fetch, now = new Date() } = {}) {
  const config = JSON.parse(await readFile(resolve(sourcesPath), 'utf8'));
  const sources = Array.isArray(config.sources) ? config.sources.filter(x => x.enabled) : [];
  const store = await readStore(resolve(storePath));
  const found = new Map(store.opportunities.map(x => [x.id, x]));
  const sourceResults = [];
  for (const source of sources) {
    try {
      const records = await fetchSource(source, env, fetchImpl);
      for (const item of records) { item.score = scoreOpportunity(item, now.getTime()); found.set(item.id, { ...found.get(item.id), ...item }); }
      sourceResults.push({ source_id: source.id, status: 'ok', found: records.length });
    } catch (error) { sourceResults.push({ source_id: source.id, status: 'error', found: 0, error_class: error?.name || 'SourceError' }); }
  }
  const opportunities = [...found.values()].sort((a, b) => b.score - a.score || String(b.published_at || '').localeCompare(String(a.published_at || '')));
  const report = { schema: 'dreamco.money_os.opportunities.v1', opportunities, last_run: { at: now.toISOString(), sources_configured: sources.length, source_results: sourceResults, total_opportunities: opportunities.length } };
  await writeStore(resolve(storePath), report);
  return report.last_run;
}

export async function listOpportunities({ storePath = DEFAULT_STORE, limit = 100 } = {}) {
  const store = await readStore(resolve(storePath));
  return { opportunities: store.opportunities.slice(0, Math.max(1, Math.min(1000, Number(limit) || 100))), last_run: store.last_run };
}


export async function runDiscovery(options = {}) {
  if (activeDiscovery) throw new Error('A discovery scan is already running');
  activeDiscovery = performDiscovery(options);
  try { return await activeDiscovery; }
  finally { activeDiscovery = null; }
}

const SHELL_CACHE = 'buddy-shell-v81';
const RUNTIME_CACHE = 'buddy-runtime-v81';
const APP_SHELL = [
  './',
  './buddy.html',
  './phone.html',
  './buddy.css?v=32',
  './buddy-interface-studio.css?v=2',
  './buddy-interface-studio.js?v=2',
  './data/buddy-ui-interface-manifest.json',
  './buddy.js?v=39',
  './game-rules.js',
  './vibe-maker.js',
  './game-pad.js',
  './vibe-game-builder.js',
  './app-builder.html',
  './app-builder.js',
  './app-builder-core.js',
  './app-builder-starters.js',
  './vibe-game-builder.html',
  './game-builder.html',
  './game-builder.js',
  './simulation-4d.html',
  './simulation-4d.js',
  './space-4d.js',
  './reverse-engineer.html',
  './reverse-engineer.js',
  './reverse-fetch.js',
  './reverse-reader.js',
  './reverse-studio.js',
  './dream-maker.html',
  './dream-maker.js',
  './world-sims.js',
  './world-engine.js',
  './world-view.js',
  './world-play.js',
  './maker-words.js',
  './maker-invent.js',
  './maker-people.js',
  './maker-study.js',
  './maker-share.js',
  './maker-lesson.js',
  './reverse-deep.js',
  './my-studio.html',
  './my-studio.js',
  './beat-engine.js',
  './beat-worker.js',
  './taste.js',
  './movie-engine.js',
  './mp4-writer.js',
  './film-export.js',
  './actions.html',
  './actions.css?v=4',
  './actions.js?v=8',
  './buddy-local-compute.js?v=1',
  './buddy-local-compute-worker.js?v=1',
  './data/actions-health-report.json',
  './system-map.html',
  './system-map.js?v=2',
  './data/repository-system-map.json',
  './data/repository-master-map.json',
  './data/command-center/repository-inventory.json',
  './master-build.html',
  './master-build.css',
  './master-build.js',
  './data/master-directive-status.json',
  './success.html',
  './success.css?v=3',
  './success.js?v=5',
  './robot-avatar.js?v=1',
  './search.html',
  './dream-search.css',
  './dream-search.js',
  './install.html',
  './install.css',
  './install.js',
  './leads.html',
  './leads.css',
  './leads.js',
  './calculator.html',
  './studio.html',
  './studio.css?v=23',
  './studio.js?v=28',
  './bots.html',
  './bots.css',
  './bots.js?v=4',
  './divisions.html',
  './divisions.js?v=2',
  './buddy-run.css',
  './buddy-run.js',
  './resource-connection-center.html',
  './resource-connection-center.js?v=2',
  './my-buddy.html',
  './my-buddy.js',
  './practice.html',
  './practice.css?v=1',
  './practice.js?v=1',
  './crypto.html',
  './crypto.css',
  './crypto.js',
  './government.html',
  './government.css',
  './government.js',
  './data-control.html',
  './data-control.css',
  './data-control.js?v=3',
  './models.html',
  './models.css?v=5',
  './models.js?v=7',
  './benchmark-tracker.html',
  './benchmark-tracker.css?v=1',
  './benchmark-tracker.js?v=1',
  './connections.html',
  './connections.js?v=5',
  './data/buddy-connection-catalog.json?v=2',
  './data/buddy-learning-os-connections.json',
  './open-model-lab.html',
  './open-model-lab.css',
  './open-model-lab.js',
  './buddy-open-core.html',
  './buddy-open-core.js',
  './buddy-learning-lab.html',
  './buddy-learning-lab.js',
  './buddy-expert-mode.html',
  './buddy-expert-mode.js',
  './buddy-invention-lab.html',
  './buddy-invention-lab.js',
  './data/buddy-expert-mode.js',
  './data/buddy-resource-connection-catalog.json',
  './technology-radar.html',
  './technology-radar.js',
  './data/buddy-technology-radar.json',
  './data/technology-discovery-policy.json',
  './markdown-gap-audit.html',
  './markdown-gap-audit.js',
  './data/markdown-implementation-gap-audit.json',
  './data/buddy-connection-catalog.json',
  './data/bot-fleet-catalog.json',
  './data/command-center/divisions.json',
  './security.html',
  './security.css?v=1',
  './security.js',
  './test-center.html',
  './test-center.css?v=4',
  './test-center.js?v=5',
  './styles.css?v=41',
  './styles.css?v=42',
  './nav.js',
  './page-actions.js?v=3',
  './manifest.webmanifest',
  './data/buddy-routing-index.js',
  './data/dreamco-search-index.js',
  './data/buddy-model-router.js',
  './data/buddy-model-benchmarks.js?v=3',
  './data/buddy-model-progress-center.js?v=2',
  './data/buddy-demand-ontology.js?v=1',
  './data/ai-organization-intelligence.js?v=2',
  './data/buddy-open-model-coding-lab.js',
  './data/buddy-learning-strategies.js',
  './data/buddy-open-secure-ai-defense.js',
  './data/buddy-success-program.js?v=2',
  './data/repository-test-registry.json?v=4',
  './data/buddy-benchmark-index.js?v=1',
  './data/buddy-fleet-quality-program.js?v=3',
  './data/buddy-self-improvement.js?v=1',
  './data/buddy-capability-certifications.js',
  './data/buddy-distribution-catalog.json',
  './data/buddy-specialized-hubs.js',
  './data/buddy-production-group.js?v=22',
  './data/buddy-local-media-engines.js?v=22',
  './data/buddy-media-quality-lab.js?v=22',
  './data/buddy-practice-lab.js?v=1',
  './data/buddy-connected-life.js?v=1',
  './data/buddy-communication-behavior.js?v=28',
  './data/buddy-workforce-system.js?v=23',
  './data/buddy-setup-catalog.js?v=25',
  './assets/images/favicon.svg',
  './assets/images/buddy-icon-192.png',
  './assets/images/buddy-icon-512.png',
  './assets/images/buddy-futuristic-v1.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(SHELL_CACHE).then((cache) => cache.addAll(APP_SHELL)));
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  const allowed = new Set([SHELL_CACHE, RUNTIME_CACHE]);
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => !allowed.has(key)).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

async function networkFirst(request) {
  const cache = await caches.open(RUNTIME_CACHE);
  try {
    const response = await fetch(request);
    if (response.ok) await cache.put(request, response.clone());
    return response;
  } catch (error) {
    const isActionsPage = new URL(request.url).pathname === new URL('./actions.html', self.location.href).pathname;
    return (await cache.match(request, { ignoreSearch: true }))
      || (isActionsPage && await caches.match('./actions.html'))
      || (await caches.match('./buddy.html'))
      || Response.error();
  }
}

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok) {
    const cache = await caches.open(RUNTIME_CACHE);
    await cache.put(request, response.clone());
  }
  return response;
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname.includes('/api/')) return;
  // A sign-in address carries a one-time code, so it is never stored.
  if (url.searchParams.has('code')) return;
  if (request.mode === 'navigate') {
    event.respondWith(networkFirst(request));
    return;
  }
  event.respondWith(cacheFirst(request));
});

// DreamCo Empire OS — Shared Navigation
(function() {
  const current = location.pathname.split('/').pop() || 'index.html';
  // Absolute links: resolve every page against this script's own folder (/Dreamcobots/website/),
  // so the nav works from the site root, from /website/*, and after a Pages-source switch.
  const NAV_BASE = new URL('.', (document.currentScript && document.currentScript.src) || location.href).href;
  const abs = (h) => /^(#|[a-z]+:|\/)/i.test(h) ? h : new URL(h, NAV_BASE).href;
  const links = [
    { href: 'mission-control.html', label: 'Mission Control' },
    { href: 'real-estate.html', label: '🏠 Real Estate' },
    { href: 'industries.html', label: '🏭 Industries' },
    { href: 'capability-workbench.html', label: 'Build & Prove' },
    { href: 'dreamco-institute.html', label: '🏛️ DreamCo Institute' },
    { href: 'professional-bootcamp.html', label: '🎓 Professional College' },
    { href: 'buddy-bootcamp.html', label: '🥾 Buddy Bootcamp' },
    { href: 'production-evidence.html', label: '🧾 Production Evidence' },
    { href: 'repository-guide.html', label: '📚 Start Here' },
    { href: 'documentation-library.html', label: '🗂️ Documentation Library' },
    { href: 'markdown-audit.html', label: '📝 Markdown Audit' },
    { href: 'buddy.html', label: '🧠 Buddy Bot' },
    { href: 'buddy-personality-studio.html', label: 'Personality & Culture Studio' },
    { href: 'buddy-capabilities.html', label: 'Public Buddy overview' },
    { href: 'hollywood-studio.html', label: 'Hollywood Studio' },
    { href: 'music-studio.html', label: 'Music Studio' }, { href: 'my-studio.html', label: 'My studio: beats, videos, movies' },
    { href: 'own-bootcamp.html', label: '🥾 Bootcamp' },
    { href: 'distill-course.html', label: 'Distill course' },
    { href: 'mastery-30.html', label: '30-day mastery' },
    { href: 'study-notes.html', label: 'Study notes' },
    { href: 'distill-benchmarks.html', label: 'Distill benchmarks' },
    { href: 'models.html', label: '🤖 Model Council & Picker' },
    { href: 'pretrained-model-store.html', label: '🛒 Pretrained Model Store' },
    { href: 'demand-routing-tests.html', label: 'Demand routing tests' },
    { href: 'hf-bootcamp.html', label: '📦 Packages' },
    { href: 'bots.html', label: '🛰️ Fleet' },
    { href: 'blocked-bots.html', label: 'Blocked bots' },
    { href: 'fleet-runtime.html', label: '🧾 Fleet Truth' },
    { href: 'files.html', label: '🗂️ Files' },
    { href: 'autonomy.html', label: '🚦 Gates' },
    { href: 'learn-hf.html', label: '🤗 HF Lab' },
    { href: 'dashboard.html', label: '📊 Dashboard' },
    { href: 'buddy-expert-mode.html', label: '🎓 Expert Mode' },
    { href: 'buddy-invention-lab.html', label: '💡 Idea-to-Store' },
    { href: 'invention-studio-3d.html', label: '🧊 3D Invention Studio' },
    { href: 'actions.html', label: '⚙️ Actions' },
    { href: 'self-training.html', label: '🧪 Self-training' },
    { href: 'model-hub.html', label: '📦 Model hub' },
    { href: 'training-sources.html', label: '📚 Training sources' },
    { href: 'study-hub.html', label: '🎓 Study hub' },
    { href: 'master-build.html', label: '🧭 Master Build' },
    { href: 'command-center.html', label: 'Command Center' },
    { href: 'buddy-command-center.html', label: 'Buddy Command Center' },
    { href: 'agent-warehouse.html', label: '🏭 Agent Warehouse' },
    { href: 'control-tower.html', label: '🚦 GitHub Control Tower' },
    { href: 'device-backend.html', label: 'Device backend' },
    { href: 'superbot-systems.html', label: 'System connections' },
    { href: 'research-workbench.html', label: 'Research workbench' },
    { href: 'world-lens.html', label: '🌍 World Lens GPS' },
    { href: 'family-circle.html', label: '🛡️ Family Circle' },
    { href: 'resource-211.html', label: '☎️ 211 Resource Guide' },
    { href: 'voice-command-center.html', label: '🎙️ Voice Commands' },
    { href: 'world-source-center.html', label: '📡 World Sources' },
    { href: 'my-buddy.html', label: '🤖 My Buddy' },
    { href: 'sign-in.html', label: '🔐 Sign In' },
    { href: 'resource-connection-center.html', label: '🔗 Resource Connections' },
    { href: 'independence-center.html', label: '🏠 Independence' },
    { href: 'buddy-workspace.html', label: '📋 Buddy Workspace' },
    { href: 'opportunity-hub.html', label: '🏡 Opportunity Hub' },
    { href: 'setup-center.html', label: '🔌 Setup Center' },
    { href: 'buddy-operating-system.html', label: '🧬 Buddy AGI OS' },
    { href: 'success.html', label: '📈 Success Center' },
    { href: 'search.html', label: '🔎 DreamSearch' },
    { href: 'weight-study.html', label: 'Weight study' },
    { href: 'clone-blueprint.html', label: 'Clone blueprint' },
    { href: 'content-desk.html', label: 'Content desk' },
    { href: 'studio.html', label: '🎮 Creative Studio' },
    { href: 'practice.html', label: '🎤 Practice Lab' },
    { href: 'platform.html', label: '🧩 Platform Registry' },
    { href: 'calculator.html', label: '🧮 Calculator Lab' },
    { href: 'divisions.html', label: '🏛️ Divisions' },
    { href: 'industry-packs.html', label: '🏭 Industry Packs' },
    { href: 'category-systems.html', label: '🧩 Category Systems' },
    { href: 'technology-radar.html', label: '🌐 AI & Tech Radar' },
    { href: 'markdown-gap-audit.html', label: '🧾 MD → Code Gaps' },
    { href: 'original-bots.html', label: 'Original bots' },
    { href: 'test-center.html', label: '🧪 Test Center' },
    { href: 'security.html', label: '🛡️ Defense Center' },
    { href: 'system-map.html', label: '🗺️ Repository Map' },
    { href: 'github-center.html', label: 'Command center' },
    { href: 'easy-code.html', label: 'Easy code' },
    { href: 'guardrails.html', label: 'Guardrails' },
    { href: 'my-guardrails.html', label: 'Your guardrails' },
    { href: 'guardrail-hub.html', label: 'Guardrail hub' },
    { href: 'open-build.html', label: 'Open build' },
    { href: 'repo-live.html', label: 'Whole repo' },
    { href: 'chat.html', label: '💬 Chat' },
    { href: 'install.html', label: '📲 Install & Launch' },
    { href: 'leads.html', label: '🎯 Lead Systems' },
    { href: 'ecosystem.html', label: '🌐 Ecosystem' },
    { href: 'orchestration.html', label: '🎛️ Orchestration' },
    { href: 'marketplace.html', label: '🛍️ Marketplace' },
    { href: 'formulas.html', label: '🔢 Formulas' },
    { href: 'deals.html', label: '🏠 Deals' },
    { href: 'debug.html', label: '🛠️ Debug' },
    { href: 'buddy-failure-report.html', label: 'Report a failure' },
    { href: 'wiring.html', label: 'Wiring map' },
    { href: 'branch-health.html', label: 'Branch health' },
    { href: 'buddy-control.html', label: '🎛️ Buddy Control' },
    { href: 'command.html', label: 'Command' },
    { href: 'ops.html', label: 'Ops' },
    { href: 'chat-sync.html', label: 'This chat → Pages' },
    { href: 'frontier-shop.html', label: '20 model packages' },
    { href: 'hf-unlock.html', label: 'Unlock 10 actions' },
    { href: 'github-hub.html', label: 'Easy GitHub' },
    { href: 'hf-hub.html', label: 'Easy Hugging Face' },
    { href: 'model-bench.html', label: 'Test a model' },
    { href: 'weight-hub.html', label: 'Weight control' },
    { href: 'your-model.html', label: 'Their own model' },
    { href: 'buddy-desk.html', label: 'Buddy desk' },
    { href: 'frontier-path.html', label: 'Frontier path' },
    { href: 'buddy-model-lab.html', label: '🧪 Local Model Lab' },
    { href: 'truth-board.html', label: '✅ Truth Board' },
    { href: 'benchmark-scanner.html', label: '📏 Benchmark Scanner' },
    { href: 'benchmark-candidate-finder.html', label: '🔍 Benchmark Candidates' },
    { href: 'learning-methods.html', label: 'Learning methods' },
    { href: 'world-map.html', label: '3D world map' },
    { href: 'dream-maker.html', label: 'Make anything: games, songs, movies, ads, inventions' }, { href: 'game-builder.html', label: 'Game builder' }, { href: 'app-builder.html', label: 'Build an app' }, { href: 'simulation-4d.html', label: '4D simulation' }, { href: 'reverse-engineer.html', label: 'Reverse engineer it' },
    { href: 'wrappers.html', label: 'Your wrappers' },
    { href: 'bootcamp-wrappers.html', label: 'Step wrappers' },
    { href: 'school-proof.html', label: 'School proof' },
    { href: 'school-all.html', label: 'Shared school' },
    { href: 'my-model.html', label: 'Your model' },
    { href: 'plugins.html', label: 'Plugins' },
    { href: 'step-models.html', label: 'Step models' },
    { href: 'model-lab.html', label: 'Model lab' },
    { href: 'work-desk.html', label: 'Work desk' },
    { href: 'one-shop.html', label: 'Own shop' },
    { href: 'idea.html', label: 'Your idea' },
    { href: 'note-model.html', label: 'Note model' },
    { href: 'train-own.html', label: 'Your training data' },
    { href: 'datasets.html', label: 'Free datasets' },
    { href: 'benchmarks.html', label: 'Benchmarks' },
    { href: 'bench-routes.html', label: 'Benchmark routes' },
    { href: 'learn-failures.html', label: 'Failed benchmarks' },
    { href: 'study-path.html', label: 'Study a benchmark' },
    { href: 'lessons.html', label: 'Lessons' },
    { href: 'plan-runner.html', label: 'Plan runner' },
    { href: 'folder-plans.html', label: 'Folder plans' },
    { href: 'build-paths.html', label: 'Build paths' },
    { href: 'what-you-have.html', label: 'What you have' },
    { href: 'plans.html', label: 'Plans as code' },
    { href: 'this-chat.html', label: 'This chat' },
    { href: 'app-shop.html', label: 'App shop' },
    { href: 'school.html', label: 'Buddy school' },
    { href: 'hub.html', label: 'Hub OS' },
    { href: 'learn.html', label: 'Learn methods' },
    { href: 'goals.html', label: 'Complete a goal' },
    { href: 'desks.html', label: 'All plan desks' },
    { href: 'sources.html', label: 'Connect sources' },
    { href: 'devices.html', label: 'Devices' },
    { href: 'os.html', label: 'Buddy OS' },
    { href: 'recover.html', label: 'Recovery' },
    { href: 'build.html', label: 'Build readiness' },
    { href: 'work.html', label: 'Tasks' },
    { href: 'connect-desk.html', label: 'Connect permission' },
    { href: 'connections.html', label: '🔗 Connections' },
    { href: 'live-check.html', label: 'Live check' },
    { href: 'beginner-models.html', label: 'Start here' },
    { href: 'beginner-100.html', label: '100 ways' },
    { href: 'lora-techniques.html', label: 'LoRA' },
    { href: 'fast-distill.html', label: 'Fast distill' },
    { href: 'gpu-hosts.html', label: 'GPU hosts' },
    { href: 'gaming.html', label: 'Gaming' },
    { href: 'train.html', label: 'Train Hub' },
    { href: 'techniques.html', label: 'Techniques' },
    { href: 'finish.html', label: 'Finish' },
    { href: 'data-control.html', label: '🔒 Data & Memory' },
    { href: 'government.html', label: '🏛️ Government Resources' },
    { href: 'crypto.html', label: '🔐 Crypto Safety Lab' },
    { href: 'benchmark-tracker.html', label: '📐 Benchmark Tracker' },
    { href: 'open-model-lab.html', label: '🧪 Open Model Lab' },
    { href: 'buddy-open-core.html', label: '🇺🇸 Buddy Open Core' },
    { href: 'buddy-learning-lab.html', label: '🧠 Learning Lab' },
    { href: 'leaders.html', label: '🏆 AI Leaders' },
    { href: 'learning.html', label: '📚 Learning' },
    { href: 'timecapsule.html', label: '⏱️ Time Capsule' },
    { href: 'costs.html', label: '💲 Cost Tracking' },
    { href: 'revenue.html', label: '💰 Revenue' },
    { href: 'settings.html', label: '⚙️ Settings' },
    { href: 'fleet-status.html', label: '🛰️ Fleet Status' },
    { href: 'account-permission-center.html', label: 'DreamCo Account Permission Center' },
    { href: 'ai-course.html', label: 'AI course hub' },
    { href: 'ai-terms.html', label: 'AI terms' },
    { href: 'architecture-search.html', label: 'Architecture search' },
    { href: 'bot-visual.html', label: 'Bot visual' },
    { href: 'buddy-capability-evidence.html', label: 'Buddy Verified Capabilities' },
    { href: 'buddy-capability-lab.html', label: 'Buddy In-House Capability Lab' },
    { href: 'buddy-interface-studio.html', label: 'Buddy Interface Studio · 50 Modes' },
    { href: 'buddy-traits.html', label: 'Buddy traits' },
    { href: 'chat-buttons.html', label: 'This chat' },
    { href: 'codelab.html', label: 'DreamCodeLab' },
    { href: 'collection-vault.html', label: 'Buddy Collection Vault' },
    { href: 'contact.html', label: 'Contact' },
    { href: 'creator-platforms.html', label: 'Creator Platform Hub' },
    { href: 'dataset-profile-builder.html', label: 'Buddy Dataset Profile Builder' },
    { href: 'downloads.html', label: 'Download Buddy' },
    { href: 'gametitan-studio.html', label: 'GameTitan Studio' },
    { href: 'goals-build-status.html', label: 'DreamCo Goals & Build Status' },
    { href: 'hollywood-career.html', label: 'Hollywood Career Studio' },
    { href: 'investors.html', label: 'Buddy for creative teams' },
    { href: 'irean-jordan.html', label: 'Irean Jordan' },
    { href: 'learning-loops.html', label: 'Learning loops' },
    { href: 'learning-metrics.html', label: 'Learning metrics' },
    { href: 'learning-path.html', label: 'Learning path' },
    { href: 'learning-process.html', label: 'Learning process' },
    { href: 'lesson-agent.html', label: 'Lesson agent' },
    { href: 'live-monitor.html', label: 'All GitHub Actions Runs' },
    { href: 'loans.html', label: 'Loans' },
    { href: 'local-backend.html', label: 'Local backend' },
    { href: 'manifest.html', label: 'DreamCo fleet map' },
    { href: 'manufacturer-marketplace.html', label: 'DreamCo Manufacturer Marketplace' },
    { href: 'market-data.html', label: 'Market data' },
    { href: 'market-options.html', label: 'Market options' },
    { href: 'missing-features.html', label: 'Missing features' },
    { href: 'missing-original-bots.html', label: 'Missing original bots' },
    { href: 'model-foundry.html', label: 'DreamCo Model Foundry' },
    { href: 'music-career.html', label: 'Music Career Studio' },
    { href: 'music-creator.html', label: 'Music Creator' },
    { href: 'my-subjects.html', label: 'My DreamCo Subjects' },
    { href: 'payments.html', label: 'Payments' },
    { href: 'performance-metrics.html', label: 'Performance metrics' },
    { href: 'phone.html', label: 'Buddy on Your Phone' },
    { href: 'pin-devices.html', label: 'Pin devices' },
    { href: 'pricing.html', label: 'Pricing' },
    { href: 'privacy.html', label: 'Privacy' },
    { href: 'project-conversations.html', label: 'DreamCo conversation build index' },
    { href: 'prompt-chaining.html', label: 'Prompt chaining' },
    { href: 'repositories.html', label: 'All DreamCo repositories' },
    { href: 'resource-efficiency.html', label: 'DreamCo Resource Efficiency Planner' },
    { href: 'score-calculator.html', label: 'Score calculator' },
    { href: 'score-system.html', label: 'Score system' },
    { href: 'scoring-criteria.html', label: 'Scoring criteria' },
    { href: 'secret-options.html', label: 'Secret options' },
    { href: 'setup.html', label: 'Buddy Device Setup' },
    { href: 'source-scanner.html', label: 'Buddy Source Scanner' },
    { href: 'status.html', label: 'Status' },
    { href: 'store.html', label: 'Buddy shop' },
    { href: 'strategy-analysis.html', label: 'Strategy analysis' },
    { href: 'strategy-choices.html', label: 'Strategy choices' },
    { href: 'system-progress.html', label: 'DreamCo System Progress' },
    { href: 'task-menu.html', label: 'Task menu' },
    { href: 'tasks.html', label: 'Tasks' },
    { href: 'teach-plans.html', label: 'Teach and compare' },
    { href: 'terms.html', label: 'Terms' },
    { href: 'three-hints.html', label: 'three.js hints' },
    { href: 'three-score.html', label: 'three.js scores' },
    { href: 'training-doc-sources.html', label: 'Training sources' },
    { href: 'validation-methods.html', label: 'Validation methods' },
    { href: 'vibe-game-builder.html', label: 'Make a game from words' },
    { href: 'learn-by-doing.html', label: 'Learn by doing' },
    { href: 'buddy-learning-evidence.html', label: 'Buddy Learning Evidence' },
    { href: 'buddy-setup-guide.html', label: 'Set Up Your Buddy' },
    { href: 'dreampayments.html', label: 'DreamPayments' },
    { href: 'dual-teacher.html', label: 'Buddy Dual Teacher Studio' },
    { href: 'game-companion.html', label: 'Buddy Game Companion' },
    { href: 'general-intelligence.html', label: 'Human-Reviewed Evaluation' },
    { href: 'grok-buddy-playbook.html', label: 'Grok + Buddy Playbook' },
    { href: 'merchant-value.html', label: 'Merchant Value Engine' },
    { href: 'buddy-live-demos.html', label: '🎬 Buddy Live Demos' },
    { href: 'bot-scores.html', label: '📊 Bot Scores' },
    { href: 'three-categories.html', label: '🧊 three.js Categories' },
    { href: 'go-live.html', label: '🚀 Go Live Hub' },
    { href: 'production-checklist.html', label: '✅ Production Checklist' },
    { href: 'fail-closed-routes.html', label: '🚦 Fail-closed Routes' },
    { href: 'division-status.html', label: '🏢 Division Status' },
  ];
  const groupFor = (href) => {
    const n = href.toLowerCase();
    if (/(buddy|chat)/.test(n)) return 'Buddy';
    if (/(learn|bootcamp|study|lesson|school|course|train|mastery|distill|lora|teach|subject)/.test(n)) return 'Learning';
    if (/(model|hf-|hub|weight|dataset|benchmark|pretrained)/.test(n)) return 'Models';
    if (/(bot|fleet|division|original)/.test(n)) return 'Fleet';
    if (/(build|code|plan|goal|task|work|desk|command|ops|wire|setup)/.test(n)) return 'Build';
    if (/(studio|music|hollywood|game|vibe|practice|creator)/.test(n)) return 'Studio';
    if (/(account|sign-in|settings|privacy|terms|payment|pricing|invest|contact)/.test(n)) return 'Account';
    if (/(evidence|truth|audit|status|progress|live|debug|security|guard)/.test(n)) return 'Evidence';
    return 'More pages';
  };
  const navHTML = `
<nav>
  <div class="container">
    <div class="nav-inner">
      <a href="${abs('buddy.html')}" class="nav-brand">
        <div class="nav-logo">⚡</div>
        <span>DreamCo <strong>Empire OS</strong></span>
      </a>
      <div class="nav-links" id="nav-links-desktop">
        ${links.slice(0,9).map(l=>`<a href="${abs(l.href)}" class="${current===l.href?'nav-active':''}">${l.label}</a>`).join('')}
        <div class="nav-more">
          <a href="#" class="nav-more-btn" onclick="toggleMoreMenu(event)">More ▾</a>
          <div class="nav-more-menu" id="nav-more-menu">
            ${(() => {
              const order = ['Buddy', 'Learning', 'Models', 'Fleet', 'Build', 'Studio', 'Account', 'Evidence', 'More pages'];
              const grouped = Object.fromEntries(order.map(label => [label, []]));
              links.slice(9).forEach(l => grouped[groupFor(l.href)].push(l));
              const render = (l) => `<a href="${abs(l.href)}" class="${current===l.href?'nav-active':''}">${l.label}</a>`;
              return order.map(label => grouped[label].length ? `<div class="nav-more-group">${label}</div>` + grouped[label].map(render).join('') : '').join('');
            })()}
          </div>
        </div>
      </div>
      <div class="nav-cta">
        <button type="button" class="btn btn-outline btn-sm nav-menu-btn" id="nav-menu-btn" aria-expanded="false" aria-controls="nav-mobile-menu">Menu</button>
        <a href="${abs('install.html')}" class="btn btn-outline btn-sm">Install</a>
        <a href="${abs('buddy.html')}" class="btn btn-primary btn-sm">Open Buddy</a>
      </div>
    </div>
  </div>
  <div class="nav-mobile-menu" id="nav-mobile-menu" hidden>
    ${links.map(l=>`<a href="${abs(l.href)}"${current===l.href?' class="nav-active" aria-current="page"':''}>${l.label}</a>`).join('')}
  </div>
</nav>
<div class="site-preview-notice" role="status">
  <div class="container">
    <strong>Repository preview</strong>
    <span>Generated inventory is real repository data. Revenue, payment, task, and autonomy screens are demos unless connected to an approved backend.</span>
    <a href="${abs('system-map.html')}">View verified status</a>
  </div>
</div>`;
  const placeholder = document.getElementById('nav-placeholder');
  if (placeholder) placeholder.outerHTML = navHTML;
  const menuButton = document.getElementById('nav-menu-btn');
  const mobileMenu = document.getElementById('nav-mobile-menu');
  if (menuButton && mobileMenu) {
    const setOpen = (open) => { mobileMenu.hidden = !open; menuButton.setAttribute('aria-expanded', String(open)); };
    menuButton.addEventListener('click', () => setOpen(mobileMenu.hidden));
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !mobileMenu.hidden) { setOpen(false); menuButton.focus(); }
    });
  }

  if (!document.querySelector('link[rel="icon"]')) {
    const icon = document.createElement('link'); icon.rel = 'icon'; icon.href = abs('assets/images/favicon.svg'); icon.type = 'image/svg+xml'; document.head.appendChild(icon);
  }
  if (!document.querySelector('link[rel="manifest"]')) {
    const manifest = document.createElement('link'); manifest.rel = 'manifest'; manifest.href = abs('manifest.webmanifest'); document.head.appendChild(manifest);
  }
  if (!document.querySelector('link[rel="apple-touch-icon"]')) {
    const touchIcon = document.createElement('link'); touchIcon.rel = 'apple-touch-icon'; touchIcon.href = abs('assets/images/buddy-icon-192.png'); document.head.appendChild(touchIcon);
  }

  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    window.addEventListener('load', () => { navigator.serviceWorker.register(abs('service-worker.js'), { scope: NAV_BASE }).catch(() => {}); });
  }

  const style = document.createElement('style');
  style.textContent = `
    .nav-active { color: var(--text) !important; background: var(--card2) !important; border-radius: 8px; }
    .nav-more { position: relative; }
    .nav-more-btn { cursor: pointer; }
    .nav-more-menu { display: none; position: absolute; top: 100%; right: 0; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 8px; min-width: 260px; max-height: min(70vh, 640px); overflow: auto; z-index: 200; box-shadow: var(--shadow2); }
    .nav-more-group { padding: 10px 14px 4px; font-size: .72rem; letter-spacing: .04em; text-transform: uppercase; color: var(--text3); }
    .nav-more-menu a { display: block; padding: 8px 14px; border-radius: 8px; font-size: .83rem; color: var(--text2); transition: all .15s; }
    .nav-more-menu a:hover { background: var(--card2); color: var(--text); }
    .nav-more-menu.open { display: block; }
    .nav-menu-btn, .nav-mobile-menu { display: none; }
    nav[aria-label="Personal and business tasks"] { position: static; }
    @media (max-width: 900px) {
      .nav-menu-btn { display: inline-flex; min-height: 44px; }
      .nav-mobile-menu:not([hidden]) { display: grid; max-height: 70vh; overflow-y: auto; padding: 8px 16px 16px; background: var(--card); }
      .nav-mobile-menu a { padding: 12px 8px; color: var(--text); border-bottom: 1px solid var(--border); }
    }
  `;
  document.head.appendChild(style);

  if (!document.querySelector('script[data-dreamco-page-actions]')) {
    const pageActions = document.createElement('script');
    pageActions.src = 'page-actions.js?v=3';
    pageActions.defer = true;
    pageActions.dataset.dreamcoPageActions = 'true';
    document.head.appendChild(pageActions);
  }
  if (!document.querySelector('script[data-dreamco-theme]')) {
    const theme = document.createElement('script');
    theme.src = 'theme.js';
    theme.dataset.dreamcoTheme = 'true';
    document.head.appendChild(theme);
  }
})();

function toggleMoreMenu(e) {
  e.preventDefault();
  document.getElementById('nav-more-menu').classList.toggle('open');
}
document.addEventListener('click', function(e) {
  const menu = document.getElementById('nav-more-menu');
  if (menu && !e.target.closest('.nav-more')) menu.classList.remove('open');
});

// Page truth: label features the pages feature audit found to be stubs.
(() => {
  if (document.querySelector('script[data-page-truth]')) return;
  const script = document.createElement('script');
  script.src = new URL('page-truth.js', document.currentScript.src).href;
  script.defer = true;
  script.dataset.pageTruth = 'true';
  document.head.appendChild(script);
})();

// Shared repository controls are loaded once after the page is ready.
(() => {
  if (document.querySelector('script[data-repository-actions]')) return;
  const script = document.createElement('script');
  script.src = new URL('repository-actions.js', document.currentScript.src).href;
  script.dataset.repositoryActions = 'true';
  document.head.appendChild(script);
})();

(() => {
  const bar = document.createElement("nav");
  bar.setAttribute("aria-label", "Personal and business tasks");
  const links = [
    ['general-intelligence.html', 'Evidence & Review'],
    ["https://github.com/DreamCo-Technologies/Dreamcobots/settings/secrets/actions", "Add host secrets"],
    ["https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/.env.example", "Secret names"],
    ["https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/reports/DAILY_PRODUCTION_SCAN.md", "Production scan"],
    ["https://github.com/DreamCo-Technologies/Dreamcobots/settings/pages", "Pages source"],
    ["https://dashboard.stripe.com/apikeys", "Stripe keys"],
    ["actions.html", "Task buttons"],
    ["chat-buttons.html", "This chat"],
    ["buddy.html", "Ask Buddy"]
  ];
  links.forEach(([href, label]) => {
    const link = document.createElement("a");
    link.href = href;
    link.textContent = label;
    link.className = "btn btn-outline";
    if (href.startsWith("http")) link.target = "_blank";
    bar.appendChild(link);
  });
  document.body.prepend(bar);
  const search = document.createElement("form");
  search.action = "training-sources.html";
  search.innerHTML = '<input name="q" aria-label="Search training sources" placeholder="Search models, movies, lectures, ebooks"><button class="btn btn-primary" type="submit">Search</button>';
  document.body.prepend(search);
})();

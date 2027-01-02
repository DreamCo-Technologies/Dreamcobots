(function () {
  'use strict';

  const index = window.BUDDY_ROUTING_INDEX || { summary: { profiles: 0, capabilities: 0 }, bots: [] };
  const modelPolicy = window.BUDDY_MODEL_ROUTER || { defaultMode: 'free', connectors: [] };
  const certifications = window.BUDDY_CAPABILITY_CERTIFICATIONS || { summary: {}, bots: {} };
  const setupCatalog = window.BUDDY_SETUP_CATALOG || { repository: {}, summary: {}, launchers: [] };
  const modelProgress = window.BUDDY_MODEL_PROGRESS_CENTER || { summary: {}, providerOnboarding: [] };
  const behaviorCatalog = window.BUDDY_COMMUNICATION_BEHAVIOR || { trait_groups: [], self_report_dimensions: [], contexts: {} };
  const successProgram = window.BUDDY_SUCCESS_PROGRAM || { questionnaire: [], intent_detection: { modes: [] } };
  const bots = index.bots.map(unpack);
  const botBySlug = new Map(bots.map((bot) => [bot.slug, bot]));
  const launcherById = new Map(setupCatalog.launchers.map((launcher) => [launcher.id, launcher]));

  function inferIntent(objective) {
    const rules = [
      ['Fix', [/\bfix\b/i, /\bdebug\b/i, /\brepair\b/i, /\bfail(?:ed|ing|ure)?\b/i, /\berror\b/i, /\bbroken\b/i]],
      ['Create', [/\bcreate\b/i, /\bmake (?:a|an|my)\b/i, /\bmovie\b/i, /\bmusic\b/i, /\bimage\b/i, /\bvideo\b/i, /\bstory\b/i, /\bdesign\b/i]],
      ['Discover', [/\bfind\b/i, /\bsearch\b/i, /\bresearch\b/i, /\bdiscover\b/i, /\bcompare\b/i, /\bwhat (?:can|should|is|are)\b/i, /\bhelp me figure\b/i]],
      ['Plan', [/\bplan\b/i, /\bstrategy\b/i, /\broadmap\b/i, /\bscope\b/i, /\bestimate\b/i, /\bprepare\b/i]],
      ['Build', [/\bbuild\b/i, /\bcode\b/i, /\bimplement\b/i, /\bprototype\b/i, /\bdeploy\b/i, /\bconnect\b/i, /\bset up\b/i]],
    ];
    const ranked = rules.map(([intent, patterns]) => ({ intent, score: patterns.filter((pattern) => pattern.test(objective)).length }))
      .sort((a, b) => b.score - a.score);
    return ranked[0]?.score ? ranked[0].intent : 'Discover';
  }

  function successProfileContext() {
    try {
      const profile = JSON.parse(localStorage.getItem('buddy-success-profile-v1') || 'null');
      if (!profile?.shareWithBots || !profile.answers) return '';
      const labels = new Map((successProgram.questionnaire || []).map((question) => [question.id, question.label]));
      const allowed = ['primary_outcome', 'success_measure', 'timeline', 'hours_available', 'skills', 'business_stage', 'offer', 'customers', 'industries', 'owned_assets', 'effort_preference', 'budget_range'];
      return allowed.flatMap((id) => {
        const value = profile.answers[id];
        return value === undefined || value === '' ? [] : [`${labels.get(id) || id}: ${value}`];
      }).join(' | ').slice(0, 1500);
    } catch (_error) {
      return '';
    }
  }

  const input = document.getElementById('buddy-input');
  const sendButton = document.getElementById('buddy-send');
  const thread = document.getElementById('buddy-thread');
  const welcome = document.getElementById('buddy-welcome');
  const routeStatus = document.getElementById('buddy-route-status');
  const starters = document.getElementById('buddy-starters');
  const freeButton = document.getElementById('model-free');
  const premiumButton = document.getElementById('model-premium');
  const premiumPanel = document.getElementById('premium-panel');
  const premiumProvider = document.getElementById('premium-provider');
  const premiumModelId = document.getElementById('premium-model-id');
  const premiumApproval = document.getElementById('premium-approval');
  const premiumBack = document.getElementById('premium-back');
  const specialistOpen = document.getElementById('specialist-open');
  const specialistDialog = document.getElementById('specialist-dialog');
  const specialistSearch = document.getElementById('specialist-search');
  const specialistResults = document.getElementById('specialist-results');
  const specialistClose = document.getElementById('specialist-close');
  const specialistSummary = document.getElementById('specialist-summary');
  const localOpen = document.getElementById('local-open');
  const localDialog = document.getElementById('local-dialog');
  const localClose = document.getElementById('local-close');
  const localStatus = document.getElementById('local-status');
  const localStatusDetail = document.getElementById('local-status-detail');
  const localStatusDot = document.getElementById('local-status-dot');
  const localPause = document.getElementById('local-pause');
  const localAudit = document.getElementById('local-audit');
  const boundaryOpen = document.getElementById('boundary-open');
  const boundaryDialog = document.getElementById('boundary-dialog');
  const boundaryClose = document.getElementById('boundary-close');
  const boundaryForm = document.getElementById('boundary-form');
  const setupDialog = document.getElementById('setup-dialog');
  const setupClose = document.getElementById('setup-close');
  const setupTitle = document.getElementById('setup-title');
  const setupEyebrow = document.getElementById('setup-eyebrow');
  const setupOptions = document.getElementById('setup-options');
  const setupCount = document.getElementById('setup-count');
  const setupStatus = document.getElementById('setup-status');
  const setupRun = document.getElementById('setup-run');
  const setupWorkspace = document.getElementById('setup-workspace');
  const scheduleControls = document.getElementById('schedule-controls');
  const scheduleOpen = document.getElementById('schedule-open');
  const scheduleDialog = document.getElementById('schedule-dialog');
  const scheduleClose = document.getElementById('schedule-close');
  const scheduleList = document.getElementById('schedule-list');
  const scheduleSummary = document.getElementById('schedule-summary');
  const taskOpen = document.getElementById('task-open');
  const taskCount = document.getElementById('task-count');
  const taskDialog = document.getElementById('task-dialog');
  const taskClose = document.getElementById('task-close');
  const taskCreateForm = document.getElementById('task-create-form');
  const taskObjective = document.getElementById('task-objective');
  const taskMode = document.getElementById('task-mode');
  const taskFilter = document.getElementById('task-filter');
  const taskSummary = document.getElementById('task-summary');
  const taskList = document.getElementById('task-list');
  const params = new URLSearchParams(location.search);
  const preferredSlug = params.get('bot') || '';
  let activeSlug = preferredSlug;
  let ownerSelectedSpecialist = Boolean(preferredSlug);
  let mode = 'Build';
  let manualModeForNextMessage = false;
  let modelMode = modelPolicy.defaultMode || 'free';
  let localBridgePaused = false;
  let boundaryPreferences = loadBoundaryPreferences();
  let activeLauncher = null;
  let executionMode = 'now';
  let selectedSetupOptions = new Set();
  let activeConversationId = null;
  const conversationStorageKey = 'buddy-active-conversation-v1';
  let scheduledTaskRunning = false;
  const scheduleStorageKey = 'buddy-scheduled-tasks-v2';
  const taskStorageKey = 'buddy-current-tasks-v1';

  function defaultBehaviorTraits() {
    return Object.fromEntries(behaviorCatalog.trait_groups.flatMap((group) => group.traits || []).map((trait) => [trait.id, trait.default]));
  }

  function loadBoundaryPreferences() {
    const defaults = {
      guidanceDepth: 'standard',
      riskDisclosure: 'detailed',
      approvalMode: 'confirm_each_external_action',
      moneyActionMode: 'plan_only',
      professionalSupport: 'draft_and_prepare',
      communicationStyle: 'conversational',
      relationshipStyle: 'teammate',
      voiceToneAdaptation: false,
      behaviorTraits: defaultBehaviorTraits(),
      selfReportDimensions: {},
    };
    try {
      const saved = JSON.parse(localStorage.getItem('buddy-boundary-preferences-v1') || '{}');
      return {
        ...defaults,
        ...saved,
        behaviorTraits: { ...defaults.behaviorTraits, ...(saved.behaviorTraits || {}) },
        selfReportDimensions: saved.selfReportDimensions || {},
      };
    } catch (_error) {
      return defaults;
    }
  }

  function updatePlanSetupVisibility() {
    starters.hidden = mode !== 'Plan';
  }

  const localHash = new URLSearchParams(location.hash.slice(1));
  if (localHash.has('buddy-local-token')) {
    sessionStorage.setItem('buddy-local-token', localHash.get('buddy-local-token'));
    history.replaceState(null, '', `${location.pathname}${location.search}`);
  }
  const localToken = sessionStorage.getItem('buddy-local-token') || '';

  const stopWords = new Set([
    'about', 'after', 'again', 'also', 'because', 'before', 'build', 'buddy', 'could', 'create',
    'from', 'have', 'help', 'into', 'make', 'need', 'please', 'should', 'that', 'their', 'then',
    'this', 'through', 'using', 'want', 'with', 'would', 'your',
  ]);
  const synonyms = {
    account: ['authentication', 'connection', 'provider', 'signup'],
    app: ['application', 'software', 'code', 'device'], application: ['app', 'software', 'code'],
    authentication: ['account', 'connection', 'credential', 'oauth'],
    bug: ['debug', 'error', 'failure'], class: ['course', 'education', 'learning'],
    code: ['coding', 'software', 'development'], course: ['class', 'education', 'learning'],
    database: ['data', 'server', 'integration'], device: ['app', 'connection', 'automation'],
    connection: ['account', 'api', 'authentication', 'integration'],
    domain: ['website', 'dns', 'hosting', 'launch'], game: ['gaming', 'player', 'simulation'],
    actor: ['video', 'media', 'creative', 'production'], car: ['vehicle', 'automotive', 'simulation', 'repair'],
    house: ['building', 'construction', 'real', 'estate', 'simulation'], movie: ['film', 'video', 'media', 'creative', 'production'],
    simulation: ['game', 'training', 'model', 'practice'], vehicle: ['car', 'automotive', 'repair', 'simulation'],
    invention: ['prototype', 'patent', 'design', 'research'], job: ['career', 'employment', 'hiring'],
    money: ['finance', 'income', 'revenue'], prototype: ['design', 'development', 'testing', 'simulation'],
    property: ['real', 'estate', 'commercial'], server: ['database', 'api', 'integration'],
    provider: ['account', 'api', 'connection', 'resource'], resource: ['account', 'connection', 'model', 'provider', 'tool'],
    signup: ['account', 'authentication', 'connection', 'provider'],
    song: ['music', 'audio', 'production'], video: ['media', 'creative', 'production'],
    website: ['responsive', 'web', 'software', 'domain'],
  };

  function normalize(value) {
    return String(value || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  }

  function tokens(value) {
    const base = normalize(value).split(/\s+/).filter((token) => token.length >= 3 && !stopWords.has(token));
    const expanded = new Set(base);
    base.forEach((token) => (synonyms[token] || []).forEach((item) => expanded.add(item)));
    return expanded;
  }

  function unpack(row) {
    return {
      slug: row[0], name: row[1], division: row[2], category: row[3], mission: row[4],
      capabilities: String(row[5] || '').split(' | ').filter(Boolean), emoji: row[6] || 'B',
    };
  }

  function capabilityMatches(bot, objective) {
    const normalizedObjective = normalize(objective);
    const objectiveTokens = tokens(objective);
    return bot.capabilities.map((capability) => {
      const overlap = [...tokens(capability)].filter((token) => objectiveTokens.has(token)).length;
      return { capability, score: (normalizedObjective.includes(normalize(capability)) ? 80 : 0) + overlap * 14 };
    }).filter((match) => match.score > 0).sort((a, b) => b.score - a.score || a.capability.localeCompare(b.capability));
  }

  function score(bot, objective) {
    const normalizedObjective = normalize(objective);
    const objectiveTokens = tokens(objective);
    const overlap = (value, weight) => [...tokens(value)].filter((token) => objectiveTokens.has(token)).length * weight;
    let total = 0;
    if (normalizedObjective.includes(normalize(bot.name))) total += 180;
    if (normalizedObjective.includes(normalize(bot.slug))) total += 220;
    total += overlap(`${bot.name} ${bot.slug}`, 20);
    total += overlap(`${bot.division} ${bot.category}`, 8);
    total += overlap(bot.mission, 3);
    total += capabilityMatches(bot, objective).reduce((sum, match) => sum + match.score, 0);
    return total;
  }

  function localModelPlan() {
    const connectorId = modelMode === 'premium' ? premiumProvider.value : 'buddy_native';
    const connector = modelPolicy.connectors.find((item) => item.id === connectorId)
      || modelPolicy.connectors.find((item) => item.mode === modelMode)
      || { id: 'buddy_native', label: 'Buddy Native' };
    const paidApproved = modelMode === 'premium' && premiumApproval.checked;
    return {
      mode: modelMode,
      connector,
      selectedModelId: premiumModelId.value.trim() || 'provider_default_for_task',
      status: modelMode === 'free'
        ? 'free_route_ready'
        : paidApproved ? 'configuration_required' : 'paid_approval_required',
      paidUseApprovedForThisRequest: paidApproved,
      automaticPaidUpgrade: false,
      providerCallExecuted: false,
    };
  }

  function communicationContext(objective) {
    const value = normalize(objective);
    if (/\b(emergency|urgent danger|call 911|crisis)\b/.test(value)) return 'emergency';
    if (/\b(law|legal|court|contract|patent|trademark|attorney|lawyer)\b/.test(value)) return 'legal';
    if (/\b(medical|health|doctor|nurse|medicine|symptom|therapy)\b/.test(value)) return 'medical';
    if (/\b(finance|financial|money|loan|credit|tax|investment|payment)\b/.test(value)) return 'financial';
    if (/\b(government|federal|state agency|grant|public benefit|procurement)\b/.test(value)) return 'government';
    if (/\b(business|client|customer|sales|professional|company|employee)\b/.test(value)) return 'business';
    if (/\b(teach|teacher|student|school|course|lesson|education)\b/.test(value)) return 'education';
    if (/\b(movie|music|story|art|creative|video|game)\b/.test(value)) return 'creative';
    return 'casual';
  }

  function communicationPlan(objective) {
    const contextId = communicationContext(objective);
    const context = behaviorCatalog.contexts?.[contextId] || { slang_allowed: true, trait_floors: {} };
    const traits = { ...defaultBehaviorTraits(), ...boundaryPreferences.behaviorTraits };
    Object.entries(context.trait_floors || {}).forEach(([id, floor]) => {
      traits[id] = Math.max(Number(traits[id] || 0), Number(floor));
    });
    Object.entries(context.trait_ceilings || {}).forEach(([id, ceiling]) => {
      traits[id] = Math.min(Number(traits[id] || 0), Number(ceiling));
    });
    const professional = !['casual', 'creative'].includes(contextId);
    return {
      context: contextId,
      traits,
      selfReportDimensions: boundaryPreferences.selfReportDimensions || {},
      slangAllowed: Boolean(context.slang_allowed) && !professional,
      professionalOverride: professional,
      voiceCueAdaptation: Boolean(boundaryPreferences.voiceToneAdaptation),
      hiddenPsychologicalInference: false,
      diagnosisPerformed: false,
    };
  }

  function executionKind(objective) {
    const value = normalize(objective);
    if (/\b(game|simulation)\b/.test(value)) return 'interactive_project';
    if (/\b(movie|music video|video|voice|image|creative)\b/.test(value)) return 'creative_project';
    if (/\b(code|app|website|prototype|software|debug|repository)\b/.test(value)) return 'vibe_code_project';
    if (/\b(search|research|compare|find)\b/.test(value)) return 'research_task';
    return 'general_task';
  }

  function localRoute(objective) {
    const preferred = ownerSelectedSpecialist ? botBySlug.get(activeSlug) : undefined;
    const ranked = bots.map((bot) => ({ bot, score: score(bot, objective) }))
      .sort((a, b) => b.score - a.score || a.bot.slug.localeCompare(b.bot.slug));
    const fallback = botBySlug.get('dreambot') || ranked[0]?.bot;
    const continuation = !preferred && (ranked[0]?.score || 0) < 20 ? botBySlug.get(activeSlug) : undefined;
    const onboarding = !preferred && isResourceOnboardingRequest(objective) ? botBySlug.get('global-bot-network') : undefined;
    const selected = preferred || onboarding || continuation || ranked[0]?.bot || fallback;
    const matched = selected ? capabilityMatches(selected, objective).slice(0, 5).map((item) => item.capability) : [];
    return {
      objective,
      interactionMode: mode === 'Plan' ? 'plan' : 'direct_task',
      planningControlsOptional: true,
      selected,
      matchedCapabilities: matched,
      coverage: index.summary,
      topScore: ranked[0]?.score || 0,
      modelPlan: localModelPlan(),
      execution: {
        status: 'sandbox_task_packet_ready',
        kind: executionKind(objective),
        freeformPromptAccepted: true,
        guidedSetupRequired: false,
      },
      communicationPlan: communicationPlan(objective),
      discovery: localDiscovery(objective, ranked[0]?.score || 0),
    };
  }

  function localDiscovery(objective, topScore) {
    const uncertain = topScore < 20 || /\b(not sure|do not know|don't know|figure out|where do i start|anything)\b/i.test(objective);
    const normalized = objective.toLowerCase();
    const role = normalized.match(/invest|investment|stock|portfolio|financial advisor|retirement|loan|credit|tax|accountant/)
      ? { id: 'financial education assistant', boundary: 'I can explain, calculate, organize, draft, and prepare questions. Regulated advice and transactions still require the appropriate licensed person or institution.' }
      : normalized.match(/medical|diagnose|symptom|medicine|health|therapy|doctor|nurse|psychiatrist|psychologist/)
        ? { id: 'health information assistant', boundary: 'I can explain general information, organize records, draft questions, and help prepare for care. I do not diagnose, prescribe, claim a clinical role, or replace a qualified clinician.' }
        : normalized.match(/legal advice|lawsuit|court|contract|patent|trademark|immigration|lawyer|attorney/)
          ? { id: 'legal information assistant', boundary: 'I can explain general information, organize evidence, compare official sources, and prepare drafts and questions. I do not claim to be a lawyer, represent anyone, or replace qualified legal review.' }
          : { id: 'task partner', boundary: 'I can teach, plan, draft, test, and coordinate. Live account changes, purchases, filings, messages, or publications require a configured adapter and exact approval.' };
    return {
      needsQuestion: uncertain,
      question: 'What would a successful result let you do, even if you do not know the steps yet?',
      role,
      boundaryPreferences,
    };
  }

  function showBuddyModelAuthNotice() {
    const notice = document.getElementById('buddy-model-auth-notice');
    if (!notice || !notice.hidden) return;
    notice.hidden = false;
  }

  async function routePrompt(objective) {
    const fallback = localRoute(objective);
    const staticPreview = location.hostname.endsWith('.github.io') || location.port === '8765';
    if (!location.protocol.startsWith('http') || staticPreview) {
      return { ...fallback, previewOnly: true, providerCallExecuted: false };
    }
    try {
      const response = await fetch('/api/buddy/route-capability', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({
          objective,
          interactionMode: mode === 'Plan' ? 'plan' : 'direct_task',
          successContext: successProfileContext() || undefined,
          preferredBotSlug: ownerSelectedSpecialist ? activeSlug : (fallback.topScore < 20 ? activeSlug || undefined : undefined),
          requestedCapabilities: [],
          liveActionRequested: false,
          modelMode,
          modelConnectorId: modelMode === 'premium' ? premiumProvider.value : 'buddy_native',
          selectedModelId: modelMode === 'premium' ? premiumModelId.value.trim() || undefined : undefined,
          approvePaidModelForThisRequest: modelMode === 'premium' && premiumApproval.checked,
        }),
      });
      // Keep the local routing fallback; show a one-time sign-in notice on 401 (no console spam).
      if (response.status === 401) {
        showBuddyModelAuthNotice();
        return fallback;
      }
      if (!response.ok) return fallback;
      const result = await response.json();
      const notice = document.getElementById('buddy-model-auth-notice');
      if (notice) notice.hidden = true;
      return {
        ...result,
        discovery: fallback.discovery,
        execution: result.execution || fallback.execution,
        communicationPlan: fallback.communicationPlan,
        selected: {
          slug: result.selected.slug,
          name: result.selected.display_name,
          division: result.selected.division,
          category: result.selected.category,
          emoji: botBySlug.get(result.selected.slug)?.emoji || 'B',
        },
      };
    } catch (_error) {
      return fallback;
    }
  }

  function addUserMessage(text) {
    const row = document.createElement('article');
    row.className = 'buddy-chat-row user';
    const bubble = document.createElement('div');
    bubble.className = 'buddy-chat-bubble';
    bubble.textContent = text;
    row.append(bubble);
    thread.append(row);
  }

  function responseLead(taskMode, communication) {
    const leads = {
      Build: 'I will turn that into a bounded build and start with the smallest working version.',
      Fix: 'I will reproduce the problem, isolate the cause, and keep each repair reversible.',
      Create: 'I will shape that direction into a clear creative brief, prototype, and review loop.',
      Plan: 'I will organize the decisions, costs, risks, evidence, and next actions.',
      Discover: 'You do not need to know the steps. I will help define the result, teach unfamiliar parts, and begin with a safe practice task.',
    };
    const relationship = boundaryPreferences.relationshipStyle || 'teammate';
    const introductions = {
      teammate: 'Let us work through it together.',
      best_friend: 'I am with you on this.',
      coach: 'We will make the goal concrete and keep progress visible.',
      teacher: 'I will handle the work while explaining the parts that help you learn.',
      creative_partner: 'Let us shape the idea and test the strongest direction.',
      business_partner: 'I will focus on the result, evidence, cost, and practical value.',
      concierge: 'I will organize the moving parts and keep the next step easy.',
    };
    const direct = Number(communication?.traits?.directness || 0) >= 0.85;
    return `${direct ? '' : `${introductions[relationship] || introductions.teammate} `}${leads[taskMode] || leads.Build}`.trim();
  }

  function planSteps(taskMode) {
    const steps = {
      Build: ['Confirm the result and acceptance checks.', 'Create the smallest testable version.', 'Run sandbox checks and show the evidence.'],
      Fix: ['Reproduce the failure.', 'Repair the smallest responsible area.', 'Rerun the affected checks and keep rollback ready.'],
      Create: ['Set the audience, rights, and creative goal.', 'Build a reviewable draft or prototype.', 'Test quality, safety, and export requirements.'],
      Plan: ['Clarify the decision and constraints.', 'Compare practical routes, costs, and risks.', 'Prepare an approval-ready next action.'],
      Discover: ['Describe what success should feel or look like.', 'Map the missing knowledge, tools, specialists, permissions, and costs.', 'Practice each unfamiliar step in a sandbox before doing anything live.'],
    };
    return steps[taskMode] || steps.Build;
  }

  function isResourceOnboardingRequest(objective) {
    const value = normalize(objective);
    const accountIntent = /\b(account|accounts|signup|sign up|connect|connection|authenticate|authentication)\b/.test(value);
    const resourceIntent = /\b(500|all resources|all providers|model providers|ai resources|tools and models)\b/.test(value);
    return accountIntent && resourceIntent;
  }

  function runCertification(selected, output, button) {
    const certification = certifications.bots?.[selected.slug];
    button.disabled = true;
    if (!certification) {
      output.textContent = 'No generated certification was found for this specialist. Regenerate the fleet test report before using it live.';
      return;
    }
    const passed = Number(certification.capabilityTestsPassed || 0);
    const total = Number(certification.declaredCapabilityCount || 0);
    const failed = Number(certification.capabilityTestsFailed || 0);
    output.textContent = failed === 0
      ? `${selected.name} passed ${passed.toLocaleString()} of ${total.toLocaleString()} repository-controlled sandbox capability contracts. External provider behavior still needs configured adapters and provider sandboxes.`
      : `${selected.name} has ${failed.toLocaleString()} failed sandbox capability contracts out of ${total.toLocaleString()}. Keep live actions off until repaired.`;
    button.textContent = failed === 0 ? 'Capability tests passed' : 'Review failed tests';
  }

  function addBuddyMessage(result) {
    const selected = result.selected || { slug: 'dreambot', name: 'DreamBot', division: 'CommandCore', emoji: 'B' };
    const row = document.createElement('article');
    row.className = 'buddy-chat-row assistant';
    const avatar = document.createElement('img');
    avatar.className = 'buddy-chat-avatar';
    avatar.src = 'assets/images/buddy-icon-192.png';
    avatar.alt = 'Buddy';
    const bubble = document.createElement('div');
    bubble.className = 'buddy-chat-bubble';

    const heading = document.createElement('div');
    heading.className = 'buddy-specialist-heading';
    const specialistEmoji = document.createElement('span');
    specialistEmoji.setAttribute('aria-hidden', 'true');
    specialistEmoji.textContent = selected.emoji || 'B';
    const specialistName = document.createElement('strong');
    specialistName.textContent = `Buddy with ${selected.name}`;
    heading.append(specialistEmoji, specialistName);

    if (result.previewOnly) {
      specialistName.textContent = 'Buddy · Pages preview';
      const previewLead = document.createElement('p');
      previewLead.textContent = 'I can help you test the interface, specialist matching, and local task packet flow here.';
      const previewBoundary = document.createElement('p');
      previewBoundary.className = 'buddy-preview-boundary';
      previewBoundary.textContent = 'This GitHub Pages preview does not run a language model, call a provider, execute repository work, or access your accounts. The response below is a local routing preview—not an AI-generated answer.';
      const previewPlan = document.createElement('ol');
      previewPlan.className = 'buddy-plan-list';
      planSteps(mode).forEach((step) => {
        const item = document.createElement('li');
        item.textContent = step;
        previewPlan.append(item);
      });
      bubble.append(heading, previewLead, previewBoundary, previewPlan);
      row.append(avatar, bubble);
      thread.append(row);
      return;
    }

    const lead = document.createElement('p');
    lead.textContent = responseLead(mode, result.communicationPlan);
    const route = document.createElement('p');
    const directTask = result.interactionMode !== 'plan' && mode !== 'Plan';
    route.textContent = directTask
      ? `I matched this to ${selected.name} in ${selected.division} and prepared a repository-controlled task packet from your exact message. No code or external action has executed. Outside accounts, purchases, signups, messages, publications, and data changes still pause for the required connection and your exact approval.`
      : `I matched this to ${selected.name} in ${selected.division}. I will organize the work and pause before any outside account, purchase, signup, message, publication, or data change.`;
    bubble.append(heading, lead, route);

    if (successProfileContext()) {
      const profileNote = document.createElement('p');
      profileNote.className = 'buddy-success-context-note';
      profileNote.textContent = 'I included your opted-in Success Profile summary so this specialist can fit the plan to your goals, time, skills, assets, effort, and budget preferences.';
      bubble.append(profileNote);
    }

    if (directTask) {
      const workStatus = document.createElement('div');
      workStatus.className = 'buddy-direct-task-status';
      const workTitle = document.createElement('strong');
      workTitle.textContent = 'Task packet prepared';
      const workDetail = document.createElement('p');
      const profileCount = Number(result.coverage?.profilesSearched || result.coverage?.profiles || index.summary.profiles || 0);
      const capabilityCount = Number(result.coverage?.declaredCapabilitiesSearched || result.coverage?.capabilities || index.summary.capabilities || 0);
      workDetail.textContent = `Buddy checked ${profileCount.toLocaleString()} specialist profiles and ${capabilityCount.toLocaleString()} declared capabilities and prepared a task packet. No repository code or external action has executed. Planning buttons are optional; keep chatting to add details or change direction.`;
      workStatus.append(workTitle, workDetail);
      bubble.append(workStatus);
    } else {
      const planList = document.createElement('ol');
      planList.className = 'buddy-plan-list';
      planSteps(mode).forEach((step) => {
        const item = document.createElement('li');
        item.textContent = step;
        planList.append(item);
      });
      bubble.append(planList);
    }

    if (isResourceOnboardingRequest(result.objective || '')) {
      const onboarding = document.createElement('div');
      onboarding.className = 'buddy-resource-onboarding';
      const summary = document.createElement('p');
      const targetCount = Number(modelProgress.summary?.modelTargets || 500);
      const providerCount = Number(modelProgress.summary?.providerSources || 100);
      const accountMaximum = Number(modelProgress.summary?.providerAccountMaximum || providerCount);
      summary.textContent = `${targetCount.toLocaleString()} catalog targets map to ${providerCount.toLocaleString()} provider setups, with at most ${accountMaximum.toLocaleString()} provider account handoffs. Buddy prepares the queue; protected provider steps stay user-supervised.`;
      const open = document.createElement('a');
      open.href = 'connections.html?onboarding=all';
      open.textContent = 'Open all-resource setup queue';
      onboarding.append(summary, open);
      bubble.append(onboarding);
    }

    if (result.discovery?.needsQuestion || mode === 'Discover') {
      const discovery = document.createElement('div');
      discovery.className = 'buddy-discovery-question';
      const label = document.createElement('strong');
      label.textContent = 'One question to aim us';
      const question = document.createElement('p');
      question.textContent = result.discovery?.question || 'What would a successful result let you do?';
      discovery.append(label, question);
      bubble.append(discovery);
    }
    if (result.discovery?.role?.boundary) {
      const boundary = document.createElement('p');
      boundary.className = 'buddy-role-boundary';
      boundary.textContent = `${result.discovery.role.id}: ${result.discovery.role.boundary}`;
      bubble.append(boundary);
    }
    if (result.discovery?.boundaryPreferences) {
      const preferences = result.discovery.boundaryPreferences;
      const preferenceNote = document.createElement('p');
      preferenceNote.className = 'buddy-role-boundary';
      preferenceNote.textContent = `Your settings: ${preferences.relationshipStyle.replaceAll('_', ' ')} relationship, ${preferences.communicationStyle.replaceAll('_', ' ')} style, ${preferences.riskDisclosure} risk detail, ${preferences.moneyActionMode.replaceAll('_', ' ')} for money actions. Exact approval remains required for every outside action.`;
      bubble.append(preferenceNote);
    }
    if (result.communicationPlan) {
      const communicationNote = document.createElement('p');
      communicationNote.className = 'buddy-role-boundary';
      communicationNote.textContent = result.communicationPlan.professionalOverride
        ? `${result.communicationPlan.context} context: professional language, evidence, uncertainty, and risk boundaries are enforced.`
        : `${result.communicationPlan.context} context: your saved communication style is active. Buddy does not infer a diagnosis or hidden psychological profile.`;
      bubble.append(communicationNote);
    }

    if (result.matchedCapabilities?.length) {
      const list = document.createElement('div');
      list.className = 'buddy-capability-list';
      result.matchedCapabilities.slice(0, 4).forEach((capability) => {
        const chip = document.createElement('span');
        chip.textContent = capability;
        list.append(chip);
      });
      bubble.append(list);
    }

    const modelNote = document.createElement('div');
    modelNote.className = 'buddy-model-note';
    const modelPlan = result.modelPlan || localModelPlan();
    if (modelPlan.mode === 'free') {
      modelNote.textContent = 'Free mode: Buddy Native prepared this route without calling a paid model.';
    } else if (modelPlan.status === 'paid_approval_required') {
      modelNote.textContent = 'Premium is selected, but no provider call is allowed until you approve this one message.';
    } else if (modelPlan.status === 'configuration_required') {
      modelNote.textContent = `${modelPlan.connector?.label || 'The premium provider'} needs a backend connection. Buddy used the free local route instead and did not charge anything.`;
    } else {
      modelNote.textContent = `${modelPlan.connector?.label || 'Premium'} is approved for this message. Provider use still runs only through the authenticated backend adapter.`;
    }
    bubble.append(modelNote);

    const testResult = document.createElement('div');
    testResult.className = 'buddy-test-result';
    testResult.hidden = true;
    const actions = document.createElement('div');
    actions.className = 'buddy-response-actions';
    const testButton = document.createElement('button');
    testButton.type = 'button';
    testButton.textContent = 'Test capabilities';
    testButton.addEventListener('click', () => {
      testResult.hidden = false;
      runCertification(selected, testResult, testButton);
    });
    const prospectus = document.createElement('a');
    prospectus.href = `bots.html?prospectus=${encodeURIComponent(selected.slug)}`;
    prospectus.textContent = 'View specialist';
    const calculator = document.createElement('a');
    calculator.href = `calculator.html?bot=${encodeURIComponent(selected.slug)}`;
    calculator.textContent = 'ROI calculator';
    const connections = document.createElement('a');
    connections.href = 'connections.html';
    connections.textContent = 'Connect an app';
    const launch = document.createElement('a');
    launch.href = 'install.html';
    launch.textContent = 'Launch or domain';
    const benchmark = document.createElement('a');
    benchmark.href = 'benchmark-tracker.html';
    benchmark.textContent = 'Benchmark tracker';
    const sourceLab = document.createElement('a');
    sourceLab.href = 'open-model-lab.html';
    sourceLab.textContent = 'Open-source lab';
    const dataControl = document.createElement('a');
    dataControl.href = 'data-control.html';
    dataControl.textContent = 'Data & memory';
    const repository = document.createElement('a');
    repository.href = setupCatalog.repository.url || 'https://github.com/DreamCo-Technologies/Dreamcobots';
    repository.target = '_blank';
    repository.rel = 'noopener';
    repository.textContent = 'GitHub repository';
    const githubActions = document.createElement('a');
    githubActions.href = setupCatalog.repository.actions || 'https://github.com/DreamCo-Technologies/Dreamcobots/actions';
    githubActions.target = '_blank';
    githubActions.rel = 'noopener';
    githubActions.textContent = 'GitHub Actions';
    actions.append(testButton, prospectus, calculator, connections, launch, benchmark, sourceLab, dataControl, repository, githubActions);
    bubble.append(testResult, actions);
    row.append(avatar, bubble);
    thread.append(row);
  }

  function loadCurrentTasks() {
    try {
      const rows = JSON.parse(localStorage.getItem(taskStorageKey) || '[]');
      return Array.isArray(rows) ? rows.filter((row) => row && typeof row.id === 'string' && typeof row.objective === 'string') : [];
    } catch (_error) {
      return [];
    }
  }

  function saveCurrentTasks(tasks) {
    const current = tasks.filter((task) => task.status !== 'completed').slice(-150);
    const completed = tasks.filter((task) => task.status === 'completed').slice(-50);
    localStorage.setItem(taskStorageKey, JSON.stringify([...current, ...completed].slice(-200)));
    renderCurrentTasks();
  }

  function createCurrentTask(objective, taskModeValue = mode, source = 'chat', extra = {}) {
    const tasks = loadCurrentTasks();
    const task = {
      schema: 'dreamco.buddy_current_task.v1',
      id: newTaskId(),
      objective: objective.trim(),
      mode: taskModeValue,
      source,
      status: 'queued',
      specialist: null,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      ...extra,
    };
    tasks.push(task);
    saveCurrentTasks(tasks);
    return task;
  }

  function updateCurrentTask(taskId, updates) {
    const tasks = loadCurrentTasks();
    const selected = tasks.find((task) => task.id === taskId);
    if (!selected) return;
    Object.assign(selected, updates, { updatedAt: new Date().toISOString() });
    saveCurrentTasks(tasks);
  }

  function renderCurrentTasks() {
    const tasks = loadCurrentTasks().sort((a, b) => String(b.updatedAt || '').localeCompare(String(a.updatedAt || '')));
    const current = tasks.filter((task) => task.status !== 'completed');
    taskCount.textContent = String(current.length);
    taskCount.setAttribute('aria-label', `${current.length} current task${current.length === 1 ? '' : 's'}`);
    taskSummary.textContent = current.length
      ? `${current.length} current task${current.length === 1 ? '' : 's'} · ${tasks.filter((task) => task.status === 'ready_for_review').length} ready for review`
      : 'No current tasks';
    const filter = taskFilter.value;
    const visible = tasks.filter((task) => filter === 'all' || (filter === 'current' ? task.status !== 'completed' : task.status === filter));
    taskList.replaceChildren();
    if (!visible.length) {
      const empty = document.createElement('p');
      empty.className = 'buddy-task-empty';
      empty.textContent = 'Add a task here or send Buddy a message. Every request appears in this workspace.';
      taskList.append(empty);
      return;
    }
    visible.forEach((task) => {
      const row = document.createElement('article');
      row.className = 'buddy-task-item';
      const title = document.createElement('strong');
      title.textContent = task.objective;
      const meta = document.createElement('p');
      meta.textContent = `${task.mode} · ${String(task.status).replaceAll('_', ' ')}${task.specialist ? ` · ${task.specialist}` : ''}`;
      const time = document.createElement('small');
      time.textContent = new Date(task.updatedAt || task.createdAt).toLocaleString();
      meta.append(time);
      const actions = document.createElement('div');
      actions.className = 'buddy-task-actions';
      const run = document.createElement('button');
      run.type = 'button';
      run.textContent = task.status === 'ready_for_review' ? 'Run again' : 'Run';
      run.disabled = task.status === 'working';
      run.addEventListener('click', async () => {
        manualModeForNextMessage = true;
        setBuddyMode(task.mode || 'Build');
        input.value = task.objective;
        taskDialog.close();
        await send({ taskId: task.id });
      });
      const pause = document.createElement('button');
      pause.type = 'button';
      pause.textContent = task.status === 'paused' ? 'Resume' : 'Pause';
      pause.disabled = ['completed', 'working'].includes(task.status);
      pause.addEventListener('click', () => updateCurrentTask(task.id, { status: task.status === 'paused' ? 'queued' : 'paused' }));
      const complete = document.createElement('button');
      complete.type = 'button';
      complete.textContent = task.status === 'completed' ? 'Reopen' : 'Complete';
      complete.addEventListener('click', () => updateCurrentTask(task.id, { status: task.status === 'completed' ? 'queued' : 'completed' }));
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.textContent = 'Delete';
      remove.addEventListener('click', () => {
        if (!window.confirm('Delete this task from this device?')) return;
        saveCurrentTasks(loadCurrentTasks().filter((item) => item.id !== task.id));
      });
      actions.append(run, pause, complete, remove);
      row.append(title, meta, actions);
      taskList.append(row);
    });
  }

  function appendInlineMarkdown(parent, value) {
    const pattern = /(\`[^\`]+\`|\*\*[^*]+\*\*|\*[^*]+\*)/g;
    let offset = 0;
    for (const match of value.matchAll(pattern)) {
      const index = match.index || 0;
      if (index > offset) parent.append(document.createTextNode(value.slice(offset, index)));
      const token = match[0];
      let node;
      if (token.startsWith('\`')) {
        node = document.createElement('code');
        node.textContent = token.slice(1, -1);
      } else if (token.startsWith('**')) {
        node = document.createElement('strong');
        node.textContent = token.slice(2, -2);
      } else {
        node = document.createElement('em');
        node.textContent = token.slice(1, -1);
      }
      parent.append(node);
      offset = index + token.length;
    }
    if (offset < value.length) parent.append(document.createTextNode(value.slice(offset)));
  }

  function highlightBuddyCode(codeElement, source, language) {
    const lang = String(language || '').toLowerCase();
    const keywords = new Set(
      lang === 'python' || lang === 'py'
        ? ['def', 'class', 'return', 'if', 'elif', 'else', 'for', 'while', 'import', 'from', 'as', 'try', 'except', 'with', 'async', 'await', 'yield', 'raise', 'pass', 'True', 'False', 'None']
        : ['const', 'let', 'var', 'function', 'return', 'if', 'else', 'for', 'while', 'class', 'new', 'import', 'export', 'from', 'async', 'await', 'try', 'catch', 'throw', 'interface', 'type', 'extends', 'implements', 'switch', 'case', 'break']);
    const pattern = /(\/\/[^\n]*|#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b\d+(?:\.\d+)?\b|\b[A-Za-z_$][\w$]*\b)/g;
    let offset = 0;
    for (const match of source.matchAll(pattern)) {
      const index = match.index || 0;
      if (index > offset) codeElement.append(document.createTextNode(source.slice(offset, index)));
      const token = match[0];
      let kind = '';
      if ((token.startsWith('//') && !['json', 'python', 'py'].includes(lang))
        || (token.startsWith('#') && ['python', 'py', 'bash', 'sh', 'shell'].includes(lang))) kind = 'comment';
      else if (token.startsWith('"') || token.startsWith("'")) kind = 'string';
      else if (/^\d/.test(token)) kind = 'number';
      else if (keywords.has(token)) kind = 'keyword';
      else if (['true', 'false', 'null', 'undefined', 'True', 'False', 'None'].includes(token)) kind = 'literal';
      if (kind) {
        const span = document.createElement('span');
        span.className = 'buddy-code-token-' + kind;
        span.textContent = token;
        codeElement.append(span);
      } else {
        codeElement.append(document.createTextNode(token));
      }
      offset = index + token.length;
    }
    if (offset < source.length) codeElement.append(document.createTextNode(source.slice(offset)));
  }

  function renderSafeMarkdown(container, markdown) {
    container.replaceChildren();
    const lines = String(markdown || '').split(/\r?\n/);
    let paragraph = [];
    let list = null;
    let codeLines = null;
    let codeLanguage = '';

    const flushParagraph = () => {
      if (!paragraph.length) return;
      const p = document.createElement('p');
      appendInlineMarkdown(p, paragraph.join(' '));
      container.append(p);
      paragraph = [];
    };
    const flushList = () => {
      if (list) container.append(list);
      list = null;
    };
    const flushCode = () => {
      if (!codeLines) return;
      const pre = document.createElement('pre');
      const code = document.createElement('code');
      if (codeLanguage) code.className = 'language-' + codeLanguage.replace(/[^a-z0-9_-]/gi, '');
      highlightBuddyCode(code, codeLines.join('\n'), codeLanguage);
      pre.append(code);
      container.append(pre);
      codeLines = null;
      codeLanguage = '';
    };

    for (const line of lines) {
      const fence = line.match(/^\s*```([a-z0-9_-]*)\s*$/i);
      if (fence) {
        flushParagraph();
        flushList();
        if (codeLines) flushCode();
        else { codeLines = []; codeLanguage = fence[1] || ''; }
        continue;
      }
      if (codeLines) { codeLines.push(line); continue; }
      const heading = line.match(/^(#{1,3})\s+(.+)$/);
      if (heading) {
        flushParagraph(); flushList();
        const h = document.createElement('h' + Math.min(4, heading[1].length + 1));
        appendInlineMarkdown(h, heading[2]);
        container.append(h);
        continue;
      }
      const bullet = line.match(/^\s*[-*]\s+(.+)$/);
      const ordered = line.match(/^\s*\d+[.)]\s+(.+)$/);
      if (bullet || ordered) {
        flushParagraph();
        const tag = bullet ? 'ul' : 'ol';
        if (!list || list.tagName.toLowerCase() !== tag) { flushList(); list = document.createElement(tag); }
        const li = document.createElement('li');
        appendInlineMarkdown(li, (bullet || ordered)[1]);
        list.append(li);
        continue;
      }
      if (!line.trim()) { flushParagraph(); flushList(); continue; }
      flushList();
      paragraph.push(line.trim());
    }
    flushParagraph();
    flushList();
    if (codeLines) flushCode();
  }

  function addAssistantMarkdownMessage(markdown) {
    const row = document.createElement('article');
    row.className = 'buddy-chat-row assistant';
    const avatar = document.createElement('img');
    avatar.className = 'buddy-chat-avatar';
    avatar.src = 'assets/images/buddy-icon-192.png';
    avatar.alt = 'Buddy';
    const bubble = document.createElement('div');
    bubble.className = 'buddy-chat-bubble';
    const heading = document.createElement('strong');
    heading.textContent = 'Buddy';
    const content = document.createElement('div');
    content.className = 'buddy-chat-stream-content';
    renderSafeMarkdown(content, markdown);
    bubble.append(heading, content);
    row.append(avatar, bubble);
    thread.append(row);
    return row;
  }

  function addAssistantNotice(message) {
    const row = document.createElement('article');
    row.className = 'buddy-chat-row assistant';
    const avatar = document.createElement('img');
    avatar.className = 'buddy-chat-avatar';
    avatar.src = 'assets/images/buddy-icon-192.png';
    avatar.alt = 'Buddy';
    const bubble = document.createElement('div');
    bubble.className = 'buddy-chat-bubble';
    const heading = document.createElement('strong');
    heading.textContent = 'Buddy';
    const content = document.createElement('p');
    content.className = 'buddy-chat-runtime-notice';
    content.textContent = message;
    bubble.append(heading, content);
    row.append(avatar, bubble);
    thread.append(row);
    return row;
  }

  function createStreamingAssistantMessage() {
    const row = document.createElement('article');
    row.className = 'buddy-chat-row assistant';
    const avatar = document.createElement('img');
    avatar.className = 'buddy-chat-avatar';
    avatar.src = 'assets/images/buddy-icon-192.png';
    avatar.alt = 'Buddy';
    const bubble = document.createElement('div');
    bubble.className = 'buddy-chat-bubble';
    const heading = document.createElement('strong');
    heading.textContent = 'Buddy';
    const content = document.createElement('div');
    content.className = 'buddy-chat-stream-content';
    content.setAttribute('aria-live', 'polite');
    bubble.append(heading, content);
    row.append(avatar, bubble);
    thread.append(row);
    return {
      append(delta) { content.textContent += delta; },
      getText() { return content.textContent; },
      finish() { renderSafeMarkdown(content, content.textContent); },
      remove() { row.remove(); },
    };
  }

  async function readBuddyApiError(response) {
    const payload = await response.json().catch(() => ({}));
    if (response.status === 401) {
      showBuddyModelAuthNotice();
      return new Error('Sign in to Buddy on the authenticated backend before starting a live model conversation. No model was called.');
    }
    return new Error(payload.message || payload.error || ('Buddy chat request failed with HTTP ' + response.status + '.'));
  }

  async function ensureBuddyConversation(title) {
    if (activeConversationId !== null) return activeConversationId;
    const forceNew = params.get('new') === '1';
    if (!forceNew) {
      const listResponse = await fetch('/api/conversations', {
        headers: { Accept: 'application/json' },
        credentials: 'same-origin',
      });
      if (!listResponse.ok) throw await readBuddyApiError(listResponse);
      const conversations = await listResponse.json();
      if (Array.isArray(conversations) && conversations.length) {
        const savedId = (() => { try { return localStorage.getItem(conversationStorageKey); } catch (_) { return null; } })();
        const saved = conversations.find((item) => String(item.id) === String(savedId));
        activeConversationId = (saved || conversations[0]).id;
      }
    }
    if (activeConversationId === null) {
      const createResponse = await fetch('/api/conversations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({ title: title.slice(0, 140) || 'Buddy conversation' }),
      });
      if (!createResponse.ok) throw await readBuddyApiError(createResponse);
      const conversation = await createResponse.json();
      if (!conversation || !Number.isSafeInteger(Number(conversation.id))) {
        throw new Error('Buddy returned an invalid conversation ID. No model was called.');
      }
      activeConversationId = conversation.id;
      if (forceNew) {
        const cleanUrl = new URL(location.href);
        cleanUrl.searchParams.delete('new');
        window.history.replaceState({}, '', cleanUrl.toString());
      }
    }
    try { localStorage.setItem(conversationStorageKey, String(activeConversationId)); } catch (_) {}
    return activeConversationId;
  }

  // A failed send keeps its key, so sending the same request again does not save the message twice.
  let pendingTurn = null;

  async function sendBuddyConversationStream(content, botSlug) {
    const conversationId = await ensureBuddyConversation(content);
    const body = JSON.stringify({
      content,
      botSlug: botSlug || undefined,
      mode: mode === 'Plan' ? 'plan' : mode === 'Create' ? 'teach' : mode === 'Fix' ? 'execute' : 'build',
    });
    const turnScope = String(conversationId) + '|' + body;
    if (!pendingTurn || pendingTurn.scope !== turnScope) pendingTurn = { scope: turnScope, key: crypto.randomUUID() };
    const response = await fetch('/api/conversations/' + encodeURIComponent(String(conversationId)) + '/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream', 'Idempotency-Key': pendingTurn.key },
      credentials: 'same-origin',
      body,
    });
    if (!response.ok) throw await readBuddyApiError(response);
    if (response.status === 202) throw new Error('Buddy is still answering this message. Wait a moment, then send it again to see the answer.');
    if (!response.body) throw new Error('Buddy streaming is unavailable in this browser.');
    const message = createStreamingAssistantMessage();
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let receipt = null;
    let doneEvent = false;
    try {
      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
        const events = buffer.split(/\r?\n\r?\n/);
        buffer = events.pop() || '';
        for (const event of events) {
          const line = event.split(/\r?\n/).find((part) => part.startsWith('data:'));
          if (!line) continue;
          let payload;
          try { payload = JSON.parse(line.slice(5).trim()); } catch (_) { continue; }
          if (payload.type === 'delta' && typeof payload.content === 'string') message.append(payload.content);
          if (payload.type === 'done') {
            doneEvent = true;
            receipt = payload.modelReceipt || null;
          }
          if (payload.type === 'error') {
            if (!message.getText()) message.remove();
            throw new Error(payload.error || payload.code || 'Buddy model stream failed.');
          }
        }
        if (done) break;
      }
    } catch (error) {
      if (!message.getText()) message.remove();
      throw error;
    }
    if (!doneEvent || !message.getText().trim()) {
      message.remove();
      throw new Error('Buddy stream ended without a completed assistant message.');
    }
    pendingTurn = null;
    message.finish();
    return receipt;
  }

  async function restoreBuddyConversation() {
    if (location.hostname.endsWith('.github.io') || location.hostname.endsWith('.vercel.app') || location.port === '8765') return;
    if (params.get('new') === '1') {
      try { localStorage.removeItem(conversationStorageKey); } catch (_) {}
      return;
    }
    try {
      const response = await fetch('/api/conversations', { headers: { Accept: 'application/json' }, credentials: 'same-origin' });
      if (response.status === 401) { showBuddyModelAuthNotice(); return; }
      if (!response.ok) return;
      const conversations = await response.json();
      if (!Array.isArray(conversations) || !conversations.length) return;
      const savedId = (() => { try { return localStorage.getItem(conversationStorageKey); } catch (_) { return null; } })();
      const selected = conversations.find((item) => String(item.id) === String(savedId)) || conversations[0];
      if (!Number.isSafeInteger(Number(selected.id))) return;
      activeConversationId = selected.id;
      try { localStorage.setItem(conversationStorageKey, String(activeConversationId)); } catch (_) {}
      const detail = await fetch('/api/conversations/' + encodeURIComponent(String(activeConversationId)), {
        headers: { Accept: 'application/json' }, credentials: 'same-origin',
      });
      if (!detail.ok) return;
      const payload = await detail.json();
      if (!Array.isArray(payload.messages) || !payload.messages.length) return;
      welcome.hidden = true;
      payload.messages.forEach((item) => {
        if (item.role === 'user') addUserMessage(item.content);
        else if (item.role === 'assistant') addAssistantMarkdownMessage(item.content);
      });
      routeStatus.textContent = 'Conversation restored from your authenticated Buddy account.';
    } catch (_) {
      // Conversation restoration is best-effort; it must not block a new chat.
    }
  }

  // Buddy's own studio, game maker, 4D simulation and reverse engineering run in the browser: no model, sign-in or cost.
  async function answerWithBuilder(objective) {
    if (/^(?:(?:open|show|start|run|play)\b.*)?\b4d\b.*\bsimulat(?:ion|or)\W*$/i.test(objective)) {
      return { text: 'The 4D simulation is ready. You can move through time, or turn shapes through a real fourth direction.', page: 'simulation-4d.html', label: 'Open the 4D simulation' };
    }
    const study = /^(?:(?:hey |hi )?buddy[ ,]+|please |(?:can|could|will) you |help me )*(?:reverse[ -]?engineer|take apart)\b\s*(.*)$/i.exec(objective);
    if (study) {
      return {
        text: 'Let\'s study how it works and build your own version. First tell me why you may study it. Then open its file, or write down what you see.',
        page: 'reverse-engineer.html#study=' + encodeURIComponent(study[1].replace(/^(?:my|this|the|an?)\s+/i, '').replace(/[.?!]+$/, '').slice(0, 80)),
        label: 'Start the study',
      };
    }
    const studio = objective.match(/^(?:(?:hey |hi )?buddy[ ,]+|please |(?:can|could|will) you |i want (?:you to )?)*(?:make|create|build|generate|produce|cook|give|write)\b(?: up| me| us)*(?:\s+[\w&'-]+){0,9}?\s+(beat|instrumental|song|track|music video|movie|short film|cartoon|playlist)s?\b/i);
    if (studio && !/\b(website|app|page|plan|contract|script|lyrics|list of|review|game)\b/i.test(objective)) {
      const kind = studio[1].toLowerCase();
      return {
        text: kind === 'playlist' ? 'I can build that from what you save and what you like. It all stays on your device.'
          : /movie|film|cartoon/.test(kind) ? 'I can make that as a short animated movie with its own music. It is drawn, not filmed.'
          : kind === 'music video' ? 'I can make the beat and an animated video that cuts to it. You can add your own lyrics, pictures and clips.'
          : 'I can make that as an original beat. I can\'t sing, but you can record your own voice on it.',
        page: 'my-studio.html#idea=' + encodeURIComponent(objective), label: 'Open it in My studio',
      };
    }
    if (/\b(?:app|site|website|page|calculator|tracker|list|dashboard|portfolio|quiz)\b/i.test(objective) && !/\bgame\b/i.test(objective)) {
      try {
        await import(new URL('app-builder-core.js', document.baseURI).href);
        if (window.DreamApp.wants(objective)) {
          return {
            text: 'I can build that in the app builder. A coding model writes it, you try it there, and you can keep changing it. The first time, you connect a free model.',
            page: 'app-builder.html#idea=' + encodeURIComponent(objective),
            label: 'Open the app builder',
            status: 'Ready to build. Nothing has been sent to a model yet.',
          };
        }
      } catch (error) {
        console.warn('App builder unavailable; using normal routing.', error);
      }
    }
    const asked = /^\W*(?:(?:hey |hi )?buddy[ ,]+|please |(?:can|could|will) you |i want (?:you )?to |help me )*(?:make|build|create|design|invent|simulate|vibe ?code|start)\b/i;
    if (asked.test(objective) && !/\b(?:plan|report|email|list|post|unity|unreal|godot|roblox)\b/i.test(objective)) {
      try {
        await import(new URL('maker-words.js', document.baseURI).href);
        const kind = /^\W*simulate\b/i.test(objective) ? 'simulation' : window.DreamWords.wants(objective);
        const parts = kind === 'game' && window.DreamWords.wantsGameParts(objective);
        const special = parts || Boolean(window.DreamWords.inspiration(objective) || window.DreamWords.genreMatches(objective).length) || /\b(?:3d|4d|rac(?:e|ing)|shoot\w*|surviv\w*|platform\w*|jump\w*|quiz|times tables|coding|reverse.?engineer\w*)\b/i.test(objective);
        if (['simulation', 'ad', 'invention', 'hustle', 'lesson'].includes(kind) || (kind === 'game' && special)) {
          const about = { simulation: 'I can build that as a simulation you can steer, with time you can move back and forth.', ad: 'I can make that ad from the facts you give me. I won\'t invent prices or reviews.', invention: 'I can draw a first 4D prototype with its parts, tools, steps and costs to check.', hustle: 'I can work out the numbers and a first week with you. It is a plan, not a promise of income.', lesson: 'I can set up that lesson. You can add your own voice, pictures and a game.', game: 'I can build an original local 3D or 4D prototype. A robot player tests it before you get it; the maker explains any unsupported features.' }[kind];
          return { text: parts ? 'I can suggest gameplay mechanics from your inspirations. Confirm the parts you enjoy, rank them, and I will prepare an original game design and a playable local preview where supported.' : about, page: 'dream-maker.html#make=' + kind + '&idea=' + encodeURIComponent(objective) + (parts ? '&parts=1' : ''), label: parts ? 'Choose your favorite game parts' : 'Open it in the maker' };
        }
      } catch (error) {
        console.warn('The maker is unavailable; using normal routing.', error);
      }
    }
    if (!/\bgame\b/i.test(objective)) return null;
    try {
      await import(new URL('game-rules.js', document.baseURI).href);
      await import(new URL('vibe-maker.js', document.baseURI).href);
      if (!window.DreamVibe.wants(objective)) return null;
      const made = window.DreamVibe.make(objective);
      const built = made.did.concat(made.note || []).map((item) => '- ' + item).join('\n');
      return {
        text: 'Your game is ready to play. You collect everything, dodge enemies and reach the exit.\n\n' + built,
        page: 'vibe-game-builder.html#idea=' + encodeURIComponent(objective),
        label: 'Play and change it',
      };
    } catch (error) {
      console.warn('Game maker unavailable; using normal routing.', error);
      return null;
    }
  }

  async function send(options = {}) {
    const objective = input.value.trim();
    if (!objective) return;

    const built = await answerWithBuilder(objective);
    if (input.value.trim() !== objective) return;
    if (built) {
      welcome.hidden = true;
      addUserMessage(objective);
      input.value = '';
      const row = addAssistantMarkdownMessage(built.text);
      const link = document.createElement('a');
      link.className = 'buddy-built-link';
      link.href = built.page;
      link.textContent = built.label;
      row.querySelector('.buddy-chat-bubble').append(link);
      routeStatus.textContent = built.status || 'Made in your browser · no model call · no cost.';
      input.focus();
      row.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      return;
    }

    if (modelMode === 'premium') {
      welcome.hidden = true;
      addUserMessage(objective);
      input.value = '';
      addAssistantNotice('Frontier provider chat dispatch is not enabled yet. No paid provider was called. Configure and verify a provider adapter, exact model ID, price evidence, and per-request budget before using a paid route.');
      routeStatus.textContent = 'Frontier chat unavailable · no paid provider call.';
      return;
    }

    const inferredMode = manualModeForNextMessage ? mode : inferIntent(objective);
    setBuddyMode(inferredMode);
    manualModeForNextMessage = false;
    const profileContext = successProfileContext();
    const currentTask = typeof options.taskId === 'string'
      ? loadCurrentTasks().find((task) => task.id === options.taskId)
      : createCurrentTask(objective, mode, 'chat', { intentSource: 'prompt_inference', successProfileAttached: Boolean(profileContext) });
    const currentTaskId = currentTask?.id;
    if (currentTaskId) updateCurrentTask(currentTaskId, { status: 'planned', mode, objective });
    welcome.hidden = true;
    addUserMessage(objective);
    input.value = '';
    sendButton.disabled = true;
    sendButton.textContent = 'Working...';
    routeStatus.textContent = 'Matching a specialist and checking the configured local chat runtime...';

    try {
      const route = await routePrompt(objective);
      if (route.previewOnly) {
        addBuddyMessage(route);
        if (currentTaskId) updateCurrentTask(currentTaskId, { status: 'preview_only', specialist: route.selected?.name || 'Local preview' });
        routeStatus.textContent = 'Pages preview only · no model/provider call · no backend execution.';
        return;
      }

      const selectedName = route.selected?.name || route.selected?.display_name || 'Buddy';
      activeSlug = route.selected?.slug || activeSlug;
      const receipt = await sendBuddyConversationStream(objective, activeSlug);
      if (currentTaskId) updateCurrentTask(currentTaskId, { status: 'planned', specialist: selectedName });
      routeStatus.textContent = receipt
        ? `Answered by local model ${receipt.modelId || ''} · ~${receipt.estimatedInputTokens ?? 'unknown'} estimated input tokens / ${receipt.maxInputTokens ?? 'unknown'} budget · provider API billing not incurred · local compute cost not measured.`
        : 'Buddy completed the conversation response.';
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Buddy chat could not complete this request.';
      addAssistantNotice(message);
      if (currentTaskId) updateCurrentTask(currentTaskId, { status: 'blocked', blocker: message });
      routeStatus.textContent = 'Chat blocked safely · no unapproved provider fallback.';
    } finally {
      sendButton.disabled = false;
      sendButton.textContent = 'Send';
      premiumApproval.checked = false;
      input.focus();
      thread.lastElementChild?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  function setModelMode(nextMode) {
    modelMode = nextMode;
    const free = nextMode === 'free';
    freeButton.classList.toggle('active', free);
    premiumButton.classList.toggle('active', !free);
    freeButton.setAttribute('aria-pressed', String(free));
    premiumButton.setAttribute('aria-pressed', String(!free));
    premiumPanel.hidden = free;
    if (free) premiumApproval.checked = false;
    routeStatus.textContent = free
      ? 'Local-only route. A configured loopback model is required; no paid fallback is available.'
      : 'Frontier chat is not connected. No paid provider will be called from this chat.';
    input.focus();
  }

  function specialistSearchScore(bot, query) {
    if (!query) return 1;
    const normalized = normalize(query);
    const haystack = normalize(`${bot.name} ${bot.slug} ${bot.division} ${bot.category} ${bot.mission} ${bot.capabilities.join(' ')}`);
    if (haystack.includes(normalized)) return 100;
    return [...tokens(query)].filter((token) => haystack.includes(token)).length * 10;
  }

  function renderSpecialists() {
    const query = specialistSearch.value.trim();
    const matches = bots.map((bot) => ({ bot, score: specialistSearchScore(bot, query) }))
      .filter((item) => item.score > 0)
      .sort((a, b) => b.score - a.score || a.bot.name.localeCompare(b.bot.name))
      .slice(0, 30);
    specialistResults.replaceChildren(...matches.map(({ bot }) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'buddy-specialist-result';
      const name = document.createElement('strong');
      name.textContent = `${bot.emoji} ${bot.name}`;
      const detail = document.createElement('small');
      detail.textContent = `${bot.division} / ${bot.category} / ${bot.capabilities.slice(0, 3).join(' / ')}`;
      const certification = certifications.bots?.[bot.slug];
      const status = document.createElement('span');
      status.textContent = certification?.status === 'sandbox_certified'
        ? `${certification.capabilityTestsPassed}/${certification.declaredCapabilityCount} passed`
        : 'Needs test';
      button.append(name, detail, status);
      button.addEventListener('click', () => {
        activeSlug = bot.slug;
        ownerSelectedSpecialist = true;
        input.value = `Help me use ${bot.name} for `;
        specialistDialog.close();
        routeStatus.textContent = `${bot.name} selected. Finish your request.`;
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
      });
      return button;
    }));
    specialistSummary.textContent = `${matches.length.toLocaleString()} shown from ${bots.length.toLocaleString()} specialists. Select one, then tell Buddy the outcome you want.`;
  }

  function setLocalStatus(label, detail, connected) {
    localStatus.textContent = label;
    localStatusDetail.textContent = detail;
    localStatusDot.classList.toggle('connected', connected);
  }

  function renderLocalAudit(events) {
    localAudit.replaceChildren();
    if (!events?.length) {
      localAudit.textContent = 'No local actions in this session.';
      return;
    }
    events.slice(0, 12).forEach((event) => {
      const row = document.createElement('div');
      const copy = document.createElement('span');
      copy.textContent = `${event.action.replaceAll('_', ' ')} · ${event.target}`;
      const time = document.createElement('time');
      time.dateTime = event.at;
      time.textContent = new Date(event.at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
      row.append(copy, time);
      localAudit.append(row);
    });
  }

  async function localRequest(path, body) {
    if (!localToken) throw new Error('Start the private local bridge from the repository first.');
    const response = await fetch(path, {
      method: body ? 'POST' : 'GET',
      headers: {
        Authorization: `Bearer ${localToken}`,
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
    const result = await response.json().catch(() => ({ error: 'The local bridge returned an unreadable response.' }));
    if (!response.ok) throw new Error(result.error || 'The local bridge rejected the action.');
    return result;
  }

  async function checkLocalBridge() {
    if (!localToken) {
      setLocalStatus('Not connected', 'Run the command below from this repository to start a private session.', false);
      return;
    }
    try {
      const result = await localRequest('/api/local/health');
      localBridgePaused = Boolean(result.paused);
      localPause.textContent = localBridgePaused ? 'Resume' : 'Pause';
      setLocalStatus(localBridgePaused ? 'Connected and paused' : 'Connected to this laptop', 'Loopback only, short-lived token, memory-only action log.', true);
      renderLocalAudit(result.audit);
    } catch (error) {
      setLocalStatus('Local bridge unavailable', error.message, false);
    }
  }

  async function runLocalSearch() {
    const query = document.getElementById('local-query').value.trim();
    const approval = document.getElementById('local-approval');
    if (!query) {
      setLocalStatus('Search needs a question', 'Describe what Buddy should search for.', Boolean(localToken));
      return;
    }
    if (!approval.checked) {
      setLocalStatus('Approval required', 'Approve this one visible browser search.', Boolean(localToken));
      return;
    }
    try {
      const result = await localRequest('/api/local/browser/search', {
        query,
        browser: document.getElementById('local-browser').value,
        engine: document.getElementById('local-engine').value,
        approved: true,
      });
      approval.checked = false;
      setLocalStatus('Search opened', `${result.engine} opened in ${result.browser === 'system' ? 'the system browser' : result.browser}.`, true);
      await checkLocalBridge();
    } catch (error) {
      setLocalStatus('Search was not opened', error.message, false);
    }
  }

  async function openLocalApp() {
    const app = document.getElementById('local-app');
    const label = app.options[app.selectedIndex]?.textContent || 'this app';
    if (!window.confirm(`Open ${label} once? This does not grant Buddy control of the app.`)) return;
    try {
      await localRequest('/api/local/apps/open', { app: app.value, approved: true });
      setLocalStatus(`${label} opened`, 'Buddy did not read, type, click, sign in, or submit anything.', true);
      await checkLocalBridge();
    } catch (error) {
      setLocalStatus(`${label} was not opened`, error.message, false);
    }
  }

  async function openLocalWorkspace() {
    const title = document.getElementById('local-workspace-title').value.trim();
    const apps = Array.from(document.getElementById('local-workspace-apps').selectedOptions).map(option => option.value);
    const urls = document.getElementById('local-workspace-urls').value.split(/\r?\n/).map(value => value.trim()).filter(Boolean);
    const approval = document.getElementById('local-workspace-approval');
    const targetCount = apps.length + urls.length;
    if (!title || !targetCount || targetCount > 6) {
      setLocalStatus('Workspace needs review', 'Name it and choose between one and six apps or pages.', Boolean(localToken));
      return;
    }
    if (!approval.checked || !window.confirm(`Open ${targetCount} visible target${targetCount === 1 ? '' : 's'} for “${title}” once?`)) return;
    try {
      const result = await localRequest('/api/local/workspaces/open', {
        title,
        apps,
        urls,
        browser: document.getElementById('local-browser').value,
        approved: true,
      });
      approval.checked = false;
      setLocalStatus(
        result.status === 'opened' ? 'Workspace opened' : 'Workspace partly opened',
        `${result.opened.length} target${result.opened.length === 1 ? '' : 's'} opened. Buddy received no read, type, click, sign-in, or submit control.`,
        true,
      );
      await checkLocalBridge();
    } catch (error) {
      setLocalStatus('Workspace was not opened', error.message, false);
    }
  }

  async function toggleLocalPause() {
    const nextPaused = !localBridgePaused;
    if (!window.confirm(`${nextPaused ? 'Pause' : 'Resume'} local Buddy actions?`)) return;
    try {
      const result = await localRequest('/api/local/pause', { paused: nextPaused, approved: true });
      localBridgePaused = result.paused;
      await checkLocalBridge();
    } catch (error) {
      setLocalStatus('Pause control failed safely', error.message, false);
    }
  }

  function localDateTimeValue(date) {
    const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
    return local.toISOString().slice(0, 16);
  }

  function loadScheduledTasks() {
    try {
      const rows = JSON.parse(localStorage.getItem(scheduleStorageKey) || '[]');
      return Array.isArray(rows) ? rows.filter((row) => row && typeof row.id === 'string') : [];
    } catch (_error) {
      return [];
    }
  }

  function saveScheduledTasks(tasks) {
    localStorage.setItem(scheduleStorageKey, JSON.stringify(tasks.slice(-100)));
  }

  function selectedOptionLabels() {
    if (!activeLauncher) return [];
    return activeLauncher.options
      .filter((option) => selectedSetupOptions.has(option.id))
      .map((option) => option.label);
  }

  function updateSetupCount() {
    const count = selectedSetupOptions.size;
    setupCount.textContent = `${count} of 30 selected`;
    setupStatus.textContent = count
      ? `${count} setup choice${count === 1 ? '' : 's'} ready. No outside action is approved.`
      : 'Choose one or more setup options.';
  }

  function renderSetupOptions() {
    setupOptions.replaceChildren();
    if (!activeLauncher) return;
    activeLauncher.options.forEach((option) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'buddy-setup-option';
      button.textContent = option.label;
      button.dataset.optionId = option.id;
      button.setAttribute('aria-pressed', String(selectedSetupOptions.has(option.id)));
      button.addEventListener('click', () => {
        if (selectedSetupOptions.has(option.id)) selectedSetupOptions.delete(option.id);
        else selectedSetupOptions.add(option.id);
        button.classList.toggle('selected', selectedSetupOptions.has(option.id));
        button.setAttribute('aria-pressed', String(selectedSetupOptions.has(option.id)));
        updateSetupCount();
      });
      setupOptions.append(button);
    });
    updateSetupCount();
  }

  function setExecutionMode(nextMode) {
    executionMode = nextMode;
    document.querySelectorAll('[data-execution-mode]').forEach((button) => {
      const selected = button.dataset.executionMode === nextMode;
      button.classList.toggle('active', selected);
      button.setAttribute('aria-pressed', String(selected));
    });
    scheduleControls.hidden = nextMode !== 'schedule';
    setupRun.textContent = nextMode === 'schedule' ? 'Save timed task' : 'Call specialist now';
  }

  function updateScheduleFields() {
    const cadence = document.getElementById('schedule-cadence').value;
    const endMode = document.getElementById('schedule-end-mode');
    const once = cadence === 'once';
    const returningFromOneTime = endMode.disabled;
    document.getElementById('schedule-custom-label').hidden = cadence !== 'custom';
    endMode.disabled = once;
    if (once) endMode.value = 'after_runs';
    else if (returningFromOneTime) endMode.value = 'until_stopped';
    document.getElementById('schedule-end-date-label').hidden = once || endMode.value !== 'on_date';
    document.getElementById('schedule-run-count-label').hidden = once || endMode.value !== 'after_runs';
  }

  function openSetup(launcherId) {
    const launcher = launcherById.get(launcherId);
    if (!launcher) {
      routeStatus.textContent = 'That setup catalog entry is unavailable.';
      return;
    }
    activeLauncher = launcher;
    selectedSetupOptions = new Set();
    setupEyebrow.textContent = `${launcher.options.length} guided setup choices`;
    setupTitle.textContent = launcher.label;
    setupWorkspace.href = launcher.workspace;
    setupWorkspace.textContent = 'Open full workspace';
    document.getElementById('schedule-start').value = localDateTimeValue(new Date(Date.now() + 5 * 60_000));
    document.getElementById('schedule-end-date').value = localDateTimeValue(new Date(Date.now() + 30 * 86_400_000)).slice(0, 10);
    document.getElementById('schedule-cadence').value = 'once';
    document.getElementById('schedule-end-mode').value = 'after_runs';
    document.getElementById('schedule-run-count').value = '10';
    document.getElementById('schedule-interval').value = '60';
    document.getElementById('schedule-unit').value = 'minutes';
    document.getElementById('schedule-run-limit').value = '3600';
    setExecutionMode('now');
    updateScheduleFields();
    renderSetupOptions();
    setupDialog.showModal();
    setupOptions.querySelector('button')?.focus();
  }

  function customIntervalSeconds() {
    const amount = Number(document.getElementById('schedule-interval').value);
    const unit = document.getElementById('schedule-unit').value;
    const multiplier = unit === 'days' ? 86_400 : unit === 'hours' ? 3_600 : 60;
    return Math.round(amount * multiplier);
  }

  function cadenceLabel(schedule) {
    const labels = {
      once: 'one time', hourly: 'every hour', daily: 'every day', weekdays: 'every weekday',
      weekly: 'every week', monthly: 'every month', custom: `every ${schedule.intervalSeconds / 60} minutes`,
    };
    return labels[schedule.cadence] || schedule.cadence;
  }

  function readScheduleDefinition() {
    const start = new Date(document.getElementById('schedule-start').value);
    if (Number.isNaN(start.getTime()) || start.getTime() < Date.now() - 60_000) {
      throw new Error('Choose a valid first run time that is not in the past.');
    }
    const cadence = document.getElementById('schedule-cadence').value;
    const intervalSeconds = cadence === 'custom' ? customIntervalSeconds() : null;
    if (cadence === 'custom' && (!Number.isFinite(intervalSeconds) || intervalSeconds < 900)) {
      throw new Error('Custom recurring tasks must wait at least 15 minutes between runs.');
    }
    const requestedEndMode = document.getElementById('schedule-end-mode').value;
    const endMode = cadence === 'once' ? 'after_runs' : requestedEndMode;
    const endDateValue = document.getElementById('schedule-end-date').value;
    const endAt = endMode === 'on_date' && endDateValue ? new Date(`${endDateValue}T23:59:59`).toISOString() : null;
    const maxRuns = cadence === 'once' ? 1 : endMode === 'after_runs' ? Number(document.getElementById('schedule-run-count').value) : null;
    if (endMode === 'after_runs' && (!Number.isInteger(maxRuns) || maxRuns < 1 || maxRuns > 10_000)) {
      throw new Error('Maximum runs must be between 1 and 10,000.');
    }
    if (endMode === 'on_date' && (!endAt || new Date(endAt).getTime() <= start.getTime())) {
      throw new Error('The end date must be after the first run.');
    }
    return {
      cadence,
      intervalSeconds,
      endMode,
      endAt,
      maxRuns,
      maxRuntimeSeconds: Number(document.getElementById('schedule-run-limit').value),
    };
  }

  function nextRunAt(task, from = new Date()) {
    const next = new Date(from);
    if (task.schedule.cadence === 'once') return null;
    if (task.schedule.cadence === 'hourly') next.setHours(next.getHours() + 1);
    if (task.schedule.cadence === 'daily') next.setDate(next.getDate() + 1);
    if (task.schedule.cadence === 'weekly') next.setDate(next.getDate() + 7);
    if (task.schedule.cadence === 'monthly') next.setMonth(next.getMonth() + 1);
    if (task.schedule.cadence === 'custom') next.setSeconds(next.getSeconds() + task.schedule.intervalSeconds);
    if (task.schedule.cadence === 'weekdays') {
      next.setDate(next.getDate() + 1);
      while (next.getDay() === 0 || next.getDay() === 6) next.setDate(next.getDate() + 1);
    }
    return next.toISOString();
  }

  function taskPrompt(launcher, options, schedule = null) {
    const choices = options.length ? options.map((option) => `- ${option}`).join('\n') : '- Start with Buddy\'s recommended setup.';
    const timing = schedule
      ? `\nTiming: ${cadenceLabel(schedule)} beginning ${new Date(document.getElementById('schedule-start').value).toLocaleString()}. ${schedule.endMode === 'until_stopped' ? 'Continue until I pause or cancel it.' : schedule.endMode === 'after_runs' ? `Stop after ${schedule.maxRuns} runs.` : `Stop after ${new Date(schedule.endAt).toLocaleDateString()}.`} Each run may use at most ${schedule.maxRuntimeSeconds / 3600} hour(s).`
      : '';
    return `${launcher.prompt}\n\nRequested setup:\n${choices}${timing}\n\nUse repository DreamCo-Technologies/Dreamcobots as the code source. Work in a sandbox first. Do not spend money, contact anyone, publish, sign, submit, change an account, or perform another external write without exact approval for that one action.`;
  }

  function newTaskId() {
    return globalThis.crypto?.randomUUID ? `buddy-task-${globalThis.crypto.randomUUID()}` : `buddy-task-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }

  function formatTaskTime(value) {
    if (!value) return 'No next run';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? 'Invalid time' : date.toLocaleString();
  }

  function renderSchedules() {
    const tasks = loadScheduledTasks().sort((a, b) => String(a.nextRunAt || '').localeCompare(String(b.nextRunAt || '')));
    const active = tasks.filter((task) => task.status === 'active').length;
    scheduleSummary.textContent = tasks.length
      ? `${active} active and ${tasks.length - active} paused or completed on this device`
      : 'No schedules on this device';
    scheduleList.replaceChildren();
    if (!tasks.length) {
      const empty = document.createElement('p');
      empty.className = 'buddy-schedule-empty';
      empty.textContent = 'Use any Buddy starter and choose Schedule to create a timed task.';
      scheduleList.append(empty);
      return;
    }
    tasks.forEach((task) => {
      const row = document.createElement('article');
      row.className = 'buddy-schedule-item';
      const title = document.createElement('strong');
      title.textContent = task.label;
      const detail = document.createElement('p');
      detail.textContent = `${cadenceLabel(task.schedule)} · ${task.status} · ${task.runCount} run${task.runCount === 1 ? '' : 's'}`;
      const next = document.createElement('small');
      next.textContent = task.status === 'active' ? `Next: ${formatTaskTime(task.nextRunAt)}` : task.status === 'completed' ? 'Schedule completed' : 'Paused by owner';
      detail.append(next);
      const actions = document.createElement('div');
      actions.className = 'buddy-schedule-actions';
      const run = document.createElement('button');
      run.type = 'button';
      run.textContent = 'Run now';
      run.disabled = task.status === 'completed';
      run.addEventListener('click', () => executeScheduledTask(task.id, true));
      const pause = document.createElement('button');
      pause.type = 'button';
      pause.textContent = task.status === 'paused' ? 'Resume' : 'Pause';
      pause.disabled = task.status === 'completed';
      pause.addEventListener('click', () => {
        const current = loadScheduledTasks();
        const selected = current.find((item) => item.id === task.id);
        if (!selected) return;
        selected.status = selected.status === 'paused' ? 'active' : 'paused';
        if (selected.status === 'active' && new Date(selected.nextRunAt).getTime() < Date.now()) {
          selected.nextRunAt = new Date(Date.now() + 60_000).toISOString();
        }
        saveScheduledTasks(current);
        renderSchedules();
      });
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.textContent = 'Delete';
      remove.addEventListener('click', () => {
        if (!window.confirm(`Delete the ${task.label} schedule from this device?`)) return;
        saveScheduledTasks(loadScheduledTasks().filter((item) => item.id !== task.id));
        renderSchedules();
      });
      actions.append(run, pause, remove);
      row.append(title, detail, actions);
      scheduleList.append(row);
    });
  }

  async function executeScheduledTask(taskId, manual = false) {
    if (scheduledTaskRunning) return;
    const tasks = loadScheduledTasks();
    const task = tasks.find((item) => item.id === taskId);
    if (!task || (!manual && task.status !== 'active') || task.status === 'completed') return;
    scheduledTaskRunning = true;
    try {
      if (task.currentTaskId) updateCurrentTask(task.currentTaskId, { status: 'working' });
      if (scheduleDialog.open) scheduleDialog.close();
      welcome.hidden = true;
      addUserMessage(`[Timed task: ${task.label}]\n${task.prompt}`);
      routeStatus.textContent = `Calling the scheduled ${task.label} specialist in the local sandbox...`;
      const result = await routePrompt(task.prompt);
      addBuddyMessage(result);
      activeSlug = result.selected?.slug || activeSlug;
      task.runCount += 1;
      task.lastRunAt = new Date().toISOString();
      const proposedNext = nextRunAt(task, new Date());
      const reachedRuns = task.schedule.endMode === 'after_runs' && task.runCount >= task.schedule.maxRuns;
      const reachedDate = task.schedule.endMode === 'on_date' && proposedNext && new Date(proposedNext).getTime() > new Date(task.schedule.endAt).getTime();
      if (!proposedNext || reachedRuns || reachedDate) {
        task.status = 'completed';
        task.nextRunAt = null;
      } else {
        task.status = 'active';
        task.nextRunAt = proposedNext;
      }
      saveScheduledTasks(tasks);
      if (task.currentTaskId) {
        updateCurrentTask(task.currentTaskId, {
          status: task.status === 'completed' ? 'completed' : 'ready_for_review',
          specialist: result.selected?.name || result.selected?.display_name || null,
        });
      }
      routeStatus.textContent = task.status === 'completed'
        ? `${task.label} completed its schedule.`
        : `${task.label} ran safely. Next run: ${formatTaskTime(task.nextRunAt)}.`;
      renderSchedules();
      thread.lastElementChild?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } finally {
      scheduledTaskRunning = false;
    }
  }

  async function checkDueSchedules() {
    if (scheduledTaskRunning || document.hidden) return;
    const due = loadScheduledTasks().find((task) => task.status === 'active' && task.nextRunAt && new Date(task.nextRunAt).getTime() <= Date.now());
    if (due) await executeScheduledTask(due.id);
  }

  async function runSetup() {
    if (!activeLauncher) return;
    const choices = selectedOptionLabels();
    if (!choices.length) {
      setupStatus.textContent = 'Choose at least one of the 30 setup options.';
      setupOptions.querySelector('button')?.focus();
      return;
    }
    if (executionMode === 'now') {
      input.value = taskPrompt(activeLauncher, choices);
      setupDialog.close();
      await send();
      return;
    }
    try {
      const schedule = readScheduleDefinition();
      const tasks = loadScheduledTasks();
      if (tasks.length >= 100) throw new Error('This device already has 100 task plans. Delete an old plan before adding another.');
      const task = {
        schema: 'dreamco.buddy_local_schedule.v2',
        id: newTaskId(),
        launcherId: activeLauncher.id,
        label: activeLauncher.label,
        prompt: taskPrompt(activeLauncher, choices, schedule),
        selectedOptions: choices,
        schedule,
        status: 'active',
        runCount: 0,
        nextRunAt: new Date(document.getElementById('schedule-start').value).toISOString(),
        lastRunAt: null,
        createdAt: new Date().toISOString(),
        executionBoundary: 'local_sandbox_routing_only_external_actions_require_fresh_approval',
      };
      const currentTask = createCurrentTask(task.prompt, 'Plan', 'schedule', { linkedScheduleId: task.id });
      task.currentTaskId = currentTask.id;
      tasks.push(task);
      saveScheduledTasks(tasks);
      setupDialog.close();
      renderSchedules();
      scheduleDialog.showModal();
      routeStatus.textContent = schedule.endMode === 'until_stopped'
        ? `${activeLauncher.label} will recur until you pause or cancel it while an approved runner is available.`
        : `${activeLauncher.label} schedule saved on this device.`;
    } catch (error) {
      setupStatus.textContent = error.message;
    }
  }

  function setBuddyMode(nextMode) {
    mode = ['Build', 'Fix', 'Create', 'Plan', 'Discover'].includes(nextMode) ? nextMode : 'Build';
    document.querySelectorAll('[data-buddy-mode]').forEach((item) => {
      const selected = item.dataset.buddyMode === mode;
      item.classList.toggle('active', selected);
      item.setAttribute('aria-selected', String(selected));
    });
    updatePlanSetupVisibility();
    input.focus();
  }

  document.querySelectorAll('[data-buddy-mode]').forEach((button) => {
    button.addEventListener('click', () => {
      manualModeForNextMessage = true;
      setBuddyMode(button.dataset.buddyMode);
    });
  });

  document.querySelectorAll('[data-buddy-prompt]').forEach((button) => {
    button.addEventListener('click', () => {
      input.value = button.dataset.buddyPrompt || '';
      input.focus();
    });
  });

  document.querySelectorAll('[data-buddy-launcher]').forEach((button) => {
    button.addEventListener('click', () => openSetup(button.dataset.buddyLauncher));
  });
  updatePlanSetupVisibility();
  document.querySelectorAll('[data-execution-mode]').forEach((button) => {
    button.addEventListener('click', () => setExecutionMode(button.dataset.executionMode));
  });
  document.getElementById('schedule-cadence').addEventListener('change', updateScheduleFields);
  document.getElementById('schedule-end-mode').addEventListener('change', updateScheduleFields);
  setupRun.addEventListener('click', runSetup);
  setupClose.addEventListener('click', () => setupDialog.close());
  setupDialog.addEventListener('click', (event) => {
    if (event.target === setupDialog) setupDialog.close();
  });
  scheduleOpen.addEventListener('click', () => {
    renderSchedules();
    scheduleDialog.showModal();
  });
  scheduleClose.addEventListener('click', () => scheduleDialog.close());
  scheduleDialog.addEventListener('click', (event) => {
    if (event.target === scheduleDialog) scheduleDialog.close();
  });

  function renderBehaviorControls(traits = boundaryPreferences.behaviorTraits, selfReport = boundaryPreferences.selfReportDimensions) {
    const groups = document.getElementById('behavior-trait-groups');
    const selfReportContainer = document.getElementById('behavior-self-report');
    groups.replaceChildren();
    behaviorCatalog.trait_groups.forEach((group, groupIndex) => {
      const section = document.createElement('details');
      section.className = 'buddy-behavior-group';
      section.open = groupIndex === 0;
      const summary = document.createElement('summary');
      summary.textContent = group.label;
      const rows = document.createElement('div');
      rows.className = 'buddy-behavior-rows';
      group.traits.forEach((trait) => {
        const label = document.createElement('label');
        label.className = 'buddy-behavior-row';
        const name = document.createElement('span');
        name.textContent = trait.label;
        const output = document.createElement('output');
        const inputControl = document.createElement('input');
        inputControl.type = 'range';
        inputControl.min = '0';
        inputControl.max = '1';
        inputControl.step = '0.05';
        inputControl.value = String(traits?.[trait.id] ?? trait.default);
        inputControl.dataset.behaviorTrait = trait.id;
        output.textContent = `${Math.round(Number(inputControl.value) * 100)}%`;
        inputControl.addEventListener('input', () => { output.textContent = `${Math.round(Number(inputControl.value) * 100)}%`; });
        label.append(name, output, inputControl);
        rows.append(label);
      });
      section.append(summary, rows);
      groups.append(section);
    });
    selfReportContainer.replaceChildren();
    behaviorCatalog.self_report_dimensions.forEach((dimension) => {
      const label = document.createElement('label');
      label.textContent = dimension.label;
      const select = document.createElement('select');
      select.dataset.selfReportDimension = dimension.id;
      [
        ['', 'Prefer not to set'],
        ['0.25', 'Lower'],
        ['0.5', 'Balanced'],
        ['0.75', 'Higher'],
      ].forEach(([value, text]) => {
        const option = document.createElement('option');
        option.value = value;
        option.textContent = text;
        select.append(option);
      });
      const saved = selfReport?.[dimension.id];
      select.value = Number.isFinite(Number(saved)) && saved !== null && saved !== '' ? String(saved) : '';
      label.append(select);
      selfReportContainer.append(label);
    });
  }

  function readBehaviorControls() {
    const traits = Object.fromEntries([...document.querySelectorAll('[data-behavior-trait]')].map((control) => [control.dataset.behaviorTrait, Number(control.value)]));
    const selfReportDimensions = Object.fromEntries(
      [...document.querySelectorAll('[data-self-report-dimension]')]
        .filter((control) => control.value !== '')
        .map((control) => [control.dataset.selfReportDimension, Number(control.value)]),
    );
    return { traits, selfReportDimensions };
  }

  document.getElementById('behavior-reset').addEventListener('click', () => {
    renderBehaviorControls(defaultBehaviorTraits(), {});
    document.getElementById('boundary-status').textContent = 'Defaults restored in this form. Save to keep them.';
  });

  taskOpen.addEventListener('click', () => {
    renderCurrentTasks();
    taskDialog.showModal();
    taskObjective.focus();
  });
  taskClose.addEventListener('click', () => taskDialog.close());
  taskDialog.addEventListener('click', (event) => {
    if (event.target === taskDialog) taskDialog.close();
  });
  taskFilter.addEventListener('change', renderCurrentTasks);
  taskCreateForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const objective = taskObjective.value.trim();
    if (!objective) return;
    createCurrentTask(objective, taskMode.value, 'task_window');
    taskObjective.value = '';
    taskObjective.focus();
  });

  modelPolicy.connectors.filter((connector) => connector.mode === 'premium').forEach((connector) => {
    const option = document.createElement('option');
    option.value = connector.id;
    option.textContent = connector.label;
    premiumProvider.append(option);
  });

  freeButton.addEventListener('click', () => setModelMode('free'));
  premiumButton.addEventListener('click', () => setModelMode('premium'));
  premiumBack.addEventListener('click', () => setModelMode('free'));
  specialistOpen.addEventListener('click', () => {
    renderSpecialists();
    specialistDialog.showModal();
    specialistSearch.focus();
  });
  specialistClose.addEventListener('click', () => specialistDialog.close());
  specialistSearch.addEventListener('input', renderSpecialists);
  specialistDialog.addEventListener('click', (event) => {
    if (event.target === specialistDialog) specialistDialog.close();
  });
  localOpen.addEventListener('click', () => {
    localDialog.showModal();
    checkLocalBridge();
  });
  document.querySelectorAll('[data-local-search-open]').forEach((button) => button.addEventListener('click', () => {
    localDialog.showModal();
    checkLocalBridge();
    document.getElementById('local-query').focus();
  }));
  localClose.addEventListener('click', () => localDialog.close());
  localDialog.addEventListener('click', (event) => {
    if (event.target === localDialog) localDialog.close();
  });
  document.getElementById('local-search').addEventListener('click', runLocalSearch);
  document.getElementById('local-app-open').addEventListener('click', openLocalApp);
  document.getElementById('local-workspace-open').addEventListener('click', openLocalWorkspace);
  localPause.addEventListener('click', toggleLocalPause);
  boundaryOpen.addEventListener('click', () => {
    document.getElementById('boundary-support').value = boundaryPreferences.professionalSupport;
    document.getElementById('boundary-risk').value = boundaryPreferences.riskDisclosure;
    document.getElementById('boundary-approval').value = boundaryPreferences.approvalMode;
    document.getElementById('boundary-money').value = boundaryPreferences.moneyActionMode;
    document.getElementById('boundary-communication').value = boundaryPreferences.communicationStyle;
    document.getElementById('boundary-relationship').value = boundaryPreferences.relationshipStyle;
    document.getElementById('boundary-depth').value = boundaryPreferences.guidanceDepth;
    document.getElementById('boundary-tone').checked = boundaryPreferences.voiceToneAdaptation;
    renderBehaviorControls();
    boundaryDialog.showModal();
  });
  boundaryClose.addEventListener('click', () => boundaryDialog.close());
  boundaryDialog.addEventListener('click', (event) => {
    if (event.target === boundaryDialog) boundaryDialog.close();
  });
  boundaryForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const behavior = readBehaviorControls();
    boundaryPreferences = {
      professionalSupport: document.getElementById('boundary-support').value,
      riskDisclosure: document.getElementById('boundary-risk').value,
      approvalMode: document.getElementById('boundary-approval').value,
      moneyActionMode: document.getElementById('boundary-money').value,
      communicationStyle: document.getElementById('boundary-communication').value,
      relationshipStyle: document.getElementById('boundary-relationship').value,
      guidanceDepth: document.getElementById('boundary-depth').value,
      voiceToneAdaptation: document.getElementById('boundary-tone').checked,
      behaviorTraits: behavior.traits,
      selfReportDimensions: behavior.selfReportDimensions,
    };
    localStorage.setItem('buddy-boundary-preferences-v1', JSON.stringify(boundaryPreferences));
    document.getElementById('boundary-status').textContent = 'Saved. Hard professional and transaction boundaries remain on.';
  });
  sendButton.addEventListener('click', send);
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      send();
    }
  });

  const prompt = params.get('prompt');
  if (prompt) input.value = prompt;
  if (params.get('preferences') === '1') boundaryOpen.click();
  if (index.summary.profiles) {
    routeStatus.textContent = `Ready to route across ${Number(index.summary.profiles).toLocaleString()} verified specialists in local-only mode.`;
  }
  const pagesPreviewNotice = document.getElementById('buddy-pages-preview-notice');
  if (pagesPreviewNotice && location.hostname.endsWith('.github.io')) pagesPreviewNotice.hidden = false;
  renderBehaviorControls();
  renderCurrentTasks();
  renderSchedules();
  restoreBuddyConversation();
  window.setInterval(checkDueSchedules, 30_000);
  window.setTimeout(checkDueSchedules, 1_500);
  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    window.addEventListener('load', () => navigator.serviceWorker.register('service-worker.js', { scope: './' }).catch(() => {}));
  }
})();

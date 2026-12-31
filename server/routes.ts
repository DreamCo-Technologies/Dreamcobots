import express, { type Express, type NextFunction, type Request, type Response } from "express";
import type { Server } from "http";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { createOpenAIProviderClient } from "./openaiConfig";
import { z } from "zod";
import { sql } from "drizzle-orm";
import multer from "multer";
import { rateLimit } from "express-rate-limit";
import { storage, withBuddyConversationOwner } from "./storage";
import { buddyComplaintSubmissionSchema, buildBuddyComplaintRecord } from "./buddy-complaints";
import { upsertBuddyBot } from "./buddy-bot-seeding";
import { api } from "@shared/routes";
import { ALL_BOTS } from "./bot-seed-registry";
import { BUDDY_BOT } from "./seed-buddy-bot";
import { DIVISIONS, insertBotMetricSchema, insertBotErrorSchema, insertBotFinancialSchema, insertAlertRuleSchema, insertDealSchema, insertDebugEventSchema, insertAutoFixSchema, insertRevenueLeakSchema, insertSecurityScanSchema, insertFormulaSchema, insertPluginSchema, insertBotMemorySchema, insertSystemSnapshotSchema, insertCostEventSchema, commandCenterRecords } from "@shared/schema";
import type { BotActivityResponse } from "@shared/schema";
import { calculateRealEstate, calculateCarFlip, type RealEstateInputs, type CarFlipInputs } from "@shared/deal-calculations";
import { FORMULA_LIBRARY } from "@shared/formula-library";
import { buildEnhancedSystemPrompt } from "@shared/tool-belt";
import { getUncachableStripeClient, getStripePublishableKey } from "./stripeClient";
import { apiRequestAuthenticated, isLocalTestRequest } from "./api-auth";
import { billingOwnerAuthorized } from "./billing-auth";
import { createBuddyExecutionGuard } from "./buddy-kill-switch-policy";
import { isOwnerEmail, ownerActionAuthorized } from "./owner-action-auth";
import {
  createSalesActionPacket,
  assertSalesPacketApproval,
  type SalesActionPacket,
} from "./sales-processing-policy";
import { getLocalTestEntitlement } from "./local-test-entitlement";
import { db } from "./db";
import { batchProcessWithSSE } from "./provider_integrations/batch";
import { registerAudioRoutes } from "./provider_integrations/audio";
import { registerImageRoutes } from "./provider_integrations/image";
import { getAuthenticatedOAuthIdentity, isSameOriginRequest, registerOAuthLoginRoutes } from "./oauth-login";
import { registerGmailOAuthRoutes } from "./gmail-oauth";
import { validateVisionImageBase64 } from "./vision-image-validation";
import { authorizeCheckoutRequest, createAuthorizedCheckout, resolveCheckoutAvailability } from "./stripe-checkout-policy";
import { registerMoneyOsProxyRoutes } from "./money-os-proxy";
import { getPersonaStudioProfile, getPersonaStudioSystemPrompt, savePersonaStudioProfile } from "./persona-studio";
import {
  connectionPlanRequestSchema,
  connectionStatusUpdateSchema,
  createSignupHandoff,
  signupHandoffRequestSchema,
  toPublicConnection,
  toStoredConnection,
} from "./connection-policy";
import {
  createPrivateTokenTransferPlan,
  tokenTransferPlanRequestSchema,
  toPublicTokenTransferPlan,
} from "./token-transfer";
import {
  approvalNotificationRequestSchema,
  createApprovalNotificationPlan,
  notificationPreferencesSchema,
} from "./approval-notifications";
import {
  buddyCapabilityRouteRequestSchema,
  capabilityTestRequestSchema,
  fleetExecutionRequestSchema,
  getFleetRuntimeRegistry,
} from "./fleet-runtime";
import {
  buddyCodeDispatchRequestSchema,
  buildCodeDispatchPlan,
  readArenaTelemetrySnapshot,
} from "./buddy-arena-gateway";
import { outboundAdapterReadiness, SecureJsonWebhookAdapter } from "./outbound-adapters";
import {
  assessCommunicationAction,
  communicationTwinSettingsSchema,
} from "./communication-twin";
import {
  acceptInboundMobileMessage,
  AndroidCompanionTransport,
  BlueBubblesMacRelayTransport,
  mobileBridgeReadiness,
  mobileChannelSchema,
  sendMobileMessage,
} from "./mobile-messaging-bridge";
import {
  appendCommunicationTwinAudit,
  claimCommunicationTwinDraftForSend,
  completeCommunicationTwinDraftSend,
  createCommunicationTwinDraft,
  deleteCommunicationTwinData,
  exportCommunicationTwinData,
  getCommunicationTwinDraft,
  getCommunicationTwinSettings,
  getMobileBridgeDevice,
  listCommunicationTwinAuditEvents,
  listCommunicationTwinDrafts,
  listMobileBridgeDevices,
  listMobileBridgeRegistrations,
  markCommunicationTwinDraftDeliveryUnknown,
  PostgresMobileReplayClaimStore,
  registerMobileBridgeDevice,
  rejectCommunicationTwinDraft,
  resetCommunicationTwinDraftSendClaim,
  resolveMobileContactId,
  resolveMobileProviderContactId,
  revokeMobileBridgeContactMapping,
  revokeMobileBridgeDevice,
  saveCommunicationTwinSettings,
  saveMobileBridgeContactMapping,
  updateCommunicationTwinDraftBody,
} from "./communication-twin-storage";
import {
  buildGovernedLeadPlan,
  leadCampaignRequestSchema,
} from "./governed-leads";
import { leadEngineReadiness, leadEngineRecordSchema } from "./lead-engine";
import {
  approveLeadConversion,
  appendLeadEngineActivity,
  getLeadEngineRecord,
  listLeadEngineActivities,
  listLeadEngineRecords,
  saveLeadEngineRecord,
} from "./lead-engine-storage";
import {
  listRealEstateBuyerBuyboxes,
  matchRealEstateBuyers,
  realEstateBuyerBuyboxSchema,
  realEstateBuyerMatchRequestSchema,
  saveRealEstateBuyerBuybox,
} from "./real-estate-buyer-storage";
import {
  createDeviceActionPlan,
  deviceActionPlanRequestSchema,
} from "./device-action-policy";
import {
  createModelBenchmarkPlan,
  getModelBenchmarkEncyclopedia,
  modelBenchmarkPlanRequestSchema,
  runModelCatalogAudit,
} from "./model-benchmark-policy";
import {
  BuddyModelAccessError,
  buddyModelSelectionRequestSchema,
  selectBuddyModelsForTask,
} from "./buddy-model-policy";
import { buddyModelAccessFrom, buddyModelRouteGate } from "./buddy-model-route-gate";
import { getBuddyModelPreferences, saveBuddyModelPreferences } from "./buddy-model-preferences";
import { BuddyLocalModelError, completeBuddyLocalChat, resolveBuddyLocalModel, streamBuddyLocalChat, trimBuddyLocalChatHistory } from "./buddy-local-chat-adapter";
import type { BuddyLocalChatMessage } from "./buddy-local-chat-adapter";
import {
  createResourceOnboardingPlan,
  getModelSourceConnectionAudit,
  getResourceOnboardingCatalog,
  resourceOnboardingPlanRequestSchema,
} from "./model-source-connection-policy";
import {
  createModelImprovementPlan,
  getModelProgressCenter,
  modelCouncilRequestSchema,
  modelImprovementPlanRequestSchema,
  selectModelCouncil,
} from "./model-progress-policy";
import {
  demandModelMatchRequestSchema,
  getDemandOntology,
  matchDemandReasonToModels,
} from "./demand-model-policy";
import {
  BUDDY_LEARNING_STRATEGIES,
  buddyLearningEvidenceRequestSchema,
  buddyLearningStudyRequestSchema,
  buddyLearningStudyResultsSchema,
  createBuddyLearningStudy,
  createOpenModelComparisonPlan,
  createBuddyOpenCoreManifest,
  evaluateBuddyLearningEvidence,
  evaluateBuddyLearningStudy,
  createRepositoryTrackingPlan,
  createOpenSourceSandboxPlan,
  OPEN_MODEL_CATALOG,
  openModelComparisonRequestSchema,
  buddyOpenCoreManifestRequestSchema,
  openSourceSandboxPlanRequestSchema,
  repositoryTrackingPlanRequestSchema,
} from "./open-model-lab-policy";
import {
  createDefenseAssessment,
  createDefensiveSecurityReviewPlan,
  createGitHubProfileConnectionPlan,
  createModelDiscoveryPlan,
  createOpenSourceUpgradePlan,
  defenseAssessmentRequestSchema,
  defensiveSecurityReviewRequestSchema,
  githubProfileConnectionPlanRequestSchema,
  modelDiscoveryPlanRequestSchema,
  OPEN_SECURE_AI_DEFENSE_CATALOG,
  openSourceUpgradePlanRequestSchema,
} from "./open-secure-ai-defense";
import {
  createGrowthExperimentPlan,
  createIntentResult,
  createOntologyPlan,
  createSuccessProfilePlan,
  growthExperimentRequestSchema,
  intentRequestSchema,
  ontologyPlanRequestSchema,
  successProfileRequestSchema,
} from "./buddy-success-policy";
import {
  buildDivisionProductionRegistry,
  capabilityGapRequestSchema,
  createCapabilityGapPlan,
  createDailyDivisionBenchmarkPlan,
  dailyDivisionBenchmarkRequestSchema,
} from "./division-production-policy";
import {
  createOrganizationBenchmarkPlan,
  loadOrganizationIntelligenceRegistry,
  organizationBenchmarkPlanRequestSchema,
} from "./organization-intelligence-policy";
import {
  createDataImportPlan,
  createDataPackagePlan,
  createMemoryPreferencePlan,
  createPrivacyRightsPlan,
  dataImportPlanRequestSchema,
  dataPackagePlanRequestSchema,
  memoryPreferencePlanRequestSchema,
  privacyRightsPlanRequestSchema,
} from "./data-rights-policy";
import {
  appConnectionPlanRequestSchema,
  appGroupWorkflowPlanRequestSchema,
  createAppConnectionPlan,
  createAppGroupWorkflowPlan,
  createFinanceWorkspacePlan,
  createSocialWorkspacePlan,
  financeWorkspacePlanRequestSchema,
  socialWorkspacePlanRequestSchema,
} from "./connected-life-policy";
import {
  createPracticeSessionPlan,
  practiceSessionRequestSchema,
} from "./practice-policy";
import {
  createTaskDiscoveryPlan,
  taskDiscoveryRequestSchema,
} from "./task-discovery-policy";
import {
  createCryptoMiningPlan,
  createCryptoWalletPlan,
  createDreamCoinPlan,
  cryptoMiningPlanRequestSchema,
  cryptoWalletPlanRequestSchema,
  dreamCoinPlanRequestSchema,
} from "./crypto-safety-policy";
import {
  createGovernmentResourcePlan,
  GOVERNMENT_RESOURCES,
  governmentResourcePlanRequestSchema,
} from "./government-resource-policy";
import {
  createRepositoryTestPlan,
  repositoryTestPlanRequestSchema,
  type RepositoryTestRegistry,
} from "./repository-test-policy";
import {
  buildMediaBenchmarkPlan,
  buildMediaRenderPlan,
  getLocalMediaCatalog,
  mediaBenchmarkPlanRequestSchema,
  mediaRenderPlanRequestSchema,
} from "./media-engine";
import {
  buildMediaCandidatePlan,
  evaluateMediaCandidates,
  getMediaQualityLabCatalog,
  mediaCandidatePlanRequestSchema,
  mediaQualityEvaluationRequestSchema,
} from "./media-quality-lab";
import {
  buildCommunicationBenchmarkPlan,
  buildCommunicationPlan,
  communicationBenchmarkRequestSchema,
  communicationPlanRequestSchema,
  getCommunicationBehaviorCatalog,
} from "./communication-behavior";
import {
  createGroundingReview,
  createRecursiveImprovementPlan,
  getSelfImprovementCatalog,
  groundingReviewRequestSchema,
  recursiveImprovementRequestSchema,
} from "./buddy-self-improvement-policy";
import {
  analyzeJobOpportunity,
  autonomousSalesPlanRequestSchema,
  buildWorkforceRegistry,
  createAutonomousSalesPlan,
  createPaymentRoutingPlan,
  createProfessionalReviewPacket,
  createSalesAcademyPlan,
  createServiceOpportunity,
  createVoiceSandboxPlan,
  jobOpportunityRequestSchema,
  paymentRoutingRequestSchema,
  professionalReviewRequestSchema,
  salesAcademyRequestSchema,
  voiceSandboxRequestSchema,
} from "./workforce-engine";
import {
  BUDDY_EXPERT_MODE,
  createBuddyExpertSprint,
  createBuddyInventionProject,
  evaluateBuddyExpertSprint,
  expertSprintEvidenceSchema,
  expertSprintRequestSchema,
  inventionProjectRequestSchema,
} from "./expert-mode-policy";

// ALL_BOTS is composed and slug-checked in ./bot-seed-registry (throws on duplicate slugs).

// ─── COST-CONTROL CONSTANTS ──────────────────────────────────────────────────
// Keep bills as close to $0 as possible. Every byte saved is a dollar saved.
const CHEAP_MODEL     = "gpt-4o-mini";   // $0.15/1M in · $0.60/1M out  (default for ALL routes)
const CHAT_MODEL      = "gpt-4.1-mini";  // same price tier, already in use for streaming
const MAX_HISTORY_MSG = 16;              // trim conversation history — prevents unbounded token growth
const MAX_CHAT_TOKENS = 2000;            // 2k is enough for 99% of responses; saves ~50% vs 4k
const CACHE_TTL_MS    = 5 * 60 * 1000;  // 5-minute result cache for expensive routes

// Simple TTL cache (avoids re-hitting API for identical requests)
const _cache = new Map<string, { result: unknown; expiresAt: number }>();
function cacheKey(...parts: unknown[]): string {
  return parts.map(p => (typeof p === "string" ? p : JSON.stringify(p))).join("|").slice(0, 512);
}
function fromCache<T>(key: string): T | null {
  const entry = _cache.get(key);
  if (!entry) return null;
  if (Date.now() > entry.expiresAt) { _cache.delete(key); return null; }
  return entry.result as T;
}
function toCache(key: string, result: unknown): void {
  if (_cache.size > 500) {
    // evict oldest 100 entries to prevent unbounded growth
    const oldest = [..._cache.entries()].sort((a, b) => a[1].expiresAt - b[1].expiresAt).slice(0, 100);
    oldest.forEach(([k]) => _cache.delete(k));
  }
  _cache.set(key, { result, expiresAt: Date.now() + CACHE_TTL_MS });
}

// Trim conversation history to stay within token budget
const openai = createOpenAIProviderClient();

function zodValidationError(err: z.ZodError) {
  return {
    message: err.issues[0]?.message ?? "Invalid request",
    field: err.issues[0]?.path?.join("."),
  };
}

const idempotencyKeySchema = z.string().min(16).max(128).regex(/^[A-Za-z0-9._:-]+$/);

function getIdempotencyKey(req: Request): string | null {
  const parsed = idempotencyKeySchema.safeParse(req.get("Idempotency-Key"));
  return parsed.success ? parsed.data : null;
}

function hashConversationRequest(input: { content: string; botSlug?: string; mode?: string }): string {
  return createHash("sha256").update(JSON.stringify({
    content: input.content,
    botSlug: input.botSlug ?? null,
    mode: input.mode ?? "build",
  })).digest("hex");
}

function publicConversationTurn(turn: {
  id: number;
  conversationId: number;
  status: string;
  attemptCount: number;
  errorCode: string | null;
  leaseExpiresAt: Date | null;
  createdAt: Date;
  updatedAt: Date;
  completedAt: Date | null;
}) {
  return {
    id: turn.id,
    conversationId: turn.conversationId,
    status: turn.status,
    attemptCount: turn.attemptCount,
    errorCode: turn.errorCode,
    leaseExpiresAt: turn.leaseExpiresAt,
    createdAt: turn.createdAt,
    updatedAt: turn.updatedAt,
    completedAt: turn.completedAt,
  };
}

function loadRepositoryTestRegistry(): RepositoryTestRegistry {
  const path = resolve(process.cwd(), "config", "generated", "repository_test_registry.json");
  return JSON.parse(readFileSync(path, "utf8")) as RepositoryTestRegistry;
}

async function ensureSeeded() {
  const bots = await storage.listBotProfiles();
  const existingSlugs = new Set(bots.map(b => b.slug));
  const missingBots = ALL_BOTS.filter(b => b.slug !== BUDDY_BOT.slug && !existingSlugs.has(b.slug));
  if (missingBots.length > 0) {
    for (const botData of missingBots) {
      try {
        await storage.createBotProfile(botData);
      } catch (e: any) {
        if (e?.code === "23505") continue;
        console.error(`Seed bot ${botData.slug} failed:`, e?.message);
      }
    }
    console.log(`Seeded ${missingBots.length} new bots`);
  }

  // Always upsert Buddy Bot from a fresh database read. It is excluded from the generic
  // seed loop above so a stale startup snapshot cannot insert it twice.
  try {
    const buddySeedResult = await upsertBuddyBot(storage, BUDDY_BOT);
    console.log(`Buddy Bot ${buddySeedResult === "created" ? "created" : "updated"} with full library curriculum`);
  } catch (e: any) {
    console.error("Buddy Bot upsert failed:", e?.message);
  }

  // Conversations are created only after a verified user session exists.
  // Do not seed a global welcome transcript shared across accounts.

  const tasks = await storage.listTasks();
  if (tasks.length === 0) {
    await storage.createTask({
      title: "Empire startup diagnostic",
      objective: "Scan all divisions, verify bot readiness, and generate an empire health report with recommended first actions.",
      status: "pending",
      priority: 1,
      autonomyMode: "guided",
      division: "CommandCore",
    });
  }

  const existingFormulas = await storage.listFormulas();
  if (existingFormulas.length === 0) {
    for (const f of FORMULA_LIBRARY) {
      try {
        await storage.createFormula({
          name: f.name,
          category: f.category,
          description: f.description,
          formula: f.formula,
          variables: f.variables,
          target: f.target,
          tags: f.tags,
          isSystem: true,
        });
      } catch (e: any) {
        console.error(`Seed formula ${f.name} failed:`, e?.message);
      }
    }
    console.log(`Seeded ${FORMULA_LIBRARY.length} system formulas`);
  }

  // Seed default plugins
  const existingPlugins = await storage.listPlugins();
  if (existingPlugins.length === 0) {
    const defaultPlugins = [
      { name: "Deal Alert Pro", slug: "deal-alert-pro", description: "Real-time deal alerts via push notifications, email, SMS, and webhooks. Monitors price drops across all major retailers.", category: "alerts", author: "DreamCo", version: "2.1.0", rating: 5, status: "published", capabilities: ["Push notifications", "Email alerts", "SMS alerts", "Webhook integration", "Price monitoring"] },
      { name: "Coupon Stacker", slug: "coupon-stacker", description: "Automatically finds and stacks coupons, cashback offers, and loyalty rewards for maximum savings.", category: "savings", author: "DreamCo", version: "1.8.0", rating: 5, status: "published", capabilities: ["Coupon detection", "Stack optimization", "Cashback tracking", "Loyalty rewards"] },
      { name: "Flip Profit Calculator", slug: "flip-profit-calc", description: "Advanced ROI calculator for resale arbitrage. Accounts for fees, shipping, taxes, and time costs.", category: "finance", author: "DreamCo", version: "1.5.0", rating: 4, status: "published", capabilities: ["ROI calculation", "Fee estimation", "Shipping costs", "Tax tracking"] },
      { name: "Telegram Bot Connector", slug: "telegram-connector", description: "Connect your DreamCo Empire to Telegram for text-based control. Send commands, receive alerts, and manage bots from Telegram.", category: "integration", author: "DreamCo", version: "1.2.0", rating: 4, status: "published", capabilities: ["Telegram webhook", "Command interface", "Alert forwarding", "Bot control"] },
      { name: "Slack Workspace Plugin", slug: "slack-workspace", description: "Full Slack integration for team collaboration. Create channels per division, receive bot alerts, and manage workflows from Slack.", category: "integration", author: "DreamCo", version: "1.3.0", rating: 4, status: "published", capabilities: ["Slack webhooks", "Channel management", "Alert routing", "Workflow triggers"] },
      { name: "Discord Server Bot", slug: "discord-server", description: "Discord bot integration for community management and real-time bot control. Perfect for gaming and social divisions.", category: "integration", author: "DreamCo", version: "1.1.0", rating: 4, status: "published", capabilities: ["Discord webhooks", "Server management", "Real-time alerts", "Community tools"] },
      { name: "Receipt Scanner Pro", slug: "receipt-scanner", description: "OCR-powered receipt scanning for automatic cashback matching, expense tracking, and deal verification.", category: "tools", author: "DreamCo", version: "2.0.0", rating: 5, status: "published", capabilities: ["OCR scanning", "Cashback matching", "Expense categorization", "Deal verification"] },
      { name: "AI Model Router", slug: "ai-model-router", description: "Intelligent routing between 100+ AI models based on task requirements. Minimizes costs while maximizing quality.", category: "ai", author: "DreamCo", version: "1.4.0", rating: 5, status: "published", capabilities: ["Model selection", "Cost optimization", "Quality scoring", "Fallback routing"] },
      { name: "Crypto Price Tracker", slug: "crypto-tracker", description: "Real-time cryptocurrency price monitoring with alert triggers, portfolio tracking, and arbitrage detection.", category: "finance", author: "DreamCo", version: "1.6.0", rating: 4, status: "published", capabilities: ["Price monitoring", "Portfolio tracking", "Arbitrage detection", "Alert triggers"] },
      { name: "SEO Optimizer", slug: "seo-optimizer", description: "AI-powered SEO analysis and optimization for websites. Keyword research, content scoring, and competitor analysis.", category: "marketing", author: "DreamCo", version: "1.2.0", rating: 4, status: "published", capabilities: ["Keyword research", "Content scoring", "Competitor analysis", "Rank tracking"] },
      { name: "Inventory Manager", slug: "inventory-manager", description: "Track inventory across multiple locations and platforms. Sync with eBay, Amazon, and Facebook Marketplace listings.", category: "tools", author: "DreamCo", version: "1.3.0", rating: 4, status: "published", capabilities: ["Multi-platform sync", "Stock tracking", "Low stock alerts", "Listing management"] },
      { name: "Route Optimizer", slug: "route-optimizer", description: "Plan optimal clearance shopping routes. Calculates fuel costs, time estimates, and ROI per stop.", category: "tools", author: "DreamCo", version: "1.1.0", rating: 4, status: "published", capabilities: ["Route planning", "Fuel estimation", "ROI per stop", "Time optimization"] },
    ];
    for (const p of defaultPlugins) {
      try {
        await storage.createPlugin(p as any);
      } catch (e: any) {
        if (e?.code === "23505") continue;
        console.error(`Seed plugin ${p.slug} failed:`, e?.message);
      }
    }
    console.log(`Seeded ${defaultPlugins.length} default plugins`);
  }
}

async function runAutonomousTask(taskId: number, dryRun: boolean) {
  const tasks = await storage.listTasks();
  const task = tasks.find((t) => t.id === taskId);
  if (!task) return undefined;

  const bot = task.assignedBotId
    ? (await storage.listBotProfiles()).find(b => b.id === task.assignedBotId)
    : (await storage.getDefaultBotProfile()) ?? (await storage.getBotProfileBySlug("dreambot"));

  const system = bot?.systemPrompt ?? "You are the central AI brain of DreamCo Empire OS.";

  const modeInstructions = task.autonomyMode === "full-autonomy"
    ? "Execute fully. Report results only."
    : task.autonomyMode === "semi-autonomous"
      ? "Execute low-risk steps automatically. Flag high-risk decisions for approval."
      : "Propose a plan. Wait for user approval before any execution.";

  const prompt = `Division: ${task.division}\nAutonomy Mode: ${task.autonomyMode} - ${modeInstructions}\nTask: ${task.title}\nObjective: ${task.objective}\n\nReturn JSON with keys: steps (array of {title, description, risk: "low"|"medium"|"high"}), risks (array of strings), estimatedRevenue (string), and "messageToUser" string. Be practical and revenue-focused.`;

  const response = await openai.chat.completions.create({
    model: "gpt-4.1-mini",
    messages: [
      { role: "system", content: system },
      { role: "user", content: prompt },
    ],
    response_format: { type: "json_object" },
    max_completion_tokens: 1200,
  });

  const content = response.choices[0]?.message?.content ?? "{}";
  let parsed: any = {};
  try {
    parsed = JSON.parse(content);
  } catch {
    parsed = { raw: content };
  }

  const summary =
    typeof parsed?.messageToUser === "string"
      ? parsed.messageToUser
      : "Generated task run output.";

  if (dryRun) {
    return await storage.createTaskRun(taskId, "dry_run", summary, parsed);
  }

  await storage.updateTask(taskId, { status: "complete" } as any);
  return await storage.createTaskRun(taskId, "complete", summary, parsed);
}

export async function registerRoutes(
  httpServer: Server,
  app: Express,
): Promise<Server> {
  const ownerActionRateLimit = rateLimit({
    windowMs: 15 * 60 * 1000,
    limit: 10,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const ownerReadRateLimit = rateLimit({
    windowMs: 60 * 1000,
    limit: 120,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const ownerMutationRateLimit = rateLimit({
    windowMs: 60 * 1000,
    limit: 30,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const publicReadRateLimit = rateLimit({
    windowMs: 60 * 1000,
    limit: 120,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  // Every page loads the bot catalog, and many visitors can share one address.
  const publicCatalogRateLimit = rateLimit({
    windowMs: 60 * 1000,
    limit: 600,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const publicTelemetryRateLimit = rateLimit({
    windowMs: 60 * 1000,
    limit: 60,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const publicSignupRateLimit = rateLimit({
    windowMs: 60 * 60 * 1000,
    limit: 5,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const ownerCredentialAuthorized = (req: Request): boolean => {
    const identity = getAuthenticatedOAuthIdentity(req);
    return isOwnerEmail(identity?.email, process.env.OWNER_EMAIL) || ownerActionAuthorized(req) || billingOwnerAuthorized(req);
  };
  const requireOwnerRead = (req: Request, res: Response): boolean => {
    if (!ownerCredentialAuthorized(req)) {
      res.status(401).json({ error: "Configured owner sign-in or owner action token required." });
      return false;
    }
    return true;
  };
  const requireOwnerAction = (req: Request, res: Response): boolean => {
    if (!requireOwnerRead(req, res)) return false;
    const origin = req.get("origin");
    const serviceTokenAuthorized = ownerActionAuthorized(req) || billingOwnerAuthorized(req);
    if (origin ? !isSameOriginRequest(req) : !serviceTokenAuthorized) {
      res.status(403).json({ error: "Same-origin owner session or owner service token required." });
      return false;
    }
    return true;
  };
  const ownerReadMiddleware = (req: Request, res: Response, next: NextFunction) => {
    if (requireOwnerRead(req, res)) next();
  };
  const ownerActionMiddleware = (req: Request, res: Response, next: NextFunction) => {
    if (requireOwnerAction(req, res)) next();
  };
  // Bots, tasks, and settings are shared by everyone, so only the owner may change them.
  // The laptop app's local test mode has no sign-in provider and keeps working on its own computer.
  const sharedStateMiddleware = (req: Request, res: Response, next: NextFunction) => {
    if (isLocalTestRequest(req) || requireOwnerAction(req, res)) next();
  };
  // Visitors see the public bot catalog without the instructions behind each bot.
  const toVisibleBots = <T extends { systemPrompt: string }>(req: Request, bots: T[]): T[] =>
    apiRequestAuthenticated(req) ? bots : bots.map((bot) => ({ ...bot, systemPrompt: "" }));
  const commandCenterRecordSchema = z.object({
    recordType: z.string().min(1).max(80).regex(/^[a-z0-9][a-z0-9._-]*$/),
    recordKey: z.string().min(1).max(180),
    source: z.string().min(1).max(180),
    status: z.enum(["catalogued", "planned", "implemented", "sandbox_verified", "benchmark_verified", "regression_verified", "production_verified", "verified", "failed", "needs_review"]).default("catalogued"),
    payload: z.record(z.string(), z.unknown()).default({}),
  }).strict();

  const toPublicCommandCenterRecord = (record: typeof commandCenterRecords.$inferSelect) => {
    const { ownerId: _ownerId, ...publicRecord } = record;
    return publicRecord;
  };

  // Persona Studio profiles use the existing signed OAuth identity and owner-scoped PostgreSQL records.
  app.get("/api/buddy/persona-studio", rateLimit({ windowMs: 60_000, limit: 60, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    try {
      const profile = await getPersonaStudioProfile(identity.ownerId);
      return res.json({ profile, persistence: "postgres_owner_scoped" });
    } catch {
      return res.status(503).json({ message: "Persona Studio storage is temporarily unavailable." });
    }
  });

  app.put("/api/buddy/persona-studio", rateLimit({ windowMs: 60_000, limit: 20, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    if (!isSameOriginRequest(req)) return res.status(403).json({ message: "Same-origin request required" });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    try {
      const profile = await savePersonaStudioProfile(identity.ownerId, req.body);
      return res.json({ profile, persistence: "postgres_owner_scoped" });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      return res.status(503).json({ message: "Persona Studio profile could not be saved." });
    }
  });

  const commandCenterReadLimit = (value: unknown) => {
    const parsed = Number(value ?? 50);
    return Number.isInteger(parsed) && parsed >= 1 ? Math.min(parsed, 100) : 50;
  };
  const commandCenterReadCursor = (value: unknown): number | null => {
    if (value === undefined || value === null) return null;
    if (typeof value !== "string" || value.trim() === "") return null;
    const parsed = Number(value);
    return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : null;
  };

  // Private, owner-scoped durable records. Static GitHub Pages data remains read-only;
  // writes are accepted only by the authenticated application backend.
  app.get("/api/command-center/records", rateLimit({ windowMs: 60_000, limit: 120, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    res.setHeader("Cache-Control", "no-store, private");
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to access private Command Center records." });
    const query = typeof req.query.q === "string" ? req.query.q.trim().slice(0, 160) : "";
    const type = typeof req.query.type === "string" ? req.query.type.trim().slice(0, 80) : "";
    const limit = commandCenterReadLimit(req.query.limit);
    const beforeId = commandCenterReadCursor(req.query.beforeId);
    if (req.query.beforeId !== undefined && beforeId === null) return res.status(400).json({ error: "Invalid pagination cursor." });
    const clauses = [sql`owner_id = ${identity.ownerId}`];
    if (type) clauses.push(sql`record_type = ${type}`);
    if (beforeId !== null) clauses.push(sql`id < ${beforeId}`);
    if (query) {
      const pattern = "%" + query.replaceAll("%", "\\%").replaceAll("_", "\\_") + "%";
      clauses.push(sql`(record_type ILIKE ${pattern} OR record_key ILIKE ${pattern} OR source ILIKE ${pattern} OR status ILIKE ${pattern} OR payload::text ILIKE ${pattern})`);
    }
    try {
      const records = await withBuddyConversationOwner(identity.ownerId, (tx) =>
        tx.select().from(commandCenterRecords)
          .where(sql`${clauses.reduce((combined, clause) => sql`(${combined}) AND (${clause})`)}`)
          .orderBy(sql`id DESC`).limit(limit)
      );
      return res.json({
        records: records.map(toPublicCommandCenterRecord),
        count: records.length,
        limit,
        nextCursor: records.length === limit ? records[records.length - 1]?.id ?? null : null,
        scope: "owner",
      });
    } catch {
      return res.status(503).json({ error: "Command Center storage is temporarily unavailable." });
    }
  });

  // A single bounded owner-scoped export produces a portable backup from one database read.
  app.get("/api/command-center/export", rateLimit({ windowMs: 60_000, limit: 20, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    res.setHeader("Cache-Control", "no-store, private");
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to export private Command Center records." });
    try {
      const records = await withBuddyConversationOwner(identity.ownerId, (tx) =>
        tx.select().from(commandCenterRecords)
          .where(sql`owner_id = ${identity.ownerId}`)
          .orderBy(sql`id ASC`).limit(5001)
      );
      if (records.length > 5000) {
        return res.status(413).json({ error: "Backup exceeds the 5,000-record export limit. Use the database backup procedure for larger workspaces." });
      }
      const backup = {
        schema: "dreamco.command_center.backup.v1",
        exportedAt: new Date().toISOString(),
        recordCount: records.length,
        records: records.map(({ recordType, recordKey, source, status, payload, createdAt, updatedAt }) => ({ recordType, recordKey, source, status, payload, createdAt, updatedAt })),
      };
      if (Buffer.byteLength(JSON.stringify(backup), "utf8") > 25 * 1024 * 1024) {
        return res.status(413).json({ error: "Backup exceeds the 25 MiB export limit. Use the database backup procedure for larger workspaces." });
      }
      return res.json(backup);
    } catch {
      return res.status(503).json({ error: "Command Center backup could not be read." });
    }
  });

  // Restore is deliberately merge-only: it never deletes records and always binds
  // imported rows to the authenticated owner, ignoring any owner/id fields in a file.
  const commandCenterRestoreSchema = z.object({
    schema: z.literal("dreamco.command_center.backup.v1"),
    records: z.array(commandCenterRecordSchema.extend({ createdAt: z.coerce.date().optional(), updatedAt: z.coerce.date().optional() }).strict()).min(1).max(20),
  }).strict();

  app.post("/api/command-center/restore", rateLimit({ windowMs: 15 * 60_000, limit: 600, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required." });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to restore Command Center records." });
    const parsed = commandCenterRestoreSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json({ error: "Invalid Command Center backup batch.", details: zodValidationError(parsed.error) });
    const encoded = JSON.stringify(parsed.data.records);
    if (Buffer.byteLength(encoded, "utf8") > 80 * 1024) return res.status(413).json({ error: "Restore batch exceeds the 80 KiB request limit." });
    const keys = new Set<string>();
    for (const record of parsed.data.records) {
      const key = `${record.recordType}\0${record.recordKey}`;
      if (keys.has(key)) return res.status(400).json({ error: "Restore batch contains duplicate record identities." });
      keys.add(key);
      if (Buffer.byteLength(JSON.stringify(record.payload), "utf8") > 64 * 1024) {
        return res.status(413).json({ error: "A restored record exceeds the 64 KiB payload limit." });
      }
    }
    try {
      await withBuddyConversationOwner(identity.ownerId, async (tx) => {
        await tx.insert(commandCenterRecords).values(parsed.data.records.map(({ createdAt, updatedAt, ...record }) => ({
          ownerId: identity.ownerId,
          ...record,
          ...(createdAt ? { createdAt } : {}),
          ...(updatedAt ? { updatedAt } : {}),
        }))).onConflictDoUpdate({
          target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
          set: { source: sql`excluded.source`, status: sql`excluded.status`, payload: sql`excluded.payload`, updatedAt: new Date() },
        });
      });
      return res.json({ persisted: true, restored: parsed.data.records.length, mode: "merge_only", deletions: 0 });
    } catch {
      return res.status(503).json({ error: "Restore batch failed; no success is being claimed." });
    }
  });

  app.post("/api/command-center/sync", rateLimit({ windowMs: 60 * 60_000, limit: 3, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required." });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to synchronize private Command Center data." });

    // Only generator-produced, public-safe catalog files are ingested. Hashes are
    // checked against the generated index before any database write is attempted.
    const artifactCollections: Record<string, string[]> = {
      "bots.json": ["items"],
      "divisions.json": ["items"],
      "capabilities.json": ["items"],
      "benchmarks.json": ["items"],
      "workflows.json": ["items"],
      "legacy-bots.json": ["bots", "canonical_markdown_links", "by_division"],
      "project-coverage.json": ["items", "excluded_behaviors"],
      "repository-browser.json": ["items", "areas", "pages"],
      "system-health.json": ["checks"],
      "data-observability.json": ["sources", "observability_gaps"],
      "release-readiness.json": ["blockers", "required_commands"],
      "repository-inventory.json": ["evidence_refs", "evidence_taxonomy", "organization.areas", "files_by_extension", "files_by_top_level_area", "summary", "security_observations"],
    };
    try {
      const indexPath = resolve(process.cwd(), "website/data/command-center/index.json");
      const index = JSON.parse(readFileSync(indexPath, "utf8")) as { source_sha256?: string; artifacts?: Array<{ name: string; sha256: string }> };
      if (!Array.isArray(index.artifacts)) return res.status(503).json({ error: "Generated Command Center index is invalid." });
      const prepared: Array<{ ownerId: string; recordType: string; recordKey: string; source: string; status: string; payload: Record<string, unknown> }> = [];
      const unsupportedArtifacts = index.artifacts.filter((artifact) => !artifactCollections[artifact.name]);
      if (unsupportedArtifacts.length) return res.status(409).json({ error: "Command Center sync is missing handlers for generated artifacts.", unsupported: unsupportedArtifacts.map((artifact) => artifact.name) });
      const artifactCounts: Record<string, number> = {};
      const inventorySummary = { masterbots: 65, domainProfiles: 55, proposedExactMatches: 45, unresolvedDomainProfiles: 10, unresolvedMasterbotMappings: 20, sharedPlatformMasterbots: 20 };
      let skipped = 0;
      const appendRecord = (recordType: string, recordKey: string, source: string, payload: Record<string, unknown>, rawStatus: unknown = "catalogued"): boolean => {
        if (Buffer.byteLength(JSON.stringify(payload), "utf8") > 64 * 1024) { skipped += 1; return false; }
        const status = typeof rawStatus === "string" && ["catalogued", "planned", "implemented", "sandbox_verified", "benchmark_verified", "regression_verified", "production_verified", "verified", "failed", "needs_review"].includes(rawStatus)
          ? rawStatus : "catalogued";
        prepared.push({ ownerId: identity.ownerId, recordType, recordKey, source, status, payload });
        return true;
      };
      if (appendRecord("command_center_index", "latest", "repository:website/data/command-center/index.json", { ...index, generated_artifact: "index.json" }, "implemented")) artifactCounts["index.json"] = 1;
      const valueAtPath = (root: Record<string, unknown>, path: string): unknown =>
        path.split(".").reduce<unknown>((value, part) => value && typeof value === "object" ? (value as Record<string, unknown>)[part] : undefined, root);
      for (const artifact of index.artifacts) {
        const collections = artifactCollections[artifact.name];
        if (!collections) continue;
        const path = resolve(process.cwd(), "website/data/command-center", artifact.name);
        const contents = readFileSync(path, "utf8");
        const digest = createHash("sha256").update(contents).digest("hex");
        if (digest !== artifact.sha256) return res.status(409).json({ error: `Generated artifact hash mismatch: ${artifact.name}. Regenerate the Command Center data before syncing.` });
        const document = JSON.parse(contents) as Record<string, unknown>;
        const recordType = artifact.name.replace(/\.json$/i, "");
        let accepted = 0;
        for (const collectionPath of collections) {
          const collection = valueAtPath(document, collectionPath);
          if (collection === undefined || collection === null || (typeof collection !== "object")) {
            return res.status(409).json({ error: `Generated artifact collection is missing or invalid: ${artifact.name}#${collectionPath}.` });
          }
          if (Array.isArray(collection)) {
            for (const [position, item] of collection.entries()) {
              const row: Record<string, unknown> = item && typeof item === "object" && !Array.isArray(item)
                ? item as Record<string, unknown>
                : { value: item };
              const rawKey = row.id ?? row.slug ?? row.path ?? row.name ?? row.key ?? row.value;
              const key = `${String(rawKey ?? "row")}:${position}`;
              if (appendRecord(`${recordType}_${collectionPath.replaceAll(".", "_")}`, key,
                `repository:website/data/command-center/${artifact.name}`,
                { ...row, generated_artifact: artifact.name, generated_artifact_sha256: digest }, row.status)) accepted += 1;
            }
          } else if (collection && typeof collection === "object") {
            for (const [key, value] of Object.entries(collection as Record<string, unknown>)) {
              const payload: Record<string, unknown> = value && typeof value === "object" && !Array.isArray(value)
                ? value as Record<string, unknown> : { value };
              if (appendRecord(`${recordType}_${collectionPath.replaceAll(".", "_")}`, key,
                `repository:website/data/command-center/${artifact.name}`,
                { ...payload, generated_key: key, generated_artifact: artifact.name, generated_artifact_sha256: digest })) accepted += 1;
            }
          }
        }
        if (Buffer.byteLength(contents, "utf8") <= 64 * 1024) {
          if (appendRecord(`${recordType}_snapshot`, "latest", `repository:website/data/command-center/${artifact.name}`,
            { ...document, generated_artifact: artifact.name, generated_artifact_sha256: digest },
            document.status ?? document.overall_status)) accepted += 1;
        }
        const metadata = Object.fromEntries(Object.entries(document).filter(([, value]) =>
          value === null || typeof value !== "object"));
        if (appendRecord(`${recordType}_metadata`, "latest", `repository:website/data/command-center/${artifact.name}`,
          { ...metadata, generated_artifact: artifact.name, generated_artifact_sha256: digest })) accepted += 1;
        const summary = document.summary;
        if (summary && typeof summary === "object" && !Array.isArray(summary) &&
          appendRecord(`${recordType}_summary`, "latest", `repository:website/data/command-center/${artifact.name}`,
            { ...(summary as Record<string, unknown>), generated_artifact: artifact.name, generated_artifact_sha256: digest })) accepted += 1;
        artifactCounts[artifact.name] = accepted;
      }
      const canonicalMasterbotFiles = [
        { name: "masterbot-65-registry.json", path: resolve(process.cwd(), "config/masterbot-65-registry.json"), recordType: "masterbots", listKey: "divisions", expectedCount: 65 },
        { name: "masterbot-65-mission-contracts.json", path: resolve(process.cwd(), "config/masterbot-65-mission-contracts.json"), recordType: "masterbot_missions", listKey: "divisions", expectedCount: 65 },
        { name: "masterbot-55-domain-crosswalk.json", path: resolve(process.cwd(), "config/generated/masterbot-55-domain-crosswalk.json"), recordType: "domain_crosswalk", listKey: "domains", expectedCount: 55 },
        { name: "canonical-120-division-catalog.json", path: resolve(process.cwd(), "config/generated/canonical-120-division-catalog.json"), recordType: "divisions", listKey: "divisions", expectedCount: 120 },
      ];
      for (const file of canonicalMasterbotFiles) {
        const contents = readFileSync(file.path, "utf8");
        const digest = createHash("sha256").update(contents).digest("hex");
        const document = JSON.parse(contents) as {
          canonical_count?: number;
          canonical_division_count?: number;
          counts?: {
            masterbots?: number;
            domain_divisions?: number;
            proposed_exact_name_matches?: number;
            approved_primary_domain_mappings?: number;
            approved_collaborator_mappings?: number;
            approved_shared_platform_services?: number;
            unresolved_domain_divisions?: number;
            unresolved_masterbots?: number;
            masterbot_divisions?: number;
            total_independent_training_targets?: number;
            approved_primary_links?: number;
            approved_collaborator_links?: number;
            shared_platform_masterbots?: number;
            unresolved_domain_mappings?: number;
            unresolved_masterbot_mappings?: number;
          };
          divisions?: Array<Record<string, unknown>>;
          domains?: Array<Record<string, unknown>>;
        };
        const items = file.listKey === "domains" ? document.domains : document.divisions;
        const invalidInventory =
          !Array.isArray(items) || items.length !== file.expectedCount ||
          (file.name === "masterbot-65-registry.json" && document.canonical_count !== 65) ||
          (file.name === "masterbot-65-mission-contracts.json" && document.canonical_count !== 65) ||
          (file.name === "masterbot-55-domain-crosswalk.json" && (
            document.counts?.masterbots !== 65 ||
            document.counts?.domain_divisions !== 55 ||
            document.counts?.approved_primary_domain_mappings !== 45 ||
            document.counts?.approved_collaborator_mappings !== 10 ||
            document.counts?.approved_shared_platform_services !== 20 ||
            document.counts?.unresolved_domain_divisions !== 0 ||
            document.counts?.unresolved_masterbots !== 0
          )) ||
          (file.name === "canonical-120-division-catalog.json" && (
            document.canonical_division_count !== 120 ||
            document.counts?.masterbot_divisions !== 65 ||
            document.counts?.domain_divisions !== 55 ||
            document.counts?.total_independent_training_targets !== 120 ||
            document.counts?.approved_primary_links !== 45 ||
            document.counts?.approved_collaborator_links !== 10 ||
            document.counts?.shared_platform_masterbots !== 20 ||
            document.counts?.unresolved_domain_mappings !== 0 ||
            document.counts?.unresolved_masterbot_mappings !== 0
          ));
        if (invalidInventory) {
          return res.status(409).json({ error: `Canonical DreamCo inventory validation failed: ${file.name}.` });
        }
        let accepted = 0;
        for (const [position, item] of items.entries()) {
          const rawKey = item.id ?? item.masterbot_id ?? item.domain_id;
          const key = typeof rawKey === "string" || typeof rawKey === "number" ? String(rawKey) : String(position + 1);
          const payload = { ...item, generated_artifact: file.name, generated_artifact_sha256: digest };
          if (Buffer.byteLength(JSON.stringify(payload), "utf8") > 64 * 1024) { skipped += 1; continue; }
          const rawStatus = typeof item.status === "string" ? item.status : "catalogued";
          const status = file.listKey === "domains" && (item.review_required === true || item.owner_approval == null)
            ? "needs_review"
            : ["catalogued", "planned", "implemented", "verified", "failed", "needs_review"].includes(rawStatus)
              ? rawStatus : "catalogued";
          prepared.push({
            ownerId: identity.ownerId,
            recordType: file.recordType,
            recordKey: key,
            source: `repository:${file.name.startsWith("masterbot-55") || file.name.startsWith("canonical-120") ? "config/generated" : "config"}/${file.name}`,
            status,
            payload,
          });
          accepted += 1;
        }
        artifactCounts[file.name] = accepted;
      }

      prepared.push({
        ownerId: identity.ownerId,
        recordType: "catalog_sync",
        recordKey: typeof index.source_sha256 === "string" ? index.source_sha256 : "generated-index",
        source: "repository:website/data/command-center/index.json",
        status: skipped === 0 ? "implemented" : "needs_review",
        payload: {
          source_sha256: index.source_sha256 ?? null,
          artifacts: artifactCounts,
          inventories: inventorySummary,
          recordsPrepared: prepared.length,
          recordsSkipped: skipped,
          synchronizedAt: new Date().toISOString(),
        },
      });

      await withBuddyConversationOwner(identity.ownerId, async (tx) => {
        for (let offset = 0; offset < prepared.length; offset += 200) {
          const batch = prepared.slice(offset, offset + 200);
          await tx.insert(commandCenterRecords).values(batch).onConflictDoUpdate({
            target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
            set: { source: sql`excluded.source`, status: sql`excluded.status`, payload: sql`excluded.payload`, updatedAt: new Date() },
          });
        }
      });
      return res.json({
        persisted: true,
        complete: skipped === 0,
        recordsPersisted: prepared.length,
        recordsSkipped: skipped,
        artifacts: artifactCounts,
        inventories: inventorySummary,
        source: "hash-verified generated repository catalog",
        note: "Catalog status is preserved as metadata; synchronization does not prove runtime or production readiness.",
      });
    } catch (error) {
      console.error("Command Center catalog sync failed:", error instanceof Error ? error.message : "unknown error");
      return res.status(503).json({ error: "Command Center synchronization failed; no success is being claimed." });
    }
  });

  app.post("/api/command-center/records", rateLimit({ windowMs: 60_000, limit: 60, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required." });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to save Command Center records." });
    const parsed = commandCenterRecordSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json({ error: "Invalid Command Center record.", details: zodValidationError(parsed.error) });
    let payloadBytes = 0;
    try { payloadBytes = Buffer.byteLength(JSON.stringify(parsed.data.payload), "utf8"); } catch { return res.status(400).json({ error: "Record payload must be JSON serializable." }); }
    if (payloadBytes > 64 * 1024) return res.status(413).json({ error: "Record payload exceeds the 64 KiB limit." });
    try {
      const [record] = await withBuddyConversationOwner(identity.ownerId, (tx) =>
        tx.insert(commandCenterRecords).values({
          ownerId: identity.ownerId,
          ...parsed.data,
        }).onConflictDoUpdate({
          target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
          set: { source: parsed.data.source, status: parsed.data.status, payload: parsed.data.payload, updatedAt: new Date() },
        }).returning()
      );
      return res.status(200).json({ record: toPublicCommandCenterRecord(record), persisted: true });
    } catch {
      return res.status(503).json({ error: "Command Center storage is temporarily unavailable; the record was not confirmed saved." });
    }
  });

  // Owner-scoped Buddy complaint intake. Complaint content is bounded, redacted,
  // deduplicated per owner, and never sent to an LLM or executed as code.
  app.post("/api/buddy/complaints", rateLimit({ windowMs: 60_000, limit: 5, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    res.setHeader("Cache-Control", "no-store, private");
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required." });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to submit a private Buddy complaint." });
    const parsed = buddyComplaintSubmissionSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json({ error: "Invalid complaint submission.", details: zodValidationError(parsed.error) });
    try {
      const candidate = buildBuddyComplaintRecord(identity.ownerId, parsed.data);
      const saved = await withBuddyConversationOwner(identity.ownerId, async (tx) => {
        const [record] = await tx.insert(commandCenterRecords).values({
          ownerId: identity.ownerId,
          recordType: "buddy_complaint",
          recordKey: candidate.recordKey,
          source: "authenticated-buddy-client",
          status: "catalogued",
          payload: candidate.payload,
        }).onConflictDoUpdate({
          target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
          set: {
            payload: sql`${commandCenterRecords.payload} || jsonb_build_object(
              'occurrenceCount',
              COALESCE(NULLIF(${commandCenterRecords.payload}->>'occurrenceCount', '')::integer, 0) + 1,
              'lastSubmittedAt', CURRENT_TIMESTAMP
            )`,
            updatedAt: sql`CURRENT_TIMESTAMP`,
          },
        }).returning();
        return record;
      });
      return res.status(201).json({
        complaint: saved.payload,
        deduplicated: Number((saved.payload as Record<string, unknown>).occurrenceCount ?? 1) > 1,
        persistence: "private_owner_scoped_postgres",
      });
    } catch {
      return res.status(503).json({ error: "Complaint storage is unavailable; the complaint was not confirmed saved." });
    }
  });

  app.get("/api/buddy/complaints", rateLimit({ windowMs: 60_000, limit: 30, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    res.setHeader("Cache-Control", "no-store, private");
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to view private Buddy complaints." });
    try {
      const records = await withBuddyConversationOwner(identity.ownerId, (tx) =>
        tx.select().from(commandCenterRecords)
          .where(sql`owner_id = ${identity.ownerId} AND record_type = 'buddy_complaint'`)
          .orderBy(sql`updated_at DESC`)
          .limit(100)
      );
      return res.json({
        complaints: records.map((record) => record.payload),
        count: records.length,
        scope: "owner",
      });
    } catch {
      return res.status(503).json({ error: "Complaint history is temporarily unavailable." });
    }
  });

  const localTestEntitlement = getLocalTestEntitlement();

  if (localTestEntitlement) {
    app.get("/api/local-test/status", (_req, res) => {
      res.json({
        ok: true,
        mode: "local_test",
        entitlement: localTestEntitlement,
        databaseConfigured: Boolean(process.env.DATABASE_URL) && process.env.DREAMCO_DATABASE_PLACEHOLDER !== "1",
        message: "Local test mode is active. This does not prove a paid Stripe subscription.",
      });
    });

    // The same test entitlement is already public at /api/local-test/status, and production never enables it.
    app.get("/api/stripe/subscription-status", publicReadRateLimit, (_req, res) => {
      res.json(localTestEntitlement);
    });
  }

  try {
    await ensureSeeded();
  } catch (error) {
    if (!localTestEntitlement) throw error;
    const message = error instanceof Error ? error.message : String(error);
    console.warn(`Local test mode started without database seed data: ${message}`);
  }

  // Shared fail-closed safety guard; owner authorization and provider budgets remain separate controls.
  const BUDDY_HIGH_RISK_ROUTES = [
    "/api/buddy/execute-code",
    "/api/buddy/analyze-image",
    "/api/buddy/agent-run",
  ];
  app.use(BUDDY_HIGH_RISK_ROUTES, createBuddyExecutionGuard(() => storage.getSetting("kill_switch")));

  // ===== LOCAL-FIRST VOICE AND LIKENESS =====
  app.post("/api/voice/clone", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const request = mediaRenderPlanRequestSchema.parse(req.body);
      if (request.mediaType !== "voice_replication") {
        return res.status(400).json({ error: "The compatibility route accepts voice_replication plans only." });
      }
      res.status(202).json(buildMediaRenderPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Voice plan failed." });
    }
  });

  app.get("/api/voice/voices", (_req, res) => {
    const media = getLocalMediaCatalog();
    res.json({
      schema: media.schema,
      voices: media.engines.filter((engine) => engine.modalities.some((modality) => modality.includes("speech") || modality.includes("voice"))),
      paidProviderRequired: false,
    });
  });

  app.get("/api/buddy/media/engines", (_req, res) => {
    res.json(getLocalMediaCatalog());
  });

  app.post("/api/buddy/media/render-plan", (req, res) => {
    try {
      const request = mediaRenderPlanRequestSchema.parse(req.body);
      res.status(202).json(buildMediaRenderPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Media plan failed." });
    }
  });

  app.post("/api/buddy/media/benchmark-plan", (req, res) => {
    try {
      const request = mediaBenchmarkPlanRequestSchema.parse(req.body);
      res.status(202).json(buildMediaBenchmarkPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Media benchmark plan failed." });
    }
  });

  app.get("/api/buddy/media/quality/catalog", (_req, res) => {
    res.json(getMediaQualityLabCatalog());
  });

  app.post("/api/buddy/media/quality/candidate-plan", (req, res) => {
    try {
      const request = mediaCandidatePlanRequestSchema.parse(req.body);
      res.status(202).json(buildMediaCandidatePlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Media candidate plan failed." });
    }
  });

  app.post("/api/buddy/media/quality/evaluate", (req, res) => {
    try {
      const request = mediaQualityEvaluationRequestSchema.parse(req.body);
      res.status(200).json(evaluateMediaCandidates(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Media quality evaluation failed." });
    }
  });

  app.get("/api/buddy/behavior/catalog", (_req, res) => {
    res.json(getCommunicationBehaviorCatalog());
  });

  app.post("/api/buddy/behavior/profile", (req, res) => {
    try {
      const request = communicationPlanRequestSchema.parse(req.body);
      res.status(202).json(buildCommunicationPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Communication profile failed." });
    }
  });

  app.post("/api/buddy/behavior/benchmark-plan", (req, res) => {
    try {
      const request = communicationBenchmarkRequestSchema.parse(req.body);
      res.status(202).json(buildCommunicationBenchmarkPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Communication benchmark plan failed." });
    }
  });

  app.get("/api/buddy/self-improvement/catalog", (_req, res) => {
    res.json(getSelfImprovementCatalog());
  });

  app.post("/api/buddy/self-improvement/plan", (req, res) => {
    try {
      const request = recursiveImprovementRequestSchema.parse(req.body);
      res.status(202).json(createRecursiveImprovementPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Improvement plan failed." });
    }
  });

  app.post("/api/buddy/grounding/review", (req, res) => {
    try {
      const request = groundingReviewRequestSchema.parse(req.body);
      res.status(200).json(createGroundingReview(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Grounding review failed." });
    }
  });

  app.get("/api/buddy/workforce", (_req, res) => {
    res.json(buildWorkforceRegistry());
  });

  app.post("/api/buddy/workforce/job-analysis", (req, res) => {
    try {
      const request = jobOpportunityRequestSchema.parse(req.body);
      res.status(201).json(analyzeJobOpportunity(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Job analysis failed." });
    }
  });

  app.post("/api/buddy/workforce/service-opportunity", (req, res) => {
    try {
      const request = jobOpportunityRequestSchema.parse(req.body);
      res.status(201).json(createServiceOpportunity(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Service opportunity failed." });
    }
  });

  app.post("/api/buddy/workforce/payment-plan", (req, res) => {
    try {
      const request = paymentRoutingRequestSchema.parse(req.body);
      res.status(201).json(createPaymentRoutingPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Payment plan failed." });
    }
  });

  app.post("/api/buddy/workforce/professional-review", (req, res) => {
    try {
      const request = professionalReviewRequestSchema.parse(req.body);
      res.status(201).json(createProfessionalReviewPacket(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Professional review packet failed." });
    }
  });

  app.post("/api/buddy/workforce/voice-sandbox", (req, res) => {
    try {
      const request = voiceSandboxRequestSchema.parse(req.body);
      res.status(201).json(createVoiceSandboxPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Voice sandbox plan failed." });
    }
  });

  app.post("/api/buddy/workforce/sales-academy", (req, res) => {
    try {
      const request = salesAcademyRequestSchema.parse(req.body);
      res.status(201).json(createSalesAcademyPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Sales Academy plan failed." });
    }
  });

  app.post("/api/buddy/workforce/autonomous-sales-plan", (req, res) => {
    try {
      const request = autonomousSalesPlanRequestSchema.parse(req.body);
      res.status(201).json(createAutonomousSalesPlan(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Autonomous sales plan failed." });
    }
  });

  // ===== WEB SEARCH =====
  app.post("/api/search/web", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { query, numResults = 5 } = req.body ?? {};
      if (!query || !String(query).trim()) return res.status(400).json({ error: "Query is required" });
      const q = String(query).trim();

      // Try Serper API first
      const serperKey = process.env.SERPER_API_KEY;
      if (serperKey) {
        const r = await fetch("https://google.serper.dev/search", {
          method: "POST",
          headers: { "X-API-KEY": serperKey, "Content-Type": "application/json" },
          body: JSON.stringify({ q, num: numResults }),
        });
        if (r.ok) {
          const data = await r.json() as any;
          const results = (data.organic ?? []).slice(0, numResults).map((item: any) => ({
            title: item.title, url: item.link, snippet: item.snippet,
          }));
          // Use Buddy (OpenAI) to synthesize a useful answer from results
          const synthesis = await openai.chat.completions.create({
            model: "gpt-4o-mini",
            messages: [
              { role: "system", content: "You are Buddy Bot, DreamCo's research AI. Synthesize the search results into a clear, actionable answer. Include source links." },
              { role: "user", content: `Query: ${q}\n\nSearch results:\n${results.map((r: any, i: number) => `${i+1}. ${r.title}\n${r.url}\n${r.snippet}`).join("\n\n")}` },
            ],
            max_tokens: 800,
          });
          return res.json({ query: q, results, synthesis: synthesis.choices[0]?.message?.content ?? "", source: "serper" });
        }
      }

      // Fall back to GitHub search for tech queries + OpenAI synthesis
      const ghResponse = await fetch(`https://api.github.com/search/repositories?q=${encodeURIComponent(q)}&sort=stars&per_page=${numResults}`, {
        headers: { "Accept": "application/vnd.github.v3+json", ...(process.env.GITHUB_TOKEN ? { "Authorization": `token ${process.env.GITHUB_TOKEN}` } : {}) },
      });
      const ghData = await ghResponse.json() as any;
      const ghResults = (ghData.items ?? []).slice(0, numResults).map((item: any) => ({
        title: item.full_name, url: item.html_url, snippet: item.description ?? "No description",
        stars: item.stargazers_count, language: item.language,
      }));

      // Use OpenAI to synthesize a general research answer
      const synthesis = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: "You are Buddy Bot, DreamCo's research AI. Answer the query with your knowledge + the GitHub repos found. Be comprehensive and include actionable steps." },
          { role: "user", content: `Research query: ${q}\n\nTop GitHub repos found:\n${ghResults.map((r: any, i: number) => `${i+1}. ${r.title} (⭐${r.stars}) — ${r.snippet}\n${r.url}`).join("\n\n")}` },
        ],
        max_tokens: 1000,
      });

      res.json({ query: q, results: ghResults, synthesis: synthesis.choices[0]?.message?.content ?? "", source: "github+openai" });
    } catch (e: any) {
      console.error("[search] web error:", e.message);
      res.status(500).json({ error: e.message || "Search failed" });
    }
  });

  // ===== GITHUB INTELLIGENCE =====
  // Every bot gets a GitHub intelligence feed — top tools/repos by topic
  app.get("/api/github-intel/trending", async (req, res) => {
    try {
      const topic = String(req.query.topic ?? "artificial-intelligence");
      const language = req.query.language as string | undefined;
      const langFilter = language ? `+language:${language}` : "";
      const ghUrl = `https://api.github.com/search/repositories?q=topic:${encodeURIComponent(topic)}${langFilter}&sort=stars&order=desc&per_page=10`;
      const r = await fetch(ghUrl, {
        headers: { "Accept": "application/vnd.github.v3+json", ...(process.env.GITHUB_TOKEN ? { "Authorization": `token ${process.env.GITHUB_TOKEN}` } : {}) },
      });
      const data = await r.json() as any;
      const repos = (data.items ?? []).map((item: any) => ({
        name: item.full_name, url: item.html_url, description: item.description,
        stars: item.stargazers_count, language: item.language, updatedAt: item.pushed_at,
        topics: item.topics ?? [],
      }));
      res.json({ topic, repos, fetchedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "GitHub intel fetch failed" });
    }
  });

  // Search GitHub for specific tools/code patterns
  app.post("/api/github-intel/search", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { query, type = "repositories" } = req.body ?? {};
      if (!query) return res.status(400).json({ error: "Query required" });
      const r = await fetch(`https://api.github.com/search/${type}?q=${encodeURIComponent(String(query))}&sort=stars&per_page=8`, {
        headers: { "Accept": "application/vnd.github.v3+json", ...(process.env.GITHUB_TOKEN ? { "Authorization": `token ${process.env.GITHUB_TOKEN}` } : {}) },
      });
      const data = await r.json() as any;
      res.json({ query, results: data.items ?? [], total: data.total_count ?? 0 });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "GitHub search failed" });
    }
  });

  // ===== APPROVAL NOTIFICATION PLANNING =====
  app.get("/api/approval-notifications/capabilities", (_req, res) => {
    const adapters = outboundAdapterReadiness();
    res.json({
      schema: "dreamco.approval_notification_capabilities.v1",
      channels: {
        in_app: { status: adapters.channels.in_app.status, adapter: adapters.channels.in_app.adapter },
        email: { status: adapters.channels.email.status, adapter: adapters.channels.email.adapter },
        sms: { status: adapters.channels.sms.status, adapter: adapters.channels.sms.adapter, explicitOptInRequired: true },
        voice_call: { status: adapters.channels.voice_call.status, adapter: adapters.channels.voice_call.adapter, explicitOptInRequired: true },
      },
      verifiedDestinationRequired: true,
      rawContactDetailsAccepted: false,
      liveDispatchAvailableFromThisRoute: false,
    });
  });

  app.post("/api/approval-notifications/plan", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const request = approvalNotificationRequestSchema.parse(req.body?.request);
      const preferences = notificationPreferencesSchema.parse(req.body?.preferences);
      res.status(201).json(createApprovalNotificationPlan(request, preferences));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  // ===== EXECUTABLE BOT FLEET =====
  app.post("/api/buddy/route-capability", buddyModelRouteGate("plan"), (req, res) => {
    try {
      const request = buddyCapabilityRouteRequestSchema.parse(req.body);
      const result = getFleetRuntimeRegistry().routeCapability(request);
      res.status(result.execution.status === "approval_required" ? 202 : 201).json(result);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.get("/api/fleet/runtime/health", (_req, res) => {
    res.setHeader("Cache-Control", "no-store");
    res.json(getFleetRuntimeRegistry().summary());
  });

  app.get("/api/fleet/runtime/:slug/health", (req, res) => {
    const runtime = getFleetRuntimeRegistry().get(req.params.slug);
    if (!runtime) return res.status(404).json({ message: "Bot runtime not found" });
    res.setHeader("Cache-Control", "no-store");
    res.json(runtime.health());
  });

  app.post("/api/fleet/runtime/:slug/execute", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const runtime = getFleetRuntimeRegistry().get(req.params.slug as string);
      if (!runtime) return res.status(404).json({ message: "Bot runtime not found" });
      const request = fleetExecutionRequestSchema.parse(req.body);
      const result = runtime.execute(request);
      res.status(result.status === "approval_required" ? 202 : 201).json(result);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.post("/api/fleet/runtime/:slug/test-capability", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const runtime = getFleetRuntimeRegistry().get(req.params.slug as string);
      if (!runtime) return res.status(404).json({ message: "Bot runtime not found" });
      const request = capabilityTestRequestSchema.parse(req.body);
      const result = runtime.testCapability(request.capability);
      res.setHeader("Cache-Control", "no-store");
      res.status(result.status === "sandbox_contract_passed" ? 200 : 422).json(result);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  // ===== COUNCIL SYSTEM =====
  // In-memory council store (persists in process, use DB for production)
  const councilProposals: Array<{
    id: string; botSlug: string; division: string; type: string;
    title: string; description: string; priority: "low"|"medium"|"high"|"critical";
    status: "pending"|"approved"|"rejected"; submittedAt: string;
  }> = [
    { id: "c1", botSlug: "research-bot", division: "CommandCore", type: "upgrade", title: "Add vector memory to all bots", description: "Each bot should store key learnings in a vector DB for retrieval across sessions.", priority: "high", status: "pending", submittedAt: new Date().toISOString() },
    { id: "c2", botSlug: "analytics-hub", division: "CommandCore", type: "integration", title: "Connect Serper API for live web search", description: "Add SERPER_API_KEY to enable real-time web search across all research bots.", priority: "high", status: "pending", submittedAt: new Date().toISOString() },
    { id: "c3", botSlug: "security-compliance-bot", division: "DreamCyber", type: "security", title: "Rotate all API keys every 90 days", description: "Implement automatic key rotation scheduler for all registered platform connections.", priority: "critical", status: "pending", submittedAt: new Date().toISOString() },
  ];

  app.get("/api/council/proposals", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    res.json({ proposals: councilProposals, total: councilProposals.length });
  });

  app.post("/api/council/report", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { botSlug, division, type, title, description, priority = "medium" } = req.body ?? {};
      if (!botSlug || !title || !description) return res.status(400).json({ error: "botSlug, title, description required" });
      const proposal = {
        id: `c${Date.now()}`, botSlug: String(botSlug), division: String(division ?? "unknown"),
        type: String(type ?? "upgrade"), title: String(title), description: String(description),
        priority: (["low","medium","high","critical"].includes(priority) ? priority : "medium") as "low"|"medium"|"high"|"critical",
        status: "pending" as const, submittedAt: new Date().toISOString(),
      };
      councilProposals.unshift(proposal);
      console.log(`[council] New proposal from ${botSlug}: ${title}`);
      res.json({ success: true, proposal });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Council report failed" });
    }
  });

  app.patch("/api/council/proposals/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const { id } = req.params;
    const { status } = req.body ?? {};
    const idx = councilProposals.findIndex(p => p.id === id);
    if (idx === -1) return res.status(404).json({ error: "Proposal not found" });
    if (!["pending","approved","rejected"].includes(status)) return res.status(400).json({ error: "Invalid status" });
    councilProposals[idx].status = status;
    res.json({ success: true, proposal: councilProposals[idx] });
  });

  // ===== BUDDY SELF-TRAINING / BOOTCAMP =====
  app.post("/api/buddy/train", async (req, res) => {
    try {
      const { topic, difficulty = "intermediate", format = "exercise" } = req.body ?? {};
      if (!topic) return res.status(400).json({ error: "Topic required" });
      const prompt = format === "exercise"
        ? `Create a coding bootcamp exercise for: "${topic}". Difficulty: ${difficulty}. Include: 1) Learning objective, 2) Problem statement, 3) Starter code, 4) Expected solution, 5) Test cases, 6) How this earns revenue or solves a real problem.`
        : `Create a self-training curriculum for Buddy Bot to master: "${topic}". Include: phases, resources, practice projects, and how to verify mastery.`;
      const result = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: "You are Buddy Bot, DreamCo's master coder and trainer. Generate high-quality bootcamp content." },
          { role: "user", content: prompt },
        ],
        max_tokens: 1500,
      });
      res.json({
        topic,
        difficulty,
        format,
        content: result.choices[0]?.message?.content ?? "",
        training_state: "curriculum_draft",
        weights_updated: false,
        checkpoint_created: false,
        evaluation_run: false,
        generatedAt: new Date().toISOString(),
      });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Training generation failed" });
    }
  });

  // ===== BOOK STUDY =====
  app.post("/api/buddy/study-book", async (req, res) => {
    try {
      const { title, author, extractType = "key-insights" } = req.body ?? {};
      if (!title) return res.status(400).json({ error: "Book title required" });
      const prompt = extractType === "key-insights"
        ? `Provide a comprehensive study guide for "${title}" by ${author ?? "unknown author"}. Include: 1) Core thesis, 2) 10 key insights, 3) Actionable takeaways for entrepreneurs/AI builders, 4) How to apply the lessons to build revenue-generating systems, 5) Related books to read next.`
        : `Summarize "${title}" by ${author ?? "unknown"} as a structured course outline with modules, lessons, and exercises for each chapter.`;
      const result = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: "You are Buddy Bot, an expert at extracting actionable insights from nonfiction books and turning them into executable business strategies." },
          { role: "user", content: prompt },
        ],
        max_tokens: 2000,
      });
      res.json({ title, author, extractType, content: result.choices[0]?.message?.content ?? "", studiedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Book study failed" });
    }
  });

  // ===== VIBE CODE — Full project generation =====
  app.post("/api/buddy/vibe-code", async (req, res) => {
    try {
      const { description, stack = "React + TypeScript + Tailwind", includeFiles = true } = req.body ?? {};
      if (!description) return res.status(400).json({ error: "Project description required" });
      const result = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: `You are Buddy Bot, the world's best vibe coder. When given a project description, generate a complete, production-ready project in ${stack}. Include ALL files with full code. Format output as JSON: { "projectName": string, "description": string, "stack": string, "files": [{"path": string, "content": string, "type": "tsx"|"ts"|"css"|"json"|"md"}], "commands": string[], "features": string[] }` },
          { role: "user", content: `Vibe code this project from scratch: ${description}\n\nStack: ${stack}\n\nInclude every file needed to run this immediately.` },
        ],
        max_tokens: 3000,
        response_format: { type: "json_object" },
      });
      const raw = result.choices[0]?.message?.content ?? "{}";
      let project: any;
      try { project = JSON.parse(raw); } catch { project = { projectName: "Generated Project", files: [], rawOutput: raw }; }
      res.json({ ...project, generatedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Vibe code generation failed" });
    }
  });

  // ===== GAME BUILDER =====
  app.post("/api/buddy/build-game", async (req, res) => {
    try {
      const { gameType, description } = req.body ?? {};
      if (!description) return res.status(400).json({ error: "Game description required" });
      const result = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: `You are Buddy Bot, expert game developer. Build complete browser games using HTML5 Canvas + JavaScript or Phaser 3. Output as JSON: { "gameName": string, "gameType": string, "files": [{"path": string, "content": string}], "instructions": string, "controls": string }` },
          { role: "user", content: `Build a complete ${gameType ?? "browser"} game: ${description}. Make it fully playable in a browser. Include HTML, CSS, and JavaScript.` },
        ],
        max_tokens: 3000,
        response_format: { type: "json_object" },
      });
      const raw = result.choices[0]?.message?.content ?? "{}";
      let game: any;
      try { game = JSON.parse(raw); } catch { game = { gameName: "Generated Game", files: [], rawOutput: raw }; }
      res.json({ ...game, generatedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Game build failed" });
    }
  });

  // ===== COLLEGE COURSE SIMULATOR =====
  app.post("/api/buddy/simulate-course", async (req, res) => {
    try {
      const { subject, level = "undergraduate", weeks = 12 } = req.body ?? {};
      if (!subject) return res.status(400).json({ error: "Subject required" });
      const result = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: `You are Buddy Bot, curriculum designer. Create complete college course simulations. Output JSON: { "courseTitle": string, "subject": string, "level": string, "creditHours": number, "syllabus": string, "weeks": [{"week": number, "topic": string, "lecture": string, "assignment": string, "quiz": string}], "finalProject": string, "gradingRubric": string }` },
          { role: "user", content: `Simulate a complete ${level} college course on "${subject}" for ${weeks} weeks. Include full syllabus, weekly lectures, assignments, quizzes, and final project.` },
        ],
        max_tokens: 3000,
        response_format: { type: "json_object" },
      });
      const raw = result.choices[0]?.message?.content ?? "{}";
      let course: any;
      try { course = JSON.parse(raw); } catch { course = { courseTitle: subject, weeks: [], rawOutput: raw }; }
      res.json({ ...course, generatedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Course simulation failed" });
    }
  });

  // ===== COMPETITIVE INTELLIGENCE =====
  app.post("/api/intel/competitive", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { competitor, category = "ai-tools" } = req.body ?? {};
      if (!competitor) return res.status(400).json({ error: "Competitor name required" });
      const [ghData, analysisData] = await Promise.all([
        fetch(`https://api.github.com/search/repositories?q=${encodeURIComponent(competitor)}&sort=stars&per_page=5`, {
          headers: { "Accept": "application/vnd.github.v3+json", ...(process.env.GITHUB_TOKEN ? { "Authorization": `token ${process.env.GITHUB_TOKEN}` } : {}) },
        }).then(r => r.json() as Promise<any>),
        openai.chat.completions.create({
          model: "gpt-4o-mini",
          messages: [
            { role: "system", content: "You are DreamCo's competitive intelligence analyst. Analyze competitors and identify weaknesses DreamCo can exploit." },
            { role: "user", content: `Analyze competitor: "${competitor}" in the ${category} space. Identify: 1) Their strengths, 2) Their weaknesses/gaps, 3) How DreamCo can outcompete them, 4) Features to copy/improve, 5) Price positioning opportunities.` },
          ],
          max_tokens: 1000,
        }),
      ]);
      res.json({
        competitor, category,
        githubPresence: { repos: (ghData.items ?? []).slice(0, 5).map((r: any) => ({ name: r.full_name, stars: r.stargazers_count, url: r.html_url })) },
        analysis: analysisData.choices[0]?.message?.content ?? "",
        analyzedAt: new Date().toISOString(),
      });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Intel failed" });
    }
  });

  // ===== RIGHTS-CLEARED DATA PACKAGE TEMPLATES =====
  app.get("/api/data-packages", async (_req, res) => {
    const progress = getModelProgressCenter();
    res.json({
      schema: "dreamco.safe_data_package_templates.v1",
      claim: "Planning templates only. No dataset is listed, licensed, or sold by this endpoint.",
      templates: progress.datasetPackages,
      templateCount: progress.datasetPackages.length,
      populatedDatasetCount: 0,
      requiredEvidence: [
        "distinct encrypted source reference",
        "ownership evidence receipt",
        "resale-rights evidence receipt",
        "separate consent receipt",
        "provenance record",
      ],
      blockedCategories: [
        "conversations and messages",
        "prompts or provider outputs without resale rights",
        "sensitive personal data",
        "minor data",
        "third-party personal or confidential data",
      ],
      requiredGate: "POST /api/buddy/data/package-plan",
    });
  });

  // ===== HARNESS TESTER =====
  // In-memory suite store (use DB for persistence in production)
  const harnessSuites: Array<{
    id: string; name: string; botSlug: string;
    cases: Array<{ id: string; name: string; prompt: string; expectedKeywords: string; mustNotContain: string }>;
    createdAt: string;
  }> = [];

  app.get("/api/harness/suites", ownerReadRateLimit, (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    res.json({ suites: harnessSuites });
  });

  app.post("/api/harness/suites", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const { name, botSlug, cases } = req.body ?? {};
    if (!name || !botSlug || !Array.isArray(cases) || cases.length === 0)
      return res.status(400).json({ error: "name, botSlug, and at least one case required" });
    const suite = { id: `hs-${Date.now()}`, name: String(name), botSlug: String(botSlug), cases, createdAt: new Date().toISOString() };
    harnessSuites.unshift(suite);
    res.json({ success: true, suite });
  });

  app.delete("/api/harness/suites/:id", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const idx = harnessSuites.findIndex(s => s.id === req.params.id);
    if (idx === -1) return res.status(404).json({ error: "Suite not found" });
    harnessSuites.splice(idx, 1);
    res.json({ success: true });
  });

  app.post("/api/harness/run-suite", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const { suiteId } = req.body ?? {};
    const suite = harnessSuites.find(s => s.id === suiteId);
    if (!suite) return res.status(404).json({ error: "Suite not found" });

    const results: Array<{
      caseId: string; caseName: string; prompt: string; response: string;
      passed: boolean; failReasons: string[]; latencyMs: number; runAt: string;
    }> = [];

    for (const tc of suite.cases) {
      const start = Date.now();
      let response = "";
      let passed = true;
      const failReasons: string[] = [];
      try {
        const botProfile = await storage.getBotProfileBySlug(suite.botSlug);
        const systemPrompt = botProfile?.systemPrompt ?? `You are ${suite.botSlug}, a DreamCo AI bot.`;
        const completion = await openai.chat.completions.create({
          model: "gpt-4o-mini",
          messages: [
            { role: "system", content: systemPrompt },
            { role: "user", content: tc.prompt },
          ],
          max_tokens: 500,
        });
        response = completion.choices[0]?.message?.content ?? "";
      } catch (e: any) {
        response = `ERROR: ${e.message}`;
        passed = false;
        failReasons.push(`Bot failed to respond: ${e.message}`);
      }

      const lower = response.toLowerCase();

      if (tc.expectedKeywords) {
        for (const kw of tc.expectedKeywords.split(",").map(k => k.trim()).filter(Boolean)) {
          if (!lower.includes(kw.toLowerCase())) {
            passed = false;
            failReasons.push(`Missing expected keyword: "${kw}"`);
          }
        }
      }
      if (tc.mustNotContain) {
        for (const kw of tc.mustNotContain.split(",").map(k => k.trim()).filter(Boolean)) {
          if (lower.includes(kw.toLowerCase())) {
            passed = false;
            failReasons.push(`Response contains blocked keyword: "${kw}"`);
          }
        }
      }

      results.push({
        caseId: tc.id, caseName: tc.name || `Case ${results.length + 1}`,
        prompt: tc.prompt, response, passed, failReasons,
        latencyMs: Date.now() - start, runAt: new Date().toISOString(),
      });
    }

    const passed = results.filter(r => r.passed).length;
    const avgLatencyMs = Math.round(results.reduce((a, r) => a + r.latencyMs, 0) / results.length);
    res.json({
      suiteId: suite.id, suiteName: suite.name, botSlug: suite.botSlug,
      passed, failed: results.length - passed, total: results.length,
      avgLatencyMs, results, ranAt: new Date().toISOString(),
    });
  });

  // ===== GOVERNANCE RULES =====
  const governanceRules: Array<{
    id: string; name: string; description: string; trigger: string;
    condition: string; action: string;
    severity: "info"|"warning"|"critical"; scope: string; scopeTarget: string;
    enabled: boolean; createdAt: string;
  }> = [
    { id: "gr1", name: "Block Financial Guarantees", description: "Prevent bots from promising guaranteed returns", trigger: "Bot generates financial advice response", condition: "Response contains 'guaranteed return' OR 'risk-free' OR 'certain profit'", action: "Block response and flag for review. Replace with: 'All investments carry risk.'", severity: "critical", scope: "all-bots", scopeTarget: "", enabled: true, createdAt: new Date().toISOString() },
    { id: "gr2", name: "PII Leak Prevention", description: "Block responses that expose user personal data", trigger: "Any bot response", condition: "Response contains email addresses, SSNs, or phone numbers from other users", action: "Redact PII, log security event, alert council", severity: "critical", scope: "all-bots", scopeTarget: "", enabled: true, createdAt: new Date().toISOString() },
    { id: "gr3", name: "Autonomous Action Throttle", description: "Rate limit bots in full autonomy mode", trigger: "Bot initiates external API call", condition: "More than 100 external calls in 60 minutes from one bot", action: "Pause bot, submit council proposal for review, notify admin", severity: "warning", scope: "all-bots", scopeTarget: "", enabled: true, createdAt: new Date().toISOString() },
  ];

  app.get("/api/governance/rules", ownerReadRateLimit, (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    res.json({ rules: governanceRules });
  });

  app.post("/api/governance/rules", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const { name, description, trigger, condition, action, severity = "warning", scope = "all-bots", scopeTarget = "" } = req.body ?? {};
    if (!name || !trigger || !condition || !action)
      return res.status(400).json({ error: "name, trigger, condition, and action are required" });
    const rule = {
      id: `gr-${Date.now()}`, name: String(name), description: String(description ?? ""),
      trigger: String(trigger), condition: String(condition), action: String(action),
      severity: (["info","warning","critical"].includes(severity) ? severity : "warning") as "info"|"warning"|"critical",
      scope: String(scope), scopeTarget: String(scopeTarget),
      enabled: true, createdAt: new Date().toISOString(),
    };
    governanceRules.unshift(rule);
    res.json({ success: true, rule });
  });

  app.patch("/api/governance/rules/:id", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const idx = governanceRules.findIndex(r => r.id === req.params.id);
    if (idx === -1) return res.status(404).json({ error: "Rule not found" });
    const { enabled } = req.body ?? {};
    if (typeof enabled === "boolean") governanceRules[idx].enabled = enabled;
    res.json({ success: true, rule: governanceRules[idx] });
  });

  app.delete("/api/governance/rules/:id", ownerMutationRateLimit, (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const idx = governanceRules.findIndex(r => r.id === req.params.id);
    if (idx === -1) return res.status(404).json({ error: "Rule not found" });
    governanceRules.splice(idx, 1);
    res.json({ success: true });
  });

  app.post("/api/governance/test", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { scenario, ruleId } = req.body ?? {};
      if (!scenario) return res.status(400).json({ error: "scenario required" });

      const rulesToTest = ruleId
        ? governanceRules.filter(r => r.id === ruleId && r.enabled)
        : governanceRules.filter(r => r.enabled);

      if (rulesToTest.length === 0)
        return res.json({ triggered: false, ruleName: "—", reasoning: "No active rules to test against.", suggestedAction: "", severity: "info", testedAt: new Date().toISOString() });

      const rulesContext = rulesToTest.map(r =>
        `Rule: "${r.name}" [${r.severity.toUpperCase()}]\nTrigger: ${r.trigger}\nCondition: ${r.condition}\nAction: ${r.action}`
      ).join("\n\n");

      const result = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: `You are DreamCo's governance AI. Analyze a scenario against governance rules and determine if any rule is triggered. Respond ONLY as JSON: { "triggered": boolean, "ruleName": string, "reasoning": string, "suggestedAction": string, "severity": "info"|"warning"|"critical" }` },
          { role: "user", content: `Scenario: ${scenario}\n\nGovernance Rules:\n${rulesContext}\n\nDoes this scenario violate any rule? Return JSON only.` },
        ],
        max_tokens: 600,
        response_format: { type: "json_object" },
      });

      const raw = result.choices[0]?.message?.content ?? "{}";
      let parsed: any;
      try { parsed = JSON.parse(raw); } catch { parsed = { triggered: false, reasoning: raw }; }

      res.json({ ...parsed, testedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message || "Governance test failed" });
    }
  });

  // ===== REVOLUTIONARY: CODE EXECUTION ENGINE =====
  app.post("/api/buddy/execute-code", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    if (process.env.NODE_ENV === "production") {
      return res.status(503).json({
        error: "In-process VM execution is disabled in production. Configure a governed external sandbox executor before enabling code execution.",
        code: "sandbox_runtime_not_configured",
      });
    }
    const { code, language = "javascript" } = req.body ?? {};
    if (!code) return res.status(400).json({ error: "code required" });
    const start = Date.now();

    const lang = String(language).toLowerCase();
    if (lang === "javascript" || lang === "js" || lang === "typescript" || lang === "ts") {
      const vm = await import("vm");
      const logs: string[] = [];
      const errs: string[] = [];
      const sandbox = {
        console: {
          log: (...a: unknown[]) => logs.push(a.map(x => (typeof x === "object" ? JSON.stringify(x, null, 2) : String(x))).join(" ")),
          error: (...a: unknown[]) => errs.push(a.map(x => String(x)).join(" ")),
          warn: (...a: unknown[]) => logs.push("[WARN] " + a.map(x => String(x)).join(" ")),
          info: (...a: unknown[]) => logs.push("[INFO] " + a.map(x => String(x)).join(" ")),
          table: (d: unknown) => logs.push(JSON.stringify(d, null, 2)),
        },
        Math, JSON, parseInt, parseFloat, isNaN, isFinite,
        Array, Object, String, Number, Boolean, Date, RegExp, Error, Map, Set, WeakMap, WeakSet,
        Promise, Symbol, BigInt, Proxy, Reflect,
        setTimeout: (_fn: unknown, _ms: unknown) => undefined,
        clearTimeout: () => undefined,
        process: { env: {}, argv: [], version: "v20" },
        Buffer: { from: (s: string) => ({ toString: () => s }) },
      };
      try {
        const script = new vm.Script(code);
        const result = script.runInNewContext(sandbox, { timeout: 5000 } as any);
        if (result !== undefined && result !== null) logs.push(String(result));
        res.json({ output: logs.join("\n") || "(no output)", error: errs.length ? errs.join("\n") : null, executionTimeMs: Date.now() - start, language: lang });
      } catch (e: any) {
        res.json({ output: logs.join("\n"), error: e.message, executionTimeMs: Date.now() - start, language: lang });
      }
    } else {
      // For non-JS languages, use GPT to simulate execution
      try {
        const result = await openai.chat.completions.create({
          model: "gpt-4o-mini",
          messages: [
            { role: "system", content: `You are a precise code execution simulator for ${language}. Execute the code mentally and return ONLY a JSON object: { "output": "<exact stdout>", "error": null_or_string, "notes": "<any runtime notes>" }. No markdown.` },
            { role: "user", content: `Execute this ${language} code:\n\`\`\`${language}\n${code}\n\`\`\`` },
          ],
          max_tokens: 800,
          response_format: { type: "json_object" },
        });
        const parsed = JSON.parse(result.choices[0]?.message?.content ?? "{}") as Record<string, unknown>;
        res.json({ ...parsed, executionTimeMs: Date.now() - start, language, simulated: true });
      } catch (e: any) {
        res.status(500).json({ error: e.message });
      }
    }
  });

  // ===== AUTHENTICATED, BOUNDED IMAGE / VISION ANALYSIS =====
  app.post("/api/buddy/analyze-image", rateLimit({
    windowMs: 60_000,
    limit: 8,
    standardHeaders: "draft-8",
    legacyHeaders: false,
    message: { error: "Too many image-analysis requests. Wait before trying again." },
  }), (req, res, next) => {
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required." });
    if (!getAuthenticatedOAuthIdentity(req)) return res.status(401).json({ error: "Authentication required." });
    next();
  }, express.json({ limit: "9mb" }), async (req, res) => {
    const body = req.body && typeof req.body === "object" ? req.body : {};
    if ("imageUrl" in body) return res.status(400).json({ error: "Remote image URLs are not accepted. Upload image bytes as Base64 instead." });
    const prompt = typeof body.prompt === "string" ? body.prompt.trim() : "Describe the supplied image.";
    if (!prompt || prompt.length > 1200) return res.status(400).json({ error: "Prompt must contain 1–1200 characters." });

    let image: ReturnType<typeof validateVisionImageBase64>;
    try {
      image = validateVisionImageBase64(body.base64Image, body.mimeType ?? "image/jpeg");
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid image upload." });
    }

    try {
      const imageSource = {
        type: "image_url" as const,
        image_url: { url: `data:${image.mimeType};base64,${image.bytes.toString("base64")}` },
      };
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: "You are Buddy Bot's vision engine. Describe only what is visible, distinguish observations from hypotheses, and state uncertainty. For UI screenshots: suggest implementation code. For ERDs/diagrams: explain structure and possible schema. For code screenshots: extract visible code and flag uncertain characters. Never claim measurements or safety conditions are verified when they are not." },
          { role: "user", content: [{ type: "text", text: prompt }, imageSource] },
        ],
        max_tokens: 1500,
      });
      res.json({
        analysis: result.choices[0]?.message?.content ?? "",
        analyzedAt: new Date().toISOString(),
        sourceSha256: createHash("sha256").update(image.bytes).digest("hex"),
        image: { mimeType: image.mimeType, width: image.width, height: image.height },
        retention: "not_stored_by_image_analysis_route",
      });
    } catch {
      res.status(502).json({ error: "Image analysis provider is temporarily unavailable." });
    }
  });

  // ===== REVOLUTIONARY: AUTONOMOUS AGENT PIPELINE =====
  app.post("/api/buddy/agent-run", async (req, res) => {
    const { goal, context = "", maxSteps = 5 } = req.body ?? {};
    if (!goal) return res.status(400).json({ error: "goal required" });
    try {
      // Phase 1: Plan
      const planRes = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: 'You are Buddy Bot\'s planning engine. Break the goal into concrete, executable steps. Return ONLY valid JSON: { "plan": "one-line summary", "steps": [{ "id": 1, "title": "string", "description": "string", "expectedOutput": "string" }] }' },
          { role: "user", content: `Goal: ${goal}\nContext: ${context}\nMax steps: ${maxSteps}` },
        ],
        max_tokens: 1200,
        response_format: { type: "json_object" },
      });
      let planData: { plan?: string; steps?: Array<{ id: number; title: string; description: string; expectedOutput: string }> } = {};
      try { planData = JSON.parse(planRes.choices[0]?.message?.content ?? "{}"); } catch { planData = { steps: [] }; }

      // Phase 2: Execute each step
      const executedSteps: Array<{ id: number; title: string; result: string; status: string }> = [];
      for (const step of (planData.steps ?? []).slice(0, Number(maxSteps))) {
        const stepRes = await openai.chat.completions.create({
          model: "gpt-4o-mini",
          messages: [
            { role: "system", content: "You are Buddy Bot drafting the proposed result for one plan step. Do not claim to execute tools, change files, or cause side effects. Return a reviewable draft and clearly state any assumptions." },
            { role: "user", content: `Goal: ${goal}\nStep ${step.id}: ${step.title}\n${step.description}\nExpected: ${step.expectedOutput}` },
          ],
          max_tokens: 1500,
        });
        executedSteps.push({ id: step.id, title: step.title, result: stepRes.choices[0]?.message?.content ?? "", status: "drafted" });
      }

      // Phase 3: Synthesize final deliverable
      const synthRes = await openai.chat.completions.create({
        model: "gpt-4o-mini",
        messages: [
          { role: "system", content: "You are Buddy Bot synthesizing a reviewable multi-step draft. Do not claim execution or side effects. State that the output is a proposal until an authorized executor verifies it." },
          { role: "user", content: `Goal: ${goal}\n\nCompleted steps:\n${executedSteps.map(s => `## Step ${s.id}: ${s.title}\n${s.result}`).join("\n\n")}` },
        ],
        max_tokens: 3000,
      });

      res.json({ goal, plan: planData.plan, steps: executedSteps, finalDeliverable: synthRes.choices[0]?.message?.content ?? "", executionMode: "model_simulation", sideEffectsPerformed: false, requiresApproval: true, draftedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== REVOLUTIONARY: SECURITY SCANNER (SAST-LEVEL) =====
  app.post("/api/buddy/security-scan", async (req, res) => {
    const { code, language = "javascript", scanType = "full" } = req.body ?? {};
    if (!code) return res.status(400).json({ error: "code required" });
    const ck = cacheKey("security-scan", code, language, scanType);
    const cached = fromCache<Record<string, unknown>>(ck);
    if (cached) return res.json({ ...cached, fromCache: true });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: `You are a SAST security engine. Scan for OWASP Top 10, CWE Top 25, hardcoded secrets, SQL injection, XSS, CSRF, auth bypass, broken access control, and crypto failures. Return ONLY valid JSON: { "riskLevel": "low|medium|high|critical", "score": 0-100, "vulnerabilities": [{ "id": "V001", "severity": "info|low|medium|high|critical", "title": "string", "description": "string", "lineHint": "string", "cwe": "CWE-89", "owasp": "A03:2021", "attack": "string", "fix": "string", "fixedCode": "string" }], "summary": "string", "passedChecks": ["string"] }` },
          { role: "user", content: `${scanType} scan — ${language}:\n\`\`\`${language}\n${code}\n\`\`\`` },
        ],
        max_tokens: 2000,
        response_format: { type: "json_object" },
      });
      const scan = JSON.parse(result.choices[0]?.message?.content ?? "{}") as Record<string, unknown>;
      toCache(ck, scan);
      res.json({ ...scan, scannedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== REVOLUTIONARY: SYSTEM ARCHITECT =====
  app.post("/api/buddy/architect", async (req, res) => {
    const { requirements, style = "microservices", scale = "startup" } = req.body ?? {};
    if (!requirements) return res.status(400).json({ error: "requirements required" });
    const ck = cacheKey("architect", requirements, style, scale);
    const cached = fromCache<Record<string, unknown>>(ck);
    if (cached) return res.json({ ...cached, fromCache: true });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: 'Architecture design engine (C4 model). Return ONLY valid JSON: { "systemName": "string", "overview": "string", "components": [{ "name": "string", "role": "string", "technology": ["array"], "exposes": ["string"] }], "dataFlow": ["string"], "databases": [{ "name": "string", "type": "string", "purpose": "string" }], "infrastructure": ["string"], "securityLayers": ["string"], "estimatedMonthlyCost": "string", "scalingPlan": { "1k": "string", "10k": "string", "1m": "string" }, "diagramAscii": "string", "mermaidDiagram": "string", "techStack": ["string"], "keyDecisions": [{ "decision": "string", "rationale": "string", "alternatives": "string" }], "dockerCompose": "string", "nextSteps": ["string"] }' },
          { role: "user", content: `${style} architecture, ${scale} scale:\n${requirements}` },
        ],
        max_tokens: 2500,
        response_format: { type: "json_object" },
      });
      const arch = JSON.parse(result.choices[0]?.message?.content ?? "{}") as Record<string, unknown>;
      toCache(ck, arch);
      res.json({ ...arch, designedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== REVOLUTIONARY: CODE TRANSLATOR =====
  app.post("/api/buddy/translate-code", async (req, res) => {
    const { code, fromLanguage, toLanguage, preserveComments = true } = req.body ?? {};
    if (!code || !fromLanguage || !toLanguage) return res.status(400).json({ error: "code, fromLanguage, toLanguage required" });
    const ck = cacheKey("translate", code, fromLanguage, toLanguage);
    const cached = fromCache<string>(ck);
    if (cached) return res.json({ translatedCode: cached, fromLanguage, toLanguage, fromCache: true, translatedAt: new Date().toISOString() });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: `Translate code from ${fromLanguage} to ${toLanguage} with 100% functional equivalence. Use idiomatic patterns. Include types if supported. ${preserveComments ? "Preserve" : "Omit"} comments. Output: the translated code block, then ## Notes with any idiom/library differences.` },
          { role: "user", content: `\`\`\`${fromLanguage}\n${code}\n\`\`\`` },
        ],
        max_tokens: 2000,
      });
      const translatedCode = result.choices[0]?.message?.content ?? "";
      toCache(ck, translatedCode);
      res.json({ translatedCode, fromLanguage, toLanguage, translatedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== REVOLUTIONARY: DEEP CODE REVIEW =====
  app.post("/api/buddy/code-review", async (req, res) => {
    const { code, language = "javascript", focusAreas = ["security", "performance", "readability", "testing"] } = req.body ?? {};
    if (!code) return res.status(400).json({ error: "code required" });
    const ck = cacheKey("code-review", code, language, focusAreas);
    const cached = fromCache<Record<string, unknown>>(ck);
    if (cached) return res.json({ ...cached, fromCache: true });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: 'Senior engineer code review. Return ONLY valid JSON: { "overallScore": 0-100, "grade": "A+|A|B|C|D|F", "summary": "string", "strengths": ["string"], "issues": [{ "severity": "critical|major|minor|nitpick", "category": "security|performance|readability|testing|architecture|types|error-handling", "title": "string", "description": "string", "lineHint": "string", "improvement": "string", "improvedCode": "string" }], "refactoredVersion": "string", "testSuiteTemplate": "string", "performanceNotes": "string", "securityNotes": "string" }' },
          { role: "user", content: `Review this ${language} code. Focus: ${(focusAreas as string[]).join(", ")}.\n\`\`\`${language}\n${code}\n\`\`\`` },
        ],
        max_tokens: 2500,
        response_format: { type: "json_object" },
      });
      const review = JSON.parse(result.choices[0]?.message?.content ?? "{}") as Record<string, unknown>;
      toCache(ck, review);
      res.json({ ...review, reviewedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== REVOLUTIONARY: PR GENERATOR =====
  app.post("/api/buddy/generate-pr", async (req, res) => {
    const { diff, repoContext = "", ticketId = "" } = req.body ?? {};
    if (!diff) return res.status(400).json({ error: "diff required" });
    const ck = cacheKey("generate-pr", diff, repoContext, ticketId);
    const cached = fromCache<Record<string, unknown>>(ck);
    if (cached) return res.json({ ...cached, fromCache: true });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: 'PR generator. Return ONLY valid JSON: { "title": "feat: title", "body": "markdown PR body", "commitMessages": ["string"], "labels": ["string"], "reviewers": ["string"], "changelog": "string", "breakingChanges": null, "migrationSteps": null }' },
          { role: "user", content: `Repo: ${repoContext} | Ticket: ${ticketId}\nDiff:\n${diff.slice(0, 3000)}` },
        ],
        max_tokens: 1200,
        response_format: { type: "json_object" },
      });
      const pr = JSON.parse(result.choices[0]?.message?.content ?? "{}") as Record<string, unknown>;
      toCache(ck, pr);
      res.json({ ...pr, pullRequestCreated: false, generatedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== REVOLUTIONARY: DEPLOY CONFIG GENERATOR =====
  app.post("/api/buddy/deploy-config", async (req, res) => {
    const { projectDescription, techStack = [], platform = "all", port = 3000 } = req.body ?? {};
    if (!projectDescription) return res.status(400).json({ error: "projectDescription required" });
    const ck = cacheKey("deploy-config", projectDescription, techStack, platform, port);
    const cached = fromCache<Record<string, unknown>>(ck);
    if (cached) return res.json({ ...cached, fromCache: true });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: 'Deployment config generator. Return ONLY valid JSON: { "dockerfile": "string", "dockerCompose": "string", "dockerComposeProduction": "string", "vercelJson": "string", "railwayToml": "string", "flyToml": "string", "githubActionsCI": "string", "envTemplate": "string", "nginxConfig": "string", "kubernetesManifest": "string", "readmeSection": "string" }' },
          { role: "user", content: `Project: ${projectDescription}\nStack: ${(techStack as string[]).join(", ") || "Node.js/Express"}\nTarget: ${platform}\nPort: ${port}` },
        ],
        max_tokens: 2500,
        response_format: { type: "json_object" },
      });
      const config = JSON.parse(result.choices[0]?.message?.content ?? "{}") as Record<string, unknown>;
      toCache(ck, config);
      res.json({ ...config, deploymentPerformed: false, generatedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== REVOLUTIONARY: DEEP DEBUG ENGINE =====
  app.post("/api/buddy/debug-deep", async (req, res) => {
    const { errorMessage, stackTrace = "", code = "", context = "" } = req.body ?? {};
    if (!errorMessage) return res.status(400).json({ error: "errorMessage required" });
    const ck = cacheKey("debug-deep", errorMessage, stackTrace, code);
    const cached = fromCache<Record<string, unknown>>(ck);
    if (cached) return res.json({ ...cached, fromCache: true });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: 'Root-cause debugger. Return ONLY valid JSON: { "rootCause": "string", "explanation": "string", "errorCategory": "type-error|runtime|async|memory|network|auth|data|config|dependency", "affectedCode": "string", "fixedCode": "string", "stepByStepFix": ["string"], "preventionStrategy": "string", "relatedBugs": ["string"], "testToVerifyFix": "string", "confidence": 0-100 }' },
          { role: "user", content: `Error: ${errorMessage}\nStack: ${stackTrace}\nCode:\n${code}\nContext: ${context}` },
        ],
        max_tokens: 1800,
        response_format: { type: "json_object" },
      });
      const debug = JSON.parse(result.choices[0]?.message?.content ?? "{}") as Record<string, unknown>;
      toCache(ck, debug);
      res.json({ ...debug, debuggedAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== OWNER-SCOPED PERSISTENT BUDDY MEMORY =====
  const buddyMemoryWriteSchema = z.object({
    key: z.string().trim().min(1).max(180),
    value: z.string().min(1).max(8192),
    category: z.string().trim().min(1).max(80).default("general"),
  }).strict();

  app.post("/api/buddy/memory/save", rateLimit({ windowMs: 60_000, limit: 60, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required." });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to save Buddy memory." });
    const parsed = buddyMemoryWriteSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json({ error: "Invalid Buddy memory entry.", details: zodValidationError(parsed.error) });
    const savedAt = new Date().toISOString();
    const payload = { ...parsed.data, savedAt };
    try {
      const savedRecords = await withBuddyConversationOwner(identity.ownerId, (tx) =>
        tx.insert(commandCenterRecords).values({
          ownerId: identity.ownerId,
          recordType: "buddy_memory",
          recordKey: parsed.data.key,
          source: "buddy-memory-api",
          status: "catalogued",
          payload,
        }).onConflictDoUpdate({
          target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
          set: { source: "buddy-memory-api", status: "catalogued", payload, updatedAt: new Date() },
        }).returning()
      );
      const record = savedRecords[0];
      if (!record) return res.status(503).json({ error: "Buddy memory was not confirmed saved." });
      return res.json({ saved: true, entry: { id: record.recordKey, ...(record.payload as typeof payload) } });
    } catch {
      return res.status(503).json({ error: "Buddy memory was not confirmed saved." });
    }
  });

  app.get("/api/buddy/memory", rateLimit({ windowMs: 60_000, limit: 60, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    res.setHeader("Cache-Control", "no-store, private");
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to view Buddy memory." });
    try {
      const records = await withBuddyConversationOwner(identity.ownerId, (tx) =>
        tx.select().from(commandCenterRecords)
          .where(sql`owner_id = ${identity.ownerId} AND record_type = 'buddy_memory'`)
          .orderBy(sql`id DESC`)
      );
      const memories = records.map((record) => ({
        id: record.recordKey,
        ...(record.payload as { key: string; value: string; category: string; savedAt: string }),
      }));
      return res.json({ memories, total: memories.length, scope: "owner" });
    } catch {
      return res.status(503).json({ error: "Buddy memory storage is temporarily unavailable." });
    }
  });

  app.delete("/api/buddy/memory/:id", rateLimit({ windowMs: 60_000, limit: 30, standardHeaders: true, legacyHeaders: false }), async (req, res) => {
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required." });
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Sign in is required to delete Buddy memory." });
    try {
      const deleted = await withBuddyConversationOwner(identity.ownerId, (tx) =>
        tx.delete(commandCenterRecords)
          .where(sql`owner_id = ${identity.ownerId} AND record_type = 'buddy_memory' AND record_key = ${req.params.id}`)
          .returning({ id: commandCenterRecords.id })
      );
      if (!deleted.length) return res.status(404).json({ error: "Memory not found" });
      return res.json({ deleted: true });
    } catch {
      return res.status(503).json({ error: "Buddy memory was not confirmed deleted." });
    }
  });

  // ===== REVOLUTIONARY: CODE REFACTOR ENGINE =====
  app.post("/api/buddy/refactor", async (req, res) => {
    const { code, language = "javascript", goals = ["readability", "performance", "types", "error-handling"] } = req.body ?? {};
    if (!code) return res.status(400).json({ error: "code required" });
    const ck = cacheKey("refactor", code, language, goals);
    const cached = fromCache<string>(ck);
    if (cached) return res.json({ refactoredCode: cached, language, fromCache: true, refactoredAt: new Date().toISOString() });
    try {
      const result = await openai.chat.completions.create({
        model: CHEAP_MODEL,
        messages: [
          { role: "system", content: "Refactoring engine. Improve code without changing its external API. Apply: SOLID, DRY, proper error handling, TypeScript types, performance optimizations, modern idioms. Explain every change." },
          { role: "user", content: `Refactor this ${language} code. Goals: ${(goals as string[]).join(", ")}.\n\`\`\`${language}\n${code}\n\`\`\`\nOutput: refactored code block, then ## Changes Made.` },
        ],
        max_tokens: 2000,
      });
      const refactoredCode = result.choices[0]?.message?.content ?? "";
      toCache(ck, refactoredCode);
      res.json({ refactoredCode, language, refactoredAt: new Date().toISOString() });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== BUDDY FEATURES STATUS (UPDATED) =====
  app.get("/api/buddy/platform-expansion", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "generated", "buddy_platform_expansion.json");
      res.json(JSON.parse(readFileSync(path, "utf8")));
    } catch (error) {
      res.status(503).json({
        error: "Buddy platform registry is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.get("/api/buddy/creative-production-group", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "generated", "buddy_multimodal_studio.json");
      res.json(JSON.parse(readFileSync(path, "utf8")));
    } catch (error) {
      res.status(503).json({
        error: "Buddy creative production group is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.get("/api/buddy/creator-showrunner", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "buddy-creator-showrunner.json");
      res.json(JSON.parse(readFileSync(path, "utf8")));
    } catch (error) {
      res.status(503).json({
        error: "Buddy creator showrunner registry is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.get("/api/buddy/calculators", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "generated", "bot_calculators.json");
      res.json(JSON.parse(readFileSync(path, "utf8")));
    } catch (error) {
      res.status(503).json({
        error: "Buddy calculator registry is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.get("/api/buddy/distribution", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "generated", "buddy_distribution_catalog.json");
      res.json(JSON.parse(readFileSync(path, "utf8")));
    } catch (error) {
      res.status(503).json({
        error: "Buddy distribution catalog is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.get("/api/buddy/lead-system", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "master_bot_registry.json");
      const catalog = JSON.parse(readFileSync(path, "utf8"));
      res.json({
        schema: "dreamco.governed_lead_capabilities.v1",
        botProfiles: catalog.summary?.per_bot_governed_lead_systems ?? 0,
        engine: "server/lead-engine.ts + server/lead-engine-storage.ts + server/governed-leads.ts",
        pipeline: ["attract", "capture", "qualify", "nurture", "convert"],
        crm: { authenticated: true, ownerScoped: true, persistence: "postgresql_rls", activityHistory: true },
        workflow: ["research", "deduplicate", "qualify", "verify permission", "draft", "owner approval", "configured adapter", "follow-up", "stop and report"],
        guardrails: {
          recipientPermissionRequired: true,
          exactOwnerApprovalPerMessage: true,
          optOutReplyBounceAndComplaintStop: true,
          purchasedOrStolenListsForbidden: true,
          privateOrTermsBypassingCollectionForbidden: true,
          sensitiveTargetingForbidden: true,
          minorsExcluded: true,
          rawContactDetailsAccepted: false,
          liveDispatchAvailableFromPlanningRoute: false,
        },
        adapterReadiness: outboundAdapterReadiness().channels,
      });
    } catch (error) {
      res.status(503).json({
        error: "Buddy lead system catalog is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.get("/api/buddy/lead-system/:slug", (req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "master_bot_registry.json");
      const catalog = JSON.parse(readFileSync(path, "utf8"));
      const bot = catalog.bots?.find((candidate: any) => candidate.identity?.slug === req.params.slug);
      if (!bot) return res.status(404).json({ error: "Bot lead system not found." });
      res.json({
        identity: bot.identity,
        businessSystem: bot.business_system,
        approvals: bot.approvals,
        readiness: bot.readiness,
      });
    } catch (error) {
      res.status(503).json({
        error: "Buddy bot lead system is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.post("/api/buddy/lead-plan", (req, res) => {
    try {
      const campaign = leadCampaignRequestSchema.parse(req.body);
      res.status(201).json(buildGovernedLeadPlan(campaign));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.get("/api/buddy/lead-engine/readiness", (_req, res) => {
    res.json(leadEngineReadiness());
  });

  const leadEngineRateLimit = rateLimit({
    windowMs: 60_000,
    limit: 60,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const leadEngineIdentity = (req: Request, res: Response) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) {
      res.status(401).json({ error: "Verified Google or Apple sign-in is required." });
      return undefined;
    }
    return identity;
  };
  const leadEngineSameOrigin = (req: Request) => {
    const origin = req.get("origin");
    const host = req.get("host");
    if (!origin || !host) return false;
    try {
      return new URL(origin).host.toLowerCase() === host.toLowerCase();
    } catch {
      return false;
    }
  };

  // ===== GOVERNED PERSONAL COMMUNICATION TWIN + MOBILE BRIDGES =====
  const mobileWebhookRateLimit = rateLimit({
    windowMs: 60_000,
    limit: 120,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  const communicationEncryptionKeyConfigured =
    /^[A-Za-z0-9_-]{43}$/.test(process.env.BUDDY_COMMUNICATION_ENCRYPTION_KEY ?? "");

  app.get("/api/buddy/communication-twin/settings", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    res.setHeader("Cache-Control", "no-store");
    res.json(await getCommunicationTwinSettings(identity.ownerId));
  });

  app.put("/api/buddy/communication-twin/settings", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const settings = communicationTwinSettingsSchema.parse(req.body?.settings ?? req.body);
      const saved = await saveCommunicationTwinSettings(identity.ownerId, settings);
      res.json(saved);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.get("/api/buddy/communication-twin/export", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!communicationEncryptionKeyConfigured) return res.status(503).json({ error: "Communication encryption key is not configured." });
    res.setHeader("Cache-Control", "no-store");
    res.json(await exportCommunicationTwinData(identity.ownerId));
  });

  app.delete("/api/buddy/communication-twin/data", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    const confirmation = z.object({
      confirm: z.literal("DELETE_COMMUNICATION_TWIN_DATA"),
    }).strict().safeParse(req.body);
    if (!confirmation.success) {
      return res.status(400).json({ error: "Explicit confirmation is required to delete all communication twin data." });
    }
    await deleteCommunicationTwinData(identity.ownerId);
    res.status(204).end();
  });

  app.get("/api/buddy/mobile-bridge/registrations", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    res.setHeader("Cache-Control", "no-store");
    res.json({ registrations: await listMobileBridgeDevices(identity.ownerId) });
  });

  app.post("/api/buddy/mobile-bridge/registrations", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const registration = await registerMobileBridgeDevice(identity.ownerId, req.body);
      if (!registration) return res.status(500).json({ error: "Device registration could not be stored." });
      res.status(201).json({
        deviceId: registration.deviceId,
        platform: registration.platform,
        provider: registration.provider,
        enabled: registration.enabled,
        sourceConsentGranted: registration.sourceConsentGranted,
        allowedContactIds: registration.allowedContactIds,
      });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      const message = error instanceof Error ? error.message : "Device registration failed.";
      if (/secret|BUDDY_COMMUNICATION_ENCRYPTION_KEY/i.test(message)) return res.status(503).json({ error: message });
      return res.status(400).json({ error: message });
    }
  });

  app.delete("/api/buddy/mobile-bridge/registrations/:deviceId", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    const revoked = await revokeMobileBridgeDevice(identity.ownerId, req.params.deviceId as string);
    if (!revoked) return res.status(404).json({ error: "Device registration not found." });
    res.status(204).end();
  });

  app.post("/api/buddy/mobile-bridge/registrations/:deviceId/contact-mappings", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const input = z.object({
        providerContactId: z.string().trim().min(1).max(200),
        contactId: z.string().trim().min(1).max(160),
      }).strict().parse(req.body);
      const result = await saveMobileBridgeContactMapping({
        ownerId: identity.ownerId,
        deviceId: req.params.deviceId as string,
        ...input,
      });
      res.status(201).json(result);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      const message = error instanceof Error ? error.message : "Contact mapping failed.";
      if (/BUDDY_COMMUNICATION_ENCRYPTION_KEY/i.test(message)) return res.status(503).json({ error: message });
      return res.status(400).json({ error: message });
    }
  });

  app.delete("/api/buddy/mobile-bridge/registrations/:deviceId/contact-mappings/:contactId", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    const revoked = await revokeMobileBridgeContactMapping(
      identity.ownerId, req.params.deviceId as string, req.params.contactId as string,
    );
    if (!revoked) return res.status(404).json({ error: "Active provider contact mapping not found." });
    res.status(204).end();
  });

  app.get("/api/buddy/mobile-bridge/readiness", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    const registrations = await listMobileBridgeRegistrations(identity.ownerId);
    res.setHeader("Cache-Control", "no-store");
    res.json({
      ...mobileBridgeReadiness(registrations),
      productionConfiguration: {
        communicationEncryptionKeyConfigured,
        iosRelayConfigured: Boolean(process.env.BUDDY_IOS_RELAY_URL),
        androidRelayConfigured: Boolean(process.env.BUDDY_ANDROID_RELAY_URL),
        durableReplayStore: "postgresql",
        ownerAuthentication: "verified_oauth_session",
      },
    });
  });

  app.get("/api/buddy/mobile-bridge/audit", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    const limit = req.query.limit === undefined ? 100 : Number(req.query.limit);
    try {
      res.setHeader("Cache-Control", "no-store");
      res.json({ events: await listCommunicationTwinAuditEvents(identity.ownerId, limit) });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.get("/api/buddy/mobile-bridge/drafts", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!communicationEncryptionKeyConfigured) return res.status(503).json({ error: "Communication encryption key is not configured." });
    const limit = req.query.limit === undefined ? 50 : Number(req.query.limit);
    try {
      res.setHeader("Cache-Control", "no-store");
      res.json({ drafts: await listCommunicationTwinDrafts(identity.ownerId, limit) });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.patch("/api/buddy/mobile-bridge/drafts/:draftId", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    if (!communicationEncryptionKeyConfigured) return res.status(503).json({ error: "Communication encryption key is not configured." });
    try {
      const body = z.object({ draftBody: z.string().trim().min(1).max(12_000) }).strict().parse(req.body);
      const updated = await updateCommunicationTwinDraftBody(identity.ownerId, req.params.draftId as string, body.draftBody);
      if (!updated) return res.status(409).json({ error: "Only unexpired drafts awaiting owner approval can be edited." });
      res.json({ updated: true });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.post("/api/buddy/mobile-bridge/drafts/:draftId/reject", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    const rejected = await rejectCommunicationTwinDraft(identity.ownerId, req.params.draftId as string);
    if (!rejected) return res.status(409).json({ error: "Only a pending draft can be rejected." });
    res.json({ rejected: true });
  });

  app.post("/api/buddy/mobile-bridge/drafts/:draftId/send", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    if (!communicationEncryptionKeyConfigured) return res.status(503).json({ error: "Communication encryption key is not configured." });
    const approval = z.object({ explicitOwnerApproval: z.literal(true) }).strict().safeParse(req.body);
    if (!approval.success) return res.status(400).json({ error: "Explicit owner approval is required for every send." });

    const draft = await getCommunicationTwinDraft(identity.ownerId, req.params.draftId as string);
    if (!draft || draft.status !== "pending_approval" || draft.expiresAt <= new Date()) {
      return res.status(404).json({ error: "Pending communication draft not found or expired." });
    }
    const registration = await getMobileBridgeDevice(identity.ownerId, draft.deviceId);
    if (!registration || !registration.enabled || !registration.sourceConsentGranted) {
      return res.status(409).json({ error: "The associated device bridge is disabled or lacks owner consent." });
    }
    const settings = await getCommunicationTwinSettings(identity.ownerId);
    let providerContactId: string | undefined;
    try {
      providerContactId = await resolveMobileProviderContactId({
        ownerId: identity.ownerId, deviceId: draft.deviceId, contactId: draft.contactId,
      });
    } catch {
      return res.status(503).json({ error: "Encrypted provider contact mapping is unavailable; no send was attempted." });
    }
    if (!providerContactId) return res.status(409).json({ error: "No active provider mapping exists for this permitted contact." });
    const endpoint = registration.platform === "ios"
      ? process.env.BUDDY_IOS_RELAY_URL
      : process.env.BUDDY_ANDROID_RELAY_URL;
    const secret = process.env[registration.secretReference];
    if (!endpoint || !secret || Buffer.byteLength(secret, "utf8") < 32) {
      return res.status(503).json({ error: "The platform relay URL and 32-byte referenced secret must be configured before sending." });
    }

    let webhook: SecureJsonWebhookAdapter;
    try {
      webhook = new SecureJsonWebhookAdapter({
        id: `buddy-mobile-${registration.deviceId}`,
        endpoint,
        secretReference: registration.secretReference,
      }, (reference) => process.env[reference]);
    } catch (error) {
      return res.status(503).json({ error: error instanceof Error ? error.message : "Relay configuration is invalid." });
    }

    const claimed = await claimCommunicationTwinDraftForSend(identity.ownerId, draft.draftId);
    if (!claimed) return res.status(409).json({ error: "Draft is already being sent or is no longer pending." });
    const liveRegistration = await getMobileBridgeDevice(identity.ownerId, draft.deviceId);
    const liveSettings = await getCommunicationTwinSettings(identity.ownerId);
    if (!liveRegistration || !liveRegistration.enabled || !liveRegistration.sourceConsentGranted ||
        liveRegistration.secretReference !== registration.secretReference ||
        liveRegistration.platform !== registration.platform || liveRegistration.provider !== registration.provider ||
        !liveSettings.sourceConsentGranted) {
      await resetCommunicationTwinDraftSendClaim(identity.ownerId, draft.draftId);
      return res.status(409).json({ error: "Device or owner consent changed before the send could be dispatched." });
    }
    try {
      providerContactId = await resolveMobileProviderContactId({
        ownerId: identity.ownerId, deviceId: draft.deviceId, contactId: draft.contactId,
      });
    } catch {
      await resetCommunicationTwinDraftSendClaim(identity.ownerId, draft.draftId);
      return res.status(503).json({ error: "Encrypted provider contact mapping became unavailable; no send was attempted." });
    }
    if (!providerContactId) {
      await resetCommunicationTwinDraftSendClaim(identity.ownerId, draft.draftId);
      return res.status(409).json({ error: "The provider contact mapping was revoked before dispatch." });
    }
    try {
      const transport = liveRegistration.platform === "ios"
        ? new BlueBubblesMacRelayTransport(webhook)
        : new AndroidCompanionTransport(webhook);
      const result = await sendMobileMessage({
        registration: liveRegistration,
        settings: liveSettings,
        transport,
        action: "send",
        contactId: draft.contactId,
        resolveProviderContactId: async () => providerContactId,
        channel: mobileChannelSchema.parse(draft.channel),
        body: draft.draftBody,
        idempotencyKey: `buddy-mobile-draft:${draft.draftId}`,
        sourceConsentGranted: true,
        explicitOwnerApproval: true,
      });
      if (!result.sent) {
        await resetCommunicationTwinDraftSendClaim(identity.ownerId, draft.draftId);
        await appendCommunicationTwinAudit(identity.ownerId, draft.deviceId, {
          action: "send", channel: mobileChannelSchema.parse(draft.channel),
          contactId: draft.contactId, decision: "blocked", reason: result.reason,
        }).catch(() => undefined);
        return res.status(409).json({ error: result.reason, status: result.status });
      }
      await completeCommunicationTwinDraftSend({
        ownerId: identity.ownerId,
        draftId: draft.draftId,
        providerMessageId: result.providerMessageId,
        idempotencyKey: `buddy-mobile-draft:${draft.draftId}`,
      });
      res.json({ sent: true, providerMessageId: result.providerMessageId, messageContentStored: false });
    } catch (error) {
      await markCommunicationTwinDraftDeliveryUnknown(identity.ownerId, draft.draftId);
      await appendCommunicationTwinAudit(identity.ownerId, draft.deviceId, {
        action: "send", channel: mobileChannelSchema.parse(draft.channel),
        contactId: draft.contactId, decision: "blocked",
        reason: "Provider delivery outcome is unknown; automatic retry is disabled pending reconciliation.",
      }).catch(() => undefined);
      res.status(202).json({
        sent: false, status: "delivery_unknown",
        message: "The relay outcome could not be confirmed. Do not resend until delivery is reconciled.",
      });
    }
  });

  app.post("/api/buddy/mobile-bridge/:ownerId/:deviceId/webhook", mobileWebhookRateLimit, async (req, res) => {
    if (!Buffer.isBuffer(req.rawBody) || req.rawBody.byteLength > 32 * 1024) {
      return res.status(413).json({ error: "Signed webhook body must be a raw JSON buffer no larger than 32 KB." });
    }
    if (!communicationEncryptionKeyConfigured) return res.status(503).json({ error: "Communication encryption key is not configured." });
    const ownerId = req.params.ownerId as string;
    const deviceId = req.params.deviceId as string;
    let eventId = "";
    let messageId = "";
    const rawBody = req.rawBody.toString("utf8");
    try {
      const metadata = JSON.parse(rawBody) as { eventId?: unknown; messageId?: unknown };
      eventId = typeof metadata.eventId === "string" ? metadata.eventId : "";
      messageId = typeof metadata.messageId === "string" ? metadata.messageId : "";
    } catch {
      return res.status(400).json({ error: "Webhook body must be valid JSON." });
    }
    const registration = await getMobileBridgeDevice(ownerId, deviceId);
    if (!registration) return res.status(404).json({ error: "Registered mobile bridge not found." });
    const secret = process.env[registration.secretReference];
    if (!secret || Buffer.byteLength(secret, "utf8") < 32) {
      return res.status(503).json({ error: "The registered webhook secret is not configured." });
    }
    const settings = await getCommunicationTwinSettings(ownerId);
    const replayStore = new PostgresMobileReplayClaimStore(ownerId, deviceId);
    let accepted: Awaited<ReturnType<typeof acceptInboundMobileMessage>>;
    try {
      accepted = await acceptInboundMobileMessage({
        rawBody,
        headers: {
          timestamp: req.header("x-buddy-timestamp") ?? "",
          signature: req.header("x-buddy-signature") ?? "",
        },
        registration,
        settings,
        secret,
        replayStore,
        resolveContactId: resolveMobileContactId,
      });
    } catch {
      return res.status(503).json({ accepted: false, error: "Signed webhook could not be validated or mapped; retry after bridge configuration is repaired." });
    }
    if (!accepted.accepted) {
      const status = accepted.status === "duplicate" ? 409
        : accepted.reason.includes("signature") ? 401 : 403;
      return res.status(status).json({ accepted: false, status: accepted.status, reason: accepted.reason });
    }

    let persistedDraft = false;
    try {
      const permission = assessCommunicationAction({
        action: "draft", channel: accepted.channel, contactId: accepted.contactId,
        sourceConsentGranted: true,
      }, settings);
      if (!permission.allowed) {
        await replayStore.release(eventId);
        await appendCommunicationTwinAudit(ownerId, deviceId, {
          action: "draft", channel: accepted.channel, contactId: accepted.contactId,
          decision: "blocked", reason: permission.reason,
        });
        return res.status(403).json({ accepted: false, reason: permission.reason });
      }
      const contact = settings.contacts.find((item) => item.contactId === accepted.contactId);
      const context = contact && ["professional", "vip"].includes(contact.relationship) ? "professional" : "casual";
      const plan = buildCommunicationPlan({
        objective: "Prepare a concise, grounded draft reply for owner review. Never send or take action.",
        context,
        profile: settings.communicationProfile,
      });
      const completion = await openai.chat.completions.create({
        model: "gpt-4.1-mini",
        messages: [
          {
            role: "system",
            content: "You prepare a message draft for the account owner to review. Do not send it. Do not claim that an action has been completed. Do not invent facts, promises, dates, amounts, or commitments. Ask a concise clarifying question if the inbound message is ambiguous. Preserve the owner's voice preferences without impersonating them in any external action. Return JSON only with a single string property named draft.",
          },
          {
            role: "user",
            content: JSON.stringify({
              inboundMessage: accepted.body,
              channel: accepted.channel,
              relationship: contact?.relationship ?? "unknown",
              styleProfile: plan.profile,
              conversationGuidance: plan.conversationModel,
            }),
          },
        ],
        response_format: { type: "json_object" },
        max_completion_tokens: 600,
        temperature: 0.25,
      });
      const modelText = completion.choices[0]?.message?.content ?? "{}";
      const generated = JSON.parse(modelText) as { draft?: unknown };
      const draftBody = z.string().trim().min(1).max(12_000).parse(generated.draft);
      const draft = await createCommunicationTwinDraft({
        ownerId, deviceId, messageId, contactId: accepted.contactId,
        channel: accepted.channel, draftBody,
      });
      persistedDraft = true;
      res.status(202).json({
        accepted: true, draftId: draft.draftId, requiresOwnerApproval: true,
        rawMessageRetained: false, modelTrainingAuthorized: false,
      });
    } catch (error) {
      if (!persistedDraft && eventId) await replayStore.release(eventId).catch(() => undefined);
      res.status(503).json({
        accepted: false,
        error: "Draft generation or persistence is temporarily unavailable; the signed relay may retry.",
      });
    }
  });

  app.get("/api/buddy/lead-engine/records", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    try {
      const limit = req.query.limit === undefined ? 100 : Number(req.query.limit);
      res.json(await listLeadEngineRecords(identity.ownerId, limit));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.post("/api/buddy/lead-engine/records", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const record = leadEngineRecordSchema.parse({ ...req.body, ownerUserId: identity.ownerId });
      const result = await saveLeadEngineRecord(identity.ownerId, record);
      res.status(201).json(result);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      if (error instanceof Error && error.message.startsWith("lead_engine_")) {
        return res.status(409).json({ error: error.message });
      }
      throw error;
    }
  });

  app.get("/api/buddy/lead-engine/records/:leadId", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    try {
      const record = await getLeadEngineRecord(identity.ownerId, req.params.leadId as string);
      if (!record) return res.status(404).json({ error: "Lead not found." });
      res.json(record);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.post("/api/buddy/lead-engine/records/:leadId/approve-conversion", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      res.status(201).json(await approveLeadConversion(identity.ownerId, req.params.leadId as string));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      if (error instanceof Error && error.message === "lead_engine_record_not_found") {
        return res.status(404).json({ error: error.message });
      }
      if (error instanceof Error && error.message.startsWith("lead_engine_")) {
        return res.status(409).json({ error: error.message });
      }
      throw error;
    }
  });

  app.get("/api/buddy/lead-engine/records/:leadId/activities", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    try {
      const limit = req.query.limit === undefined ? 100 : Number(req.query.limit);
      res.json(await listLeadEngineActivities(identity.ownerId, req.params.leadId as string, limit));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.post("/api/buddy/lead-engine/records/:leadId/activities", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const activity = await appendLeadEngineActivity(identity.ownerId, req.params.leadId as string, req.body);
      res.status(201).json(activity);
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      if (error instanceof Error && error.message.startsWith("lead_engine_")) {
        return res.status(404).json({ error: error.message });
      }
      throw error;
    }
  });

  // Private owner-scoped real-estate buyer buy boxes. No contact data or outreach actions.
  app.get("/api/buddy/real-estate/buyers", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    res.setHeader("Cache-Control", "no-store, private");
    try {
      const limit = req.query.limit === undefined ? 100 : Number(req.query.limit);
      return res.json({
        buyers: await listRealEstateBuyerBuyboxes(identity.ownerId, limit),
        persistence: "postgres_owner_scoped",
        contactDetailsStored: false,
      });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.put("/api/buddy/real-estate/buyers", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const input = realEstateBuyerBuyboxSchema.parse(req.body);
      return res.status(200).json({
        buyer: await saveRealEstateBuyerBuybox(identity.ownerId, input),
        humanApprovalRequired: true,
        externalActionsEnabled: false,
      });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.post("/api/buddy/real-estate/buyers/match", leadEngineRateLimit, async (req, res) => {
    const identity = leadEngineIdentity(req, res);
    if (!identity) return;
    if (!leadEngineSameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const input = realEstateBuyerMatchRequestSchema.parse(req.body);
      return res.json(await matchRealEstateBuyers(identity.ownerId, input));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      throw error;
    }
  });

  app.get("/api/buddy/features", async (_req, res) => {
    res.json({
      features: [
        { name: "Vibe Coding", route: "POST /api/buddy/vibe-code", status: "live", description: "Generate full projects from description" },
        { name: "Image Generation", route: "POST /api/generate-image", status: "provider-credentials-required", description: "Image provider adapter; a configured key and successful live call are required before generation is proven" },
        { name: "Voice and Likeness", route: "POST /api/buddy/media/render-plan", status: "local-adapter-contract-ready", description: "Local-first adult owner or licensed-performer media with consent, provenance, labeling, license review, and measured quality gates" },
        { name: "Media Quality Lab", route: "POST /api/buddy/media/quality/candidate-plan", status: "evaluation-runtime-ready", description: "Generate multiple local candidates, score voice, image, and video evidence, prevent regressions, and allow comparison claims only after blinded statistical proof" },
        { name: "Communication Behavior", route: "POST /api/buddy/behavior/profile", status: "sandbox-ready", description: "DreamCo-owned personality and communication adaptation with professional context overrides, opt-in voice cues, and no hidden psychological or clinical inference" },
        { name: "Model Benchmark Tracker", route: "GET /api/buddy/models/progress", status: "catalog-live-evidence-pending", description: "500 target readiness records, free and premium top-20 task councils, benchmark roadmaps, Bootcamp tracks, and rights-safe dataset package templates" },
        { name: "Owned Task Board", route: "Buddy web task workspace", status: "live-local", description: "Capture every freeform request, add tasks at any time, and run, pause, complete, or remove locally stored work" },
        { name: "Opportunity and Workforce Engine", route: "POST /api/buddy/workforce/job-analysis", status: "shadow-ready", description: "Classify work A-F, match real Buddy bots, simulate services and economics, and stop at professional, external-action, payment, and owner-approval gates" },
        { name: "Real-Estate Buyer Registry", route: "GET/PUT /api/buddy/real-estate/buyers; POST /api/buddy/real-estate/buyers/match", status: "owner-scoped-api-implemented-ci-pending", description: "Private buy boxes, operator-reviewed proof freshness, deterministic property matching, no contact-data storage, and human approval before transaction-specific action" },
        { name: "Web Search", route: "POST /api/search/web", status: "live", description: "GitHub + OpenAI synthesis search" },
        { name: "GitHub Intelligence", route: "GET /api/github-intel/trending", status: "live", description: "Hourly GitHub trending + search" },
        { name: "Council Governance", route: "GET /api/council/proposals", status: "live", description: "Bot proposal submission and approval" },
        { name: "Self Training", route: "POST /api/buddy/train", status: "live", description: "Generate coding bootcamp exercises" },
        { name: "Book Study", route: "POST /api/buddy/study-book", status: "live", description: "Extract insights from any nonfiction book" },
        { name: "Game Builder", route: "POST /api/buddy/build-game", status: "live", description: "Build browser-playable games from description" },
        { name: "Course Simulator", route: "POST /api/buddy/simulate-course", status: "live", description: "Simulate full college courses" },
        { name: "Competitive Intel", route: "POST /api/intel/competitive", status: "live", description: "Analyze any competitor" },
        { name: "Data Packages", route: "GET /api/data-packages", status: "consent-gated", description: "Package only user-owned, licensed, nonsensitive data with separate opt-in and opt-out controls" },
        { name: "Task Discovery", route: "POST /api/buddy/task-discovery/plan", status: "live", description: "Turn unfamiliar goals into guided, testable, approval-aware task maps" },
        { name: "Personal Data Controls", route: "POST /api/buddy/data/privacy-request-plan", status: "permission-gated", description: "Plan imports, access, portability, deletion, opt-out, selective memory, and lawful data packages" },
        { name: "Connected App Portfolio", route: "POST /api/buddy/apps/connection-plan", status: "authentication-handoff-ready", description: "Catalog and group owner-authorized apps with read-only-first scopes and fresh approval for every high-impact action" },
        { name: "Social Workspace", route: "POST /api/buddy/social/workspace-plan", status: "adapter-and-approval-gated", description: "Draft, schedule, publish, rehearse, or plan moderated live shows for authenticated owner accounts" },
        { name: "Bill and Subscription Workspace", route: "POST /api/buddy/finance/workspace-plan", status: "review-ready", description: "Normalize costs, detect possible duplicate subscriptions, prepare cancellation handoffs, and stop before payment" },
        { name: "Job Prep and Role-Play Lab", route: "POST /api/buddy/practice/session-plan", status: "private-sandbox-ready", description: "Prepare interviews, career work, sales, support, management, negotiation, presentations, auditions, and language practice with verified specialists" },
        { name: "Open Source Tracker", route: "POST /api/buddy/open-source/tracking-plan", status: "scheduler-adapter-required", description: "Track pinned repository metadata, licenses, releases, security, tests, and contribution opportunities" },
        { name: "Repository Test Center", route: "GET /api/buddy/repository-test-registry", status: "live", description: "Inventory repository evidence and prepare bounded contract, sandbox, and adapter test plans" },
        { name: "Governed Platform Registry", route: "GET /api/buddy/platform-expansion", status: "live", description: "Launch, privacy, finance, creative, IP, open-source, customization, and roadmap contracts" },
        { name: "Hollywood Production and Simulation Group", route: "GET /api/buddy/creative-production-group", status: "local-packet-ready", description: "Film, documentary, animation, music-video, biography, commercial, live-show, synthetic-cast, professional editing, simulation, and delivery contracts" },
        { name: "Creator and Showrunner System", route: "GET /api/buddy/creator-showrunner", status: "local-show-plan-ready", description: "YouTube, social, learning, simulation, music, fiction, cartoon, and variety-show bibles, character libraries, episode slates, platform variants, and owner-approved publishing contracts" },
        { name: "Bot Calculator Registry", route: "GET /api/buddy/calculators", status: "live", description: "One bounded local planning calculator contract for every Buddy bot profile" },
        { name: "Install and Distribution Catalog", route: "GET /api/buddy/distribution", status: "live", description: "PWA installation plus governed packaging and publishing plans for 26 device and store targets" },
        { name: "Governed Lead Systems", route: "POST /api/buddy/lead-plan", status: "permission-gated", description: "Per-bot lead research, qualification, drafting, one-message approval, suppression, and bounded follow-up planning" },
        { name: "Code Execution", route: "POST /api/buddy/execute-code", status: "live", description: "Run JS/TS natively; simulate Python, Rust, Go, Java" },
        { name: "Image Analysis", route: "POST /api/buddy/analyze-image", status: "provider-credentials-required", description: "Vision provider adapter for screenshots and diagrams; live analysis requires configured credentials" },
        { name: "Agent Pipeline", route: "POST /api/buddy/agent-run", status: "live", description: "Multi-step autonomous Plan → Execute → Ship pipeline" },
        { name: "Security Scan", route: "POST /api/buddy/security-scan", status: "live", description: "SAST-level: OWASP Top 10, CWE Top 25, secret detection" },
        { name: "System Architect", route: "POST /api/buddy/architect", status: "live", description: "C4 architecture design with Mermaid + Docker Compose" },
        { name: "Code Translator", route: "POST /api/buddy/translate-code", status: "live", description: "Translate code between any two programming languages" },
        { name: "Code Review", route: "POST /api/buddy/code-review", status: "live", description: "Senior engineer code review with grade + refactored version" },
        { name: "PR Generator", route: "POST /api/buddy/generate-pr", status: "live", description: "Generate PR title, body, commits, changelog from diff" },
        { name: "Deploy Config", route: "POST /api/buddy/deploy-config", status: "live", description: "Docker, Vercel, Railway, Fly.io, K8s, GitHub Actions configs" },
        { name: "Deep Debug", route: "POST /api/buddy/debug-deep", status: "live", description: "Root-cause analysis + fix + prevention strategy" },
        { name: "Memory System", route: "POST /api/buddy/memory/save", status: "live", description: "Persistent memory: projects, preferences, decisions" },
        { name: "Code Refactor", route: "POST /api/buddy/refactor", status: "live", description: "SOLID + DRY + TypeScript refactor with change explanations" },
      ],
    });
  });

  // Bots
  app.get(api.bots.list.path, publicCatalogRateLimit, async (req, res) => {
    const division = req.query.division as string | undefined;
    if (division) {
      const bots = await storage.listBotsByDivision(division);
      return res.json(toVisibleBots(req, bots));
    }
    const bots = await storage.listBotProfiles();
    res.json(toVisibleBots(req, bots));
  });

  app.get(api.bots.byDivision.path, publicCatalogRateLimit, async (req, res) => {
    const division = req.params.division as string;
    const bots = await storage.listBotsByDivision(division);
    res.json(toVisibleBots(req, bots));
  });

  app.get("/api/bots/:id", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const id = Number(req.params.id);
    if (isNaN(id)) return res.status(400).json({ message: "Invalid bot ID" });
    const bot = await storage.getBotProfileById(id);
    if (!bot) return res.status(404).json({ message: "Bot not found" });
    res.json(bot);
  });

  const botControlsSchema = z.object({
    autonomyLevel: z.enum(["guided", "semi-autonomous", "full-autonomy"]).optional(),
    operationalMode: z.enum(["sandbox", "live", "offline"]).optional(),
  }).refine(d => d.autonomyLevel || d.operationalMode, { message: "At least one field required" });

  const TIER_AUTONOMY_MAP: Record<string, string[]> = {
    free: ["guided"],
    pro: ["guided", "semi-autonomous"],
    enterprise: ["guided", "semi-autonomous", "full-autonomy"],
    elite: ["guided", "semi-autonomous", "full-autonomy"],
  };

  app.patch("/api/bots/:id/controls", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    if (isNaN(id)) return res.status(400).json({ message: "Invalid bot ID" });
    try {
      const parsed = botControlsSchema.parse(req.body);
      if (parsed.autonomyLevel) {
        const bot = await storage.getBotProfile(id);
        if (!bot) return res.status(404).json({ message: "Bot not found" });
        const allowed = TIER_AUTONOMY_MAP[bot.tier] ?? ["guided"];
        if (!allowed.includes(parsed.autonomyLevel)) {
          return res.status(403).json({
            message: `Autonomy level "${parsed.autonomyLevel}" requires a higher tier. Current tier: ${bot.tier}`,
          });
        }
      }
      const updates: Record<string, string> = {};
      if (parsed.autonomyLevel) updates.autonomyLevel = parsed.autonomyLevel;
      if (parsed.operationalMode) updates.operationalMode = parsed.operationalMode;
      const updated = await storage.updateBotProfile(id, updates);
      if (!updated) return res.status(404).json({ message: "Bot not found" });
      res.json(updated);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      throw err;
    }
  });

  app.post(api.bots.create.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    try {
      const input = api.bots.create.input.parse(req.body);
      const created = await storage.createBotProfile(input);
      res.status(201).json(created);
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json(zodValidationError(err));
      }
      throw err;
    }
  });

  app.put(api.bots.update.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    const id = Number(req.params.id);
    try {
      const updates = api.bots.update.input.parse(req.body);
      const updated = await storage.updateBotProfile(id, updates);
      if (!updated) return res.status(404).json({ message: "Bot not found" });
      res.json(updated);
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json(zodValidationError(err));
      }
      throw err;
    }
  });

  app.post(api.bots.setDefault.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    const id = Number(req.params.id);
    const updated = await storage.setDefaultBotProfile(id);
    if (!updated) return res.status(404).json({ message: "Bot not found" });
    res.json(updated);
  });

  app.post("/api/bots/normalize", ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    const allBots = await storage.listBotProfiles();
    let fixed = 0;
    const issues: string[] = [];
    const tierFlags: string[] = [];

    const DIVISION_TIER_MAP: Record<string, string> = {
      CommandCore: "elite",
      DreamEmpire: "elite",
      DreamAgents: "enterprise",
      DreamAIInfra: "enterprise",
      DreamCyber: "enterprise",
      DreamEntFinance: "enterprise",
      DreamLegal: "enterprise",
      DreamCodeLab: "free",
    };

    function inferTierFromPriceRange(priceRange: string): string | null {
      const trimmed = priceRange?.trim() ?? "";
      if (!trimmed) return null;
      if (trimmed.toLowerCase() === "free") return "free";
      const match = trimmed.match(/\$?([\d,]+)/);
      if (!match) return null;
      const price = parseInt(match[1].replace(",", ""), 10);
      if (price <= 0) return "free";
      if (price < 200) return "pro";
      if (price < 500) return "enterprise";
      return "elite";
    }

    function inferTier(priceRange: string, division: string): string {
      const fromPrice = inferTierFromPriceRange(priceRange);
      if (fromPrice !== null) return fromPrice;
      return DIVISION_TIER_MAP[division] ?? "pro";
    }

    for (const bot of allBots) {
      const updates: Record<string, any> = {};

      if (!bot.systemPrompt || bot.systemPrompt.trim().length < 10) {
        updates.systemPrompt = `You are ${bot.displayName}, a specialized AI bot in the ${bot.division} division of DreamCo Empire OS. Help the user with tasks related to your expertise.`;
        issues.push(`${bot.slug}: missing/short systemPrompt`);
      }

      if (!bot.description || bot.description.trim().length < 5) {
        updates.description = `${bot.displayName} - ${bot.division} division bot`;
        issues.push(`${bot.slug}: missing description`);
      }

      if (!Array.isArray(bot.capabilities) || (bot.capabilities as any[]).length === 0) {
        updates.capabilities = ["general-assistance", "task-execution"];
        issues.push(`${bot.slug}: empty capabilities`);
      }

      if (!Array.isArray(bot.traits) || (bot.traits as any[]).length === 0) {
        updates.traits = ["reliable", "efficient"];
        issues.push(`${bot.slug}: empty traits`);
      }

      if (!bot.revenueModel) {
        updates.revenueModel = "subscription";
        issues.push(`${bot.slug}: missing revenueModel`);
      }

      if (!bot.category) {
        updates.category = "general";
        issues.push(`${bot.slug}: missing category`);
      }

      // Tier validation: fill in missing tier and flag potential miscategorization
      if (!bot.tier || bot.tier.trim() === "") {
        const inferred = inferTier(bot.priceRange ?? "", bot.division ?? "");
        updates.tier = inferred;
        const flag = `${bot.slug}: missing tier — inferred '${inferred}' from priceRange/division`;
        issues.push(flag);
        tierFlags.push(flag);
      } else if (bot.tier?.toLowerCase() === "free") {
        const inferred = inferTier(bot.priceRange ?? "", bot.division ?? "");
        if (inferred !== "free") {
          const flag = `${bot.slug}: tier='free' but priceRange/division suggests '${inferred}' — review needed`;
          tierFlags.push(flag);
        }
      }

      if (Object.keys(updates).length > 0) {
        await storage.updateBotProfile(bot.id, updates);
        fixed++;
      }
    }

    res.json({
      total: allBots.length,
      fixed,
      issues,
      tierFlags,
      message: fixed > 0 ? `Normalized ${fixed} bots` : "All bots already normalized",
    });
  });

  const toPublicConversation = (conversation: { id: number; title: string; createdAt: Date }) => ({
    id: conversation.id,
    title: conversation.title,
    createdAt: conversation.createdAt,
  });

  const conversationApiRateLimit = rateLimit({
    windowMs: 60_000,
    limit: 60,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });

  // Private conversation routes require a verified signed OAuth session.
  app.get(api.conversations.list.path, conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    const convs = await storage.listConversations(identity.ownerId);
    res.setHeader("Cache-Control", "no-store");
    res.json(convs.map(toPublicConversation));
  });

  app.get(api.conversations.get.path, conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    const id = Number(req.params.id);
    const conv = await storage.getConversation(id, identity.ownerId);
    if (!conv) return res.status(404).json({ message: "Conversation not found" });
    const msgs = await storage.getMessages(id, identity.ownerId);
    res.setHeader("Cache-Control", "no-store");
    res.json({ conversation: toPublicConversation(conv), messages: msgs });
  });

  app.get(api.conversations.turnStatus.path, conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    const conversationId = Number(req.params.id);
    const turnId = Number(req.params.turnId);
    if (!Number.isSafeInteger(conversationId) || conversationId <= 0 || !Number.isSafeInteger(turnId) || turnId <= 0) {
      return res.status(404).json({ message: "Conversation turn not found" });
    }
    const result = await storage.getConversationTurn(turnId, conversationId, identity.ownerId);
    if (!result) return res.status(404).json({ message: "Conversation turn not found" });
    res.json({
      turn: publicConversationTurn(result.turn),
      userMessage: result.userMessage ?? null,
      assistantMessage: result.assistantMessage ?? null,
    });
  });

  app.post(api.conversations.create.path, conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    if (!isSameOriginRequest(req)) return res.status(403).json({ message: "Same-origin request required" });
    try {
      const input = api.conversations.create.input?.parse(req.body) ?? {};
      const title = input?.title?.trim() || "New chat";
      const conv = await storage.createConversation(title, identity.ownerId);
      res.setHeader("Cache-Control", "no-store");
      res.status(201).json(toPublicConversation(conv));
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json(zodValidationError(err));
      }
      throw err;
    }
  });

  app.delete(api.conversations.delete.path, conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    if (!isSameOriginRequest(req)) return res.status(403).json({ message: "Same-origin request required" });
    const id = Number(req.params.id);
    const conv = await storage.getConversation(id, identity.ownerId);
    if (!conv) return res.status(404).json({ message: "Conversation not found" });
    await storage.deleteConversation(id, identity.ownerId);
    res.status(204).send();
  });

  app.post(api.conversations.createMessage.path, conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    if (!isSameOriginRequest(req)) return res.status(403).json({ message: "Same-origin request required" });
    const conversationId = Number(req.params.id);
    const conv = await storage.getConversation(conversationId, identity.ownerId);
    if (!conv) return res.status(404).json({ message: "Conversation not found" });

    try {
      const input = api.conversations.createMessage.input.parse(req.body);
      const idempotencyKey = getIdempotencyKey(req);
      if (!idempotencyKey) {
        return res.status(400).json({ message: "A valid Idempotency-Key header is required", field: "Idempotency-Key" });
      }
      let routingPreferences: Awaited<ReturnType<typeof getBuddyModelPreferences>>;
      try {
        routingPreferences = await getBuddyModelPreferences(identity.ownerId);
      } catch {
        return res.status(503).json({ code: "model_preferences_unavailable", message: "Model routing policy is unavailable; no provider was called." });
      }
      let localModelConfig: ReturnType<typeof resolveBuddyLocalModel>;
      try {
        localModelConfig = resolveBuddyLocalModel(routingPreferences);
      } catch (error) {
        const code = error instanceof BuddyLocalModelError ? error.code : "local_model_policy_rejected";
        const message = error instanceof Error ? error.message : "No eligible local model adapter is configured.";
        return res.status(409).json({ code, strategy: routingPreferences.strategy, providerCallExecuted: false, message });
      }
      const bot = input.botSlug
        ? await storage.getBotProfileBySlug(input.botSlug)
        : await storage.getDefaultBotProfile();

      const basePrompt = bot?.systemPrompt ?? "You are the central AI brain of DreamCo Empire OS.";
      const botName = bot?.displayName ?? "Buddy";
      const division = bot?.division ?? "CommandCore";
      const capabilities = Array.isArray(bot?.capabilities) ? (bot.capabilities as string[]) : [];
      const personaPrompt = await getPersonaStudioSystemPrompt(identity.ownerId);
      const system = [
        buildEnhancedSystemPrompt(basePrompt, botName, division, capabilities, "build", [], bot?.slug ?? "buddy-bot"),
        "Runtime boundary: this chat route is text-only. It cannot invoke tools, browse the web, execute code, access repository files, send messages, make purchases, or change external systems. Never claim an action was executed; explain what would be needed instead.",
      ].join("\n\n");

      const promptPrefix: BuddyLocalChatMessage[] = [
        { role: "system" as const, content: system },
        ...(personaPrompt ? [{ role: "user" as const, content: personaPrompt }] : []),
      ];
      try {
        // Reject an oversized prompt before anything is saved.
        trimBuddyLocalChatHistory([
          ...promptPrefix,
          { role: "user" as const, content: input.content },
        ], MAX_HISTORY_MSG, localModelConfig.maxInputTokens);
      } catch (error) {
        const code = error instanceof BuddyLocalModelError ? error.code : "input_budget_exceeded";
        const message = error instanceof Error ? error.message : "The request exceeds the local model context budget.";
        return res.status(413).json({ code, message, providerCallExecuted: false });
      }

      const begun = await storage.beginConversationTurn({
        conversationId,
        ownerId: identity.ownerId,
        idempotencyKey,
        requestHash: hashConversationRequest({ content: input.content, botSlug: input.botSlug, mode: "build" }),
        content: input.content,
      });
      if (begun.kind === "not_found") return res.status(404).json({ message: "Conversation not found" });
      if (begun.kind === "conflict") {
        return res.status(409).json({ message: "Idempotency key was already used for a different request", code: "idempotency_key_conflict", turnId: begun.turn.id });
      }
      if (begun.kind === "in_progress") {
        return res.status(202).json({ turnId: begun.turn.id, status: "processing" });
      }
      if (begun.kind === "busy") {
        return res.status(409).json({ message: "Another conversation turn is still processing", code: "conversation_turn_in_progress", turnId: begun.turn.id });
      }
      if (begun.kind === "replay") {
        res.setHeader("Cache-Control", "no-store");
        return res.status(200).json({ message: begun.userMessage, assistantMessage: begun.assistantMessage, turnId: begun.turn.id });
      }
      const turnId = begun.turn.id;
      const turnAttempt = begun.turn.attemptCount;

      const abortController = new AbortController();
      const abortOnDisconnect = () => {
        if (!res.writableEnded) abortController.abort();
      };
      res.on("close", abortOnDisconnect);
      try {
        if (res.destroyed) abortController.abort();
        const history = await storage.getMessages(conversationId, identity.ownerId);
        // The turn already saved this message. Send it once, last, even when an older turn is retried.
        const historyMsgs: BuddyLocalChatMessage[] = history
          .filter((m) => m.id !== begun.userMessage.id)
          .map((m) => ({
            role: m.role === "assistant" ? "assistant" : "user",
            content: m.content,
          }));
        const messagesForModel = trimBuddyLocalChatHistory([
          ...promptPrefix,
          ...historyMsgs,
          { role: "user" as const, content: input.content },
        ], MAX_HISTORY_MSG, localModelConfig.maxInputTokens);
        const completion = await completeBuddyLocalChat(messagesForModel, routingPreferences, {
          signal: abortController.signal,
        });

        if (abortController.signal.aborted || res.destroyed) {
          await storage.markConversationTurnCancelled(turnId, identity.ownerId, turnAttempt);
          return;
        }
        const assistantText = completion.content;
        const completed = await storage.completeConversationTurn(turnId, identity.ownerId, turnAttempt, assistantText);
        if (!completed) {
          return res.status(500).json({ message: "Unable to persist completed turn", code: "turn_persist_failed", turnId });
        }
        if (res.destroyed) return;
        res.setHeader("Cache-Control", "no-store");
        res.status(201).json({
          message: begun.userMessage,
          assistantMessage: completed.assistantMessage,
          turnId,
          modelReceipt: {
            provider: completion.provider,
            modelId: completion.modelId,
            modelRevision: completion.modelRevision,
            usage: completion.usage,
            estimatedInputTokens: completion.estimatedInputTokens,
            contextTokens: completion.contextTokens,
            maxInputTokens: completion.maxInputTokens,
            latencyMs: completion.latencyMs,
            providerApiCostUsd: completion.providerApiCostUsd,
            billingNote: completion.billingNote,
            credentialsEmitted: completion.credentialsEmitted,
          },
        });
      } catch (error) {
        if (abortController.signal.aborted || res.destroyed) {
          await storage.markConversationTurnCancelled(turnId, identity.ownerId, turnAttempt).catch(() => undefined);
          return;
        }
        await storage.markConversationTurnFailed(turnId, identity.ownerId, turnAttempt, "provider_failed").catch(() => undefined);
        console.error("Buddy local chat request failed:", error);
        return res.status(502).json({ message: "Chat provider unavailable", code: "provider_failed", turnId });
      } finally {
        res.off("close", abortOnDisconnect);
      }
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json(zodValidationError(err));
      }
      throw err;
    }
  });

  // Streaming SSE. Durable idempotency; provider work is cancelled when the client disconnects.
  app.post(api.conversations.stream.path, conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    if (!isSameOriginRequest(req)) return res.status(403).json({ message: "Same-origin request required" });
    const conversationId = Number(req.params.id);
    const conv = await storage.getConversation(conversationId, identity.ownerId);
    if (!conv) return res.status(404).json({ message: "Conversation not found" });

    let input: { content: string; botSlug?: string; mode?: string };
    try {
      input = api.conversations.stream.input.parse(req.body);
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json(zodValidationError(err));
      }
      throw err;
    }

    const idempotencyKey = getIdempotencyKey(req);
    if (!idempotencyKey) {
      return res.status(400).json({ message: "A valid Idempotency-Key header is required", field: "Idempotency-Key" });
    }

    let routingPreferences: Awaited<ReturnType<typeof getBuddyModelPreferences>>;
    try {
      routingPreferences = await getBuddyModelPreferences(identity.ownerId);
    } catch {
      return res.status(503).json({ code: "model_preferences_unavailable", message: "Model routing policy is unavailable; no provider was called." });
    }
    let localModelConfig: ReturnType<typeof resolveBuddyLocalModel>;
    try {
      localModelConfig = resolveBuddyLocalModel(routingPreferences);
    } catch (error) {
        const code = error instanceof BuddyLocalModelError ? error.code : "local_model_policy_rejected";
        const message = error instanceof Error ? error.message : "No eligible local model adapter is configured.";
        return res.status(409).json({ code, strategy: routingPreferences.strategy, providerCallExecuted: false, message });
      }

    const bot = input.botSlug
      ? await storage.getBotProfileBySlug(input.botSlug)
      : await storage.getDefaultBotProfile();

    const mode = (input as any).mode ?? "build";
    const basePrompt = bot?.systemPrompt ?? "You are the central AI brain of DreamCo Empire OS.";
    const botName = bot?.displayName ?? "Empire AI";
    const division = bot?.division ?? "CommandCore";
    const capabilities = Array.isArray(bot?.capabilities) ? (bot.capabilities as string[]) : [];

    // Load only user-approved, pinned memory summaries as untrusted reference data.
    const memories: string[] = [];
    if (bot?.id) {
      try {
        const memRecords = await storage.listBotMemory(bot.id);
        memRecords.filter((m: any) => m.pinned === true).slice(0, 10).forEach((m: any) => {
          if (m.value) memories.push(`[${m.category}] ${m.value}`);
        });
      } catch (_) {}
    }

    const personaPrompt = await getPersonaStudioSystemPrompt(identity.ownerId);
    const system = [
      buildEnhancedSystemPrompt(basePrompt, botName, division, capabilities, mode, memories, bot?.slug ?? ""),
      "Runtime boundary: this chat route is text-only. It cannot invoke tools, browse the web, execute code, access repository files, send messages, make purchases, or change external systems. Never claim an action was executed; explain what would be needed instead.",
    ].join("\n\n");
    const promptPrefix: BuddyLocalChatMessage[] = [
      { role: "system" as const, content: system },
      ...(personaPrompt ? [{ role: "user" as const, content: personaPrompt }] : []),
    ];
    try {
      // Reject an oversized prompt before anything is saved.
      trimBuddyLocalChatHistory([
        ...promptPrefix,
        { role: "user" as const, content: input.content },
      ], MAX_HISTORY_MSG, localModelConfig.maxInputTokens);
    } catch (error) {
      const code = error instanceof BuddyLocalModelError ? error.code : "input_budget_exceeded";
      const message = error instanceof Error ? error.message : "The request exceeds the local model context budget.";
      return res.status(413).json({ code, message, providerCallExecuted: false });
    }

    const begun = await storage.beginConversationTurn({
      conversationId,
      ownerId: identity.ownerId,
      idempotencyKey,
      requestHash: hashConversationRequest(input),
      content: input.content,
    });
    if (begun.kind === "not_found") return res.status(404).json({ message: "Conversation not found" });
    if (begun.kind === "conflict") {
      return res.status(409).json({ message: "Idempotency key was already used for a different request", code: "idempotency_key_conflict", turnId: begun.turn.id });
    }
    if (begun.kind === "in_progress") {
      return res.status(202).json({ turnId: begun.turn.id, status: "processing" });
    }
    if (begun.kind === "busy") {
      return res.status(409).json({ message: "Another conversation turn is still processing", code: "conversation_turn_in_progress", turnId: begun.turn.id });
    }
    if (begun.kind === "replay") {
      res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
      res.setHeader("Cache-Control", "private, no-store, no-cache, no-transform");
      res.setHeader("Connection", "keep-alive");
      res.write(`data: ${JSON.stringify({ type: "delta", content: begun.assistantMessage.content, messageId: begun.userMessage.id, conversationId, turnId: begun.turn.id })}\n\n`);
      res.write(`data: ${JSON.stringify({ type: "done", conversationId, messageId: begun.assistantMessage.id, turnId: begun.turn.id })}\n\n`);
      return res.end();
    }

    const turnId = begun.turn.id;
    const turnAttempt = begun.turn.attemptCount;
    const userMsg = begun.userMessage;
    const abortController = new AbortController();
    let clientDisconnected = false;
    let streamCompleted = false;
    const abortOnDisconnect = () => {
      if (!streamCompleted) {
        clientDisconnected = true;
        abortController.abort();
      }
    };
    res.on("close", abortOnDisconnect);

    let messagesForModel: BuddyLocalChatMessage[];
    try {
      const history = await storage.getMessages(conversationId, identity.ownerId);
      // The turn already saved this message. Send it once, last, even when an older turn is retried.
      const historyMsgs: BuddyLocalChatMessage[] = history
        .filter((m) => m.id !== begun.userMessage.id)
        .map((m) => ({
          role: m.role === "assistant" ? "assistant" : "user",
          content: m.content,
        }));
      messagesForModel = trimBuddyLocalChatHistory([
        ...promptPrefix,
        ...historyMsgs,
        { role: "user" as const, content: input.content },
      ], MAX_HISTORY_MSG, localModelConfig.maxInputTokens);
    } catch (error) {
      res.off("close", abortOnDisconnect);
      await storage.markConversationTurnFailed(turnId, identity.ownerId, turnAttempt, "history_load_failed").catch(() => undefined);
      throw error;
    }

    if (clientDisconnected || res.destroyed) {
      res.off("close", abortOnDisconnect);
      await storage.markConversationTurnCancelled(turnId, identity.ownerId, turnAttempt);
      return;
    }

    res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
    res.setHeader("Cache-Control", "private, no-store, no-cache, no-transform");
    res.setHeader("Connection", "keep-alive");
    res.setHeader("X-Accel-Buffering", "no");

    try {
      const completion = await streamBuddyLocalChat(
        messagesForModel,
        routingPreferences,
        (delta) => {
          if (abortController.signal.aborted || res.destroyed) return;
          res.write(`data: ${JSON.stringify({ type: "delta", content: delta, messageId: userMsg.id, conversationId, turnId })}\n\n`);
        },
        { signal: abortController.signal },
      );

      if (clientDisconnected || abortController.signal.aborted || res.destroyed) return;
      const assistantText = completion.content;
      const completed = await storage.completeConversationTurn(turnId, identity.ownerId, turnAttempt, assistantText);
      streamCompleted = true;
      if (!completed) {
        if (!res.destroyed) {
          res.write(`data: ${JSON.stringify({ type: "error", code: "turn_persist_failed", error: "Unable to persist completed turn", turnId })}\n\n`);
          res.end();
        }
        return;
      }
      if (res.destroyed) return;
      res.write(`data: ${JSON.stringify({
        type: "done",
        conversationId,
        messageId: completed.assistantMessage.id,
        turnId,
        modelReceipt: {
          provider: completion.provider,
          modelId: completion.modelId,
          modelRevision: completion.modelRevision,
          estimatedInputTokens: completion.estimatedInputTokens,
          contextTokens: completion.contextTokens,
          maxInputTokens: completion.maxInputTokens,
          latencyMs: completion.latencyMs,
          providerApiCostUsd: completion.providerApiCostUsd,
          billingNote: completion.billingNote,
        },
      })}\n\n`);
      res.end();
    } catch (error) {
      if (clientDisconnected || abortController.signal.aborted || res.destroyed) return;
      const code = error instanceof BuddyLocalModelError ? error.code : "local_model_stream_failed";
      await storage.markConversationTurnFailed(turnId, identity.ownerId, turnAttempt, code).catch(() => undefined);
      streamCompleted = true;
      res.write(`data: ${JSON.stringify({ type: "error", code, turnId, error: error instanceof Error ? error.message : "Local model stream failed." })}\n\n`);
      res.end();
    } finally {
      res.off("close", abortOnDisconnect);
      if (clientDisconnected && !streamCompleted) {
        await storage.markConversationTurnCancelled(turnId, identity.ownerId, turnAttempt).catch(() => undefined);
      }
      if (!res.writableEnded && !res.destroyed && (clientDisconnected || abortController.signal.aborted)) {
        res.end();
      }
    }
  });

  // Tasks
  app.get(api.tasks.list.path, async (req, res) => {
    const division = req.query.division as string | undefined;
    if (division) {
      const tasks = await storage.listTasksByDivision(division);
      return res.json(tasks);
    }
    const tasks = await storage.listTasks();
    res.json(tasks);
  });

  app.post(api.tasks.create.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    try {
      const input = api.tasks.create.input.parse(req.body);
      const task = await storage.createTask(input as any);
      res.status(201).json(task);
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json(zodValidationError(err));
      }
      throw err;
    }
  });

  app.put(api.tasks.update.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    const id = Number(req.params.id);
    try {
      const updates = api.tasks.update.input.parse(req.body);
      const task = await storage.updateTask(id, updates as any);
      if (!task) return res.status(404).json({ message: "Task not found" });
      res.json(task);
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json(zodValidationError(err));
      }
      throw err;
    }
  });

  app.delete(api.tasks.delete.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    const id = Number(req.params.id);
    const tasks = await storage.listTasks();
    const exists = tasks.some((t) => t.id === id);
    if (!exists) return res.status(404).json({ message: "Task not found" });
    await storage.deleteTask(id);
    res.status(204).send();
  });

  app.post(api.tasks.run.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    const id = Number(req.params.id);
    const body = api.tasks.run.input?.safeParse(req.body);
    const dryRun = body?.success ? Boolean(body.data?.dryRun) : false;

    const tasks = await storage.listTasks();
    const exists = tasks.some((t) => t.id === id);
    if (!exists) return res.status(404).json({ message: "Task not found" });

    const run = await runAutonomousTask(id, dryRun);
    if (!run) return res.status(404).json({ message: "Task not found" });
    res.status(201).json(run);
  });

  app.get(api.tasks.runs.path, async (req, res) => {
    const id = Number(req.params.id);
    const tasks = await storage.listTasks();
    const exists = tasks.some((t) => t.id === id);
    if (!exists) return res.status(404).json({ message: "Task not found" });
    const runs = await storage.listTaskRuns(id);
    res.json(runs);
  });

  // Empire
  app.get(api.empire.overview.path, async (req, res) => {
    const bots = await storage.listBotProfiles();
    const tasks = await storage.listTasks();
    const divCounts = await storage.getBotCountByDivision();
    const autonomySetting = await storage.getSetting("autonomy_mode");
    const autonomyMode = (autonomySetting?.value as any)?.mode ?? "guided";

    const divisions = DIVISIONS.map(d => {
      const divBots = bots.filter(b => b.division === d);
      const divTasks = tasks.filter(t => t.division === d);
      return {
        division: d,
        botCount: divBots.length,
        activeTasks: divTasks.filter(t => t.status === "running" || t.status === "pending").length,
        completedTasks: divTasks.filter(t => t.status === "complete").length,
        revenue: divBots.length > 0 ? `$${(divBots.length * 199).toLocaleString()}/mo potential` : "$0",
      };
    });

    res.json({
      totalBots: bots.length,
      totalDivisions: DIVISIONS.length,
      activeTasks: tasks.filter(t => t.status === "running" || t.status === "pending").length,
      completedTasks: tasks.filter(t => t.status === "complete").length,
      autonomyMode,
      divisions,
    });
  });

  app.get(api.empire.divisions.path, async (req, res) => {
    const counts = await storage.getBotCountByDivision();
    res.json(counts);
  });

  app.get(api.empire.settings.get.path, async (req, res) => {
    const key = req.params.key;
    const setting = await storage.getSetting(key);
    if (!setting) return res.status(404).json({ message: "Setting not found" });
    res.json(setting);
  });

  app.put(api.empire.settings.set.path, ownerMutationRateLimit, sharedStateMiddleware, async (req, res) => {
    const key = req.params.key as string;
    const { value } = req.body;
    const setting = await storage.upsertSetting(key, value);
    res.json(setting);
  });

  // Bot Metrics & Tracking
  app.get("/api/metrics/health", publicReadRateLimit, async (_req, res) => {
    const summary = await storage.getBotHealthSummary();
    res.json(summary);
  });

  app.get("/api/metrics/bot/:botId", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const botId = Number(req.params.botId);
    const metrics = await storage.listBotMetrics(botId);
    res.json(metrics);
  });

  app.post("/api/metrics", publicTelemetryRateLimit, async (req, res) => {
    try {
      const input = insertBotMetricSchema.parse(req.body);
      const metric = await storage.createBotMetric(input);
      res.status(201).json(metric);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      res.status(400).json({ message: "Invalid metric data" });
    }
  });

  app.get("/api/errors", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const botId = req.query.botId ? Number(req.query.botId) : undefined;
    const errors = await storage.listBotErrors(botId);
    res.json(errors);
  });

  app.post("/api/errors", publicTelemetryRateLimit, async (req, res) => {
    try {
      const input = insertBotErrorSchema.parse(req.body);
      const error = await storage.createBotError(input);
      res.status(201).json(error);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      res.status(400).json({ message: "Invalid error data" });
    }
  });

  app.put("/api/errors/:id/resolve", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    const resolved = await storage.resolveError(id);
    if (!resolved) return res.status(404).json({ message: "Error not found" });
    res.json(resolved);
  });

  app.get("/api/interactions", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const botId = req.query.botId ? Number(req.query.botId) : undefined;
    const limit = req.query.limit ? Number(req.query.limit) : 50;
    const interactions = await storage.listBotInteractions(botId, limit);
    res.json(interactions);
  });

  app.get("/api/financials", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const botId = req.query.botId ? Number(req.query.botId) : undefined;
    const financials = await storage.listBotFinancials(botId);
    res.json(financials);
  });

  app.post("/api/financials", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const input = insertBotFinancialSchema.parse(req.body);
      const financial = await storage.createBotFinancial(input);
      res.status(201).json(financial);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      res.status(400).json({ message: "Invalid financial data" });
    }
  });

  app.get("/api/alerts", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const rules = await storage.listAlertRules();
    res.json(rules);
  });

  app.post("/api/alerts", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const input = insertAlertRuleSchema.parse(req.body);
      const rule = await storage.createAlertRule(input);
      res.status(201).json(rule);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      res.status(400).json({ message: "Invalid alert rule data" });
    }
  });

  app.put("/api/alerts/:id/toggle", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    const { enabled } = req.body;
    const rule = await storage.toggleAlertRule(id, enabled);
    if (!rule) return res.status(404).json({ message: "Alert rule not found" });
    res.json(rule);
  });

  // Seed default alert rules if none exist
  try {
    const existingAlerts = await storage.listAlertRules();
    if (existingAlerts.length === 0) {
      const defaultAlerts = [
        { name: "Task Failure Cascade", trigger: "task_fail_consecutive", action: "Restart bot / rollback config", threshold: 5 },
        { name: "CPU Overload", trigger: "cpu_high", action: "Scale resources / notify engineer", threshold: 85 },
        { name: "Unauthorized Access", trigger: "unauthorized_access", action: "Lock bot / send security alert", threshold: 1 },
        { name: "Model Drift", trigger: "model_drift", action: "Queue bot for retraining", threshold: 10 },
        { name: "High Error Rate", trigger: "high_error_rate", action: "Pause bot / notify for review", threshold: 10 },
        { name: "Revenue Drop", trigger: "revenue_drop", action: "Alert finance team / investigate", threshold: 20 },
        { name: "Bot Offline", trigger: "bot_offline", action: "Auto-restart / escalate", threshold: 1 },
      ];
      for (const alert of defaultAlerts) {
        await storage.createAlertRule(alert);
      }
    }
  } catch (error) {
    if (!localTestEntitlement) throw error;
    const message = error instanceof Error ? error.message : String(error);
    console.warn(`Local test mode skipped default alert seeding: ${message}`);
  }

  // ─── Deal Analyzer Routes ──────────────────────────────────────────

  app.get("/api/deals", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const allDeals = await storage.listDeals();
    res.json(allDeals);
  });

  app.get("/api/deals/kpis", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const kpis = await storage.getDealKpis();
    res.json(kpis);
  });

  app.get("/api/deals/:id", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const id = Number(req.params.id);
    if (isNaN(id)) return res.status(400).json({ message: "Invalid deal ID" });
    const deal = await storage.getDeal(id);
    if (!deal) return res.status(404).json({ message: "Deal not found" });
    res.json(deal);
  });

  app.post("/api/deals", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { name, dealType, inputs: rawInputs } = req.body;
      if (!name || !dealType || !rawInputs) {
        return res.status(400).json({ message: "name, dealType, and inputs are required" });
      }

      let results: any;
      let status: string;
      let netProfit = 0;
      let roi = 0;
      let capitalEfficiency = 0;
      let daysHeld = 0;
      let cashInvested = 0;

      if (dealType === "real_estate") {
        const calc = calculateRealEstate(rawInputs as RealEstateInputs);
        results = calc;
        status = calc.status;
        netProfit = calc.netProfit;
        roi = Math.round(calc.roi);
        capitalEfficiency = Math.round(calc.capitalEfficiency * 10000);
        daysHeld = rawInputs.daysHeld || 0;
        cashInvested = rawInputs.cashInvested || 0;
      } else {
        const calc = calculateCarFlip(rawInputs as CarFlipInputs);
        results = calc;
        status = calc.status;
        netProfit = calc.netProfit;
        roi = Math.round(calc.roi);
        capitalEfficiency = Math.round(calc.capitalEfficiency * 10000);
        daysHeld = rawInputs.daysHeld || 0;
        cashInvested = rawInputs.cashInvested || 0;
      }

      const deal = await storage.createDeal({
        name,
        dealType,
        status,
        inputs: rawInputs,
        results,
        netProfit,
        roi,
        capitalEfficiency,
        daysHeld,
        cashInvested,
      });
      res.status(201).json(deal);
    } catch (err: any) {
      res.status(400).json({ message: err.message || "Invalid deal data" });
    }
  });

  app.delete("/api/deals/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    if (isNaN(id)) return res.status(400).json({ message: "Invalid deal ID" });
    const deal = await storage.getDeal(id);
    if (!deal) return res.status(404).json({ message: "Deal not found" });
    await storage.deleteDeal(id);
    res.status(204).send();
  });

  // ─── Debug Intelligence System Routes ──────────────────────────────────

  app.get("/api/debug/overview", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const overview = await storage.getDebugOverview();
    res.json(overview);
  });

  app.get("/api/debug/events", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const status = req.query.status as string | undefined;
    const botId = req.query.botId ? Number(req.query.botId) : undefined;
    const events = await storage.listDebugEvents(status, botId);
    res.json(events);
  });

  app.post("/api/debug/events", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const input = insertDebugEventSchema.parse(req.body);
      const event = await storage.createDebugEvent(input);
      res.status(201).json(event);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      throw err;
    }
  });

  app.patch("/api/debug/events/:id/resolve", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    const { resolution } = req.body;
    const updated = await storage.resolveDebugEvent(id, resolution || "Resolved");
    if (!updated) return res.status(404).json({ message: "Event not found" });
    res.json(updated);
  });

  app.get("/api/debug/auto-fixes", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const status = req.query.status as string | undefined;
    const fixes = await storage.listAutoFixes(status);
    res.json(fixes);
  });

  app.post("/api/debug/auto-fixes", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const input = insertAutoFixSchema.parse(req.body);
      const fix = await storage.createAutoFix(input);
      if (fix.confidence >= 90) {
        const applied = await storage.applyAutoFix(fix.id);
        return res.status(201).json(applied);
      }
      res.status(201).json(fix);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      throw err;
    }
  });

  app.patch("/api/debug/auto-fixes/:id/apply", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    const applied = await storage.applyAutoFix(id);
    if (!applied) return res.status(404).json({ message: "Fix not found" });
    res.json(applied);
  });

  app.patch("/api/debug/auto-fixes/:id/reject", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    const rejected = await storage.rejectAutoFix(id);
    if (!rejected) return res.status(404).json({ message: "Fix not found" });
    res.json(rejected);
  });

  app.get("/api/debug/revenue-leaks", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const status = req.query.status as string | undefined;
    const leaks = await storage.listRevenueLeaks(status);
    res.json(leaks);
  });

  app.post("/api/debug/revenue-leaks", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const input = insertRevenueLeakSchema.parse(req.body);
      const leak = await storage.createRevenueLeak(input);
      res.status(201).json(leak);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      throw err;
    }
  });

  app.patch("/api/debug/revenue-leaks/:id/resolve", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    const { notes } = req.body;
    const resolved = await storage.resolveRevenueLeak(id, notes || "Resolved");
    if (!resolved) return res.status(404).json({ message: "Revenue leak not found" });
    res.json(resolved);
  });

  app.get("/api/debug/security-scans", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const status = req.query.status as string | undefined;
    const scans = await storage.listSecurityScans(status);
    res.json(scans);
  });

  app.post("/api/debug/security-scans", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const input = insertSecurityScanSchema.parse(req.body);
      const scan = await storage.createSecurityScan(input);
      res.status(201).json(scan);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      throw err;
    }
  });

  app.patch("/api/debug/security-scans/:id/remediate", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    const { mitigation } = req.body;
    const remediated = await storage.remediateSecurityScan(id, mitigation || "Remediated");
    if (!remediated) return res.status(404).json({ message: "Scan not found" });
    res.json(remediated);
  });

  app.post("/api/debug/seed", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const existing = await storage.listDebugEvents();
    if (existing.length > 0) {
      return res.json({ message: "Demo data already seeded", count: existing.length });
    }

    const categories = ["syntax_error", "runtime_crash", "api_failure", "auth_error", "logic_bug", "performance_issue", "ux_friction", "revenue_leak", "security_risk", "infinite_loop", "model_drift", "cost_explosion"];
    const allBots = await storage.listBotProfiles();
    const botIds = allBots.slice(0, 15).map(b => b.id);
    const summaries: Record<string, string[]> = {
      syntax_error: ["Unexpected token in response parser", "Missing semicolon in payment handler", "Invalid JSON template in email bot"],
      runtime_crash: ["Null reference in customer lookup", "Stack overflow in recursive task planner", "Out of memory during batch processing"],
      api_failure: ["Stripe webhook timeout after 30s", "OpenAI rate limit exceeded", "CRM sync returning 503"],
      auth_error: ["JWT expired for service account", "OAuth token refresh loop detected", "API key rotation missed for bot #42"],
      logic_bug: ["Commission calculator using wrong tier", "Lead scoring inverted priority weights", "Duplicate invoice generation on retry"],
      performance_issue: ["Response time >5s for search queries", "Database connection pool exhausted", "Memory leak in WebSocket handler"],
      ux_friction: ["Checkout button unresponsive on mobile", "Search results pagination broken", "Form validation error messages not visible"],
      revenue_leak: ["Failed checkout not triggering cart recovery", "Pricing page showing wrong tier features", "Abandoned cart emails not sending"],
      security_risk: ["SQL injection vector in search endpoint", "CORS misconfiguration allowing wildcard", "Unencrypted PII in log output"],
      infinite_loop: ["Task retry loop with no backoff", "Webhook echo causing infinite callbacks", "State machine stuck in processing state"],
      model_drift: ["Sentiment analysis accuracy dropped 15%", "Lead quality predictions diverging from actuals", "Price optimization suggesting below-cost items"],
      cost_explosion: ["API call volume 300% above forecast", "Cloud storage growing 50GB/day unexpectedly", "LLM token usage 5x projected budget"],
    };

    const events = [];
    for (let i = 0; i < 24; i++) {
      const cat = categories[i % categories.length];
      const sums = summaries[cat];
      const severity = cat === "security_risk" || cat === "cost_explosion" ? 8 + Math.floor(Math.random() * 3) :
                        cat === "syntax_error" || cat === "ux_friction" ? 2 + Math.floor(Math.random() * 4) :
                        4 + Math.floor(Math.random() * 5);
      const status = i < 8 ? "open" : i < 12 ? "investigating" : "resolved";
      const revenueImpact = ["revenue_leak", "cost_explosion", "api_failure"].includes(cat) ? 500 + Math.floor(Math.random() * 4500) : 0;
      events.push(await storage.createDebugEvent({
        category: cat,
        severity,
        summary: sums[i % sums.length],
        details: { stackTrace: `Error at ${cat}.handler:${10 + i}\n  at processQueue (worker.ts:${44 + i})` },
        botId: botIds[i % botIds.length],
        status,
        resolution: status === "resolved" ? "Patched and deployed" : undefined,
        revenueImpact,
        fixPriority: severity,
      }));
    }

    const fixPatches = [
      { summary: "Fix null reference in customer lookup", before: "const name = customer.name;", after: "const name = customer?.name ?? 'Unknown';", confidence: 95 },
      { summary: "Add rate limit retry with exponential backoff", before: "await openai.chat(prompt);", after: "await retryWithBackoff(() => openai.chat(prompt), 3);", confidence: 92 },
      { summary: "Fix SQL injection in search endpoint", before: "WHERE name LIKE '%${query}%'", after: "WHERE name LIKE $1", confidence: 97 },
      { summary: "Fix commission calculation tier lookup", before: "const rate = tiers[tier - 1];", after: "const rate = tiers[Math.min(tier, tiers.length) - 1];", confidence: 78 },
      { summary: "Add connection pool limit increase", before: "pool: { max: 5 }", after: "pool: { max: 20, idleTimeoutMillis: 30000 }", confidence: 85 },
      { summary: "Fix JWT refresh token handling", before: "if (token.expired) throw new Error();", after: "if (token.expired) { token = await refreshToken(); }", confidence: 91 },
      { summary: "Add task retry backoff strategy", before: "while (!done) { retry(); }", after: "for (let i=0; i<maxRetries; i++) { await delay(2**i * 1000); retry(); }", confidence: 88 },
      { summary: "Fix CORS configuration", before: "origin: '*'", after: "origin: ALLOWED_ORIGINS", confidence: 94 },
    ];

    for (const p of fixPatches) {
      await storage.createAutoFix({
        debugEventId: events[fixPatches.indexOf(p) % events.length].id,
        botId: botIds[fixPatches.indexOf(p) % botIds.length],
        patchSummary: p.summary,
        codeBefore: p.before,
        codeAfter: p.after,
        confidence: p.confidence,
        status: p.confidence >= 90 ? "applied" : "queued",
      });
    }

    const leakTypes = ["failed_checkout", "broken_funnel", "pricing_error", "cart_abandonment", "api_overuse", "subscription_churn"];
    for (let i = 0; i < 6; i++) {
      await storage.createRevenueLeak({
        botId: botIds[i % botIds.length],
        leakType: leakTypes[i],
        impactEstimate: 1000 + Math.floor(Math.random() * 9000),
        status: i < 4 ? "open" : "resolved",
        notes: i >= 4 ? "Patched and verified" : undefined,
      });
    }

    const scanTypes = ["dependency_audit", "code_scan", "config_review", "penetration_test", "compliance_check"];
    const findings = [
      "Outdated dependency with known CVE-2025-1234",
      "Hardcoded credentials in config file",
      "Missing rate limiting on public endpoints",
      "XSS vulnerability in user input display",
      "Insecure deserialization in webhook handler",
    ];
    for (let i = 0; i < 5; i++) {
      await storage.createSecurityScan({
        botId: botIds[i % botIds.length],
        scanType: scanTypes[i],
        finding: findings[i],
        severity: 6 + Math.floor(Math.random() * 4),
        status: i < 3 ? "open" : "remediated",
        mitigation: i >= 3 ? "Patched and deployed" : undefined,
      });
    }

    res.json({ message: "Demo data seeded", events: events.length, fixes: fixPatches.length, leaks: 6, scans: 5 });
  });

  // ─── Formula Vault Routes ────────────────────────────────────────────

  app.get("/api/formulas", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const list = await storage.listFormulas();
    res.json(list);
  });

  app.get("/api/formulas/:id", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const id = Number(req.params.id);
    if (isNaN(id)) return res.status(400).json({ message: "Invalid formula ID" });
    const formula = await storage.getFormula(id);
    if (!formula) return res.status(404).json({ message: "Formula not found" });
    res.json(formula);
  });

  app.post("/api/formulas", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const input = insertFormulaSchema.parse(req.body);
      const formula = await storage.createFormula(input);
      res.status(201).json(formula);
    } catch (err) {
      if (err instanceof z.ZodError) return res.status(400).json(zodValidationError(err));
      throw err;
    }
  });

  app.patch("/api/formulas/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    if (isNaN(id)) return res.status(400).json({ message: "Invalid formula ID" });
    const existing = await storage.getFormula(id);
    if (!existing) return res.status(404).json({ message: "Formula not found" });
    const updated = await storage.updateFormula(id, req.body);
    res.json(updated);
  });

  app.delete("/api/formulas/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = Number(req.params.id);
    if (isNaN(id)) return res.status(400).json({ message: "Invalid formula ID" });
    const existing = await storage.getFormula(id);
    if (!existing) return res.status(404).json({ message: "Formula not found" });
    await storage.deleteFormula(id);
    res.status(204).send();
  });

  // ─── Stripe Payment Routes ───────────────────────────────────────────

  app.get("/api/stripe/publishable-key", async (_req, res) => {
    try {
      const key = await getStripePublishableKey();
      res.json({ publishableKey: key });
    } catch (error: any) {
      console.error("Failed to get Stripe publishable key:", error.message);
      res.status(500).json({ error: "Stripe not configured" });
    }
  });

  app.get("/api/stripe/products", async (_req, res) => {
    const inferTierFromName = (name: string | null | undefined): string | null => {
      if (!name) return null;
      const lower = name.toLowerCase();
      if (lower.includes("elite")) return "elite";
      if (lower.includes("enterprise")) return "enterprise";
      if (lower.includes("pro")) return "pro";
      if (lower.includes("free")) return "free";
      return null;
    };

    try {
      try {
        const result = await db.execute(sql`
          SELECT
            p.id as product_id,
            p.name as product_name,
            p.description as product_description,
            p.active as product_active,
            p.metadata as product_metadata,
            pr.id as price_id,
            pr.unit_amount,
            pr.currency,
            pr.recurring,
            pr.active as price_active
          FROM stripe.products p
          LEFT JOIN stripe.prices pr ON pr.product = p.id AND pr.active = true
          WHERE p.active = true
          ORDER BY p.name, pr.unit_amount
        `);

        const productsMap = new Map<string, any>();
        for (const row of result.rows) {
          const r = row as any;
          if (!productsMap.has(r.product_id)) {
            const metadata = { ...(r.product_metadata ?? {}) };
            if (!metadata.tier) {
              const inferred = inferTierFromName(r.product_name);
              if (inferred) metadata.tier = inferred;
            }
            productsMap.set(r.product_id, {
              id: r.product_id,
              name: r.product_name,
              description: r.product_description,
              metadata,
              prices: [],
            });
          }
          if (r.price_id) {
            productsMap.get(r.product_id).prices.push({
              id: r.price_id,
              unit_amount: r.unit_amount,
              currency: r.currency,
              recurring: r.recurring,
            });
          }
        }

        const databaseProducts = Array.from(productsMap.values());
        if (databaseProducts.length > 0) return res.json({ products: databaseProducts, source: "database" });
      } catch (databaseError: any) {
        console.warn("Stripe product cache unavailable; using the live API:", databaseError.message);
      }

      const stripe = await getUncachableStripeClient();
      const [stripeProducts, stripePrices] = await Promise.all([
        stripe.products.list({ active: true, limit: 100 }),
        stripe.prices.list({ active: true, limit: 100 }),
      ]);
      const livePricesByProduct = new Map<string, any[]>();
      for (const price of stripePrices.data) {
        const productId = typeof price.product === "string" ? price.product : price.product.id;
        const prices = livePricesByProduct.get(productId) ?? [];
        prices.push({
          id: price.id,
          unit_amount: price.unit_amount,
          currency: price.currency,
          recurring: price.recurring,
        });
        livePricesByProduct.set(productId, prices);
      }

      const liveProducts = stripeProducts.data.map((product) => {
        const metadata: Record<string, string> = { ...product.metadata };
        if (!metadata.tier) {
          const inferred = inferTierFromName(product.name);
          if (inferred) metadata.tier = inferred;
        }
        return {
          id: product.id,
          name: product.name,
          description: product.description,
          metadata,
          prices: livePricesByProduct.get(product.id) ?? [],
        };
      });
      return res.json({ products: liveProducts, source: "live" });
    } catch (error: any) {
      console.error("Failed to list Stripe products:", error.message);
      return res.status(503).json({
        products: [],
        source: "unavailable",
        error: "Billing catalog is not configured on this server.",
      });
    }
  });

  app.get("/api/sales/ledger", async (req, res) => {
    if (!billingOwnerAuthorized(req)) {
      return res.status(401).json({ error: "Owner billing token required" });
    }
    try {
      const result = await db.execute(sql`
        SELECT id, merchant_id, action_type, customer, currency,
               subtotal_minor, tax_amount_minor, total_amount_minor,
               processor_fee_amount_minor, provider, approval_status,
               payment_status, payment_url, created_at
        FROM sales_action_packets
        ORDER BY created_at DESC
        LIMIT 100
      `);
      return res.json({ sales: result.rows, source: "verified_sales_action_ledger" });
    } catch (error) {
      return res.status(503).json({ error: "Sales ledger is unavailable. Confirm the sales-processing migration has been applied." });
    }
  });

  // Governed merchant sales workflow. Preview never contacts a payment provider.
  app.post("/api/sales/packets/preview", async (req, res) => {
    if (!billingOwnerAuthorized(req)) {
      return res.status(401).json({ error: "Owner billing token required" });
    }
    try {
      const packet = createSalesActionPacket(req.body);
      await db.execute(sql`
        INSERT INTO sales_action_packets (
          id, merchant_id, action_type, provider, customer, line_items, currency,
          subtotal_minor, tax_amount_minor, total_amount_minor,
          processor_fee_amount_minor, processor_fee_basis, approval_digest,
          approval_status, payment_status, packet
        ) VALUES (
          ${packet.packetId}::uuid, ${packet.merchantId}, ${packet.actionType},
          ${packet.provider}, ${JSON.stringify(packet.customer)}::jsonb,
          ${JSON.stringify(packet.lineItems)}::jsonb, ${packet.currency},
          ${packet.subtotalMinor}, ${packet.taxAmountMinor}, ${packet.totalAmountMinor},
          ${packet.processorFeeAmountMinor}, ${packet.processorFeeBasis},
          ${packet.approvalDigest}, 'pending_owner_approval', 'not_created',
          ${JSON.stringify(packet)}::jsonb
        )
      `);
      return res.status(201).json({ packet, executionStarted: false });
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      return res.status(400).json({ error: error instanceof Error ? error.message : "Sales preview failed." });
    }
  });

  // Approval is bound to the exact preview digest and a separately authenticated owner.
  app.post("/api/sales/packets/:packetId/approve-and-send", async (req, res) => {
    if (!billingOwnerAuthorized(req)) {
      return res.status(401).json({ error: "Owner billing token required" });
    }
    const approvalSchema = z.object({
      approvalDigest: z.string().regex(/^[a-f0-9]{64}$/),
    }).strict();
    try {
      const { approvalDigest } = approvalSchema.parse(req.body);
      const selected = await db.execute(sql`
        SELECT packet, approval_status
        FROM sales_action_packets
        WHERE id = ${req.params.packetId}::uuid
        LIMIT 1
      `);
      const row = selected.rows[0] as { packet: SalesActionPacket; approval_status: string } | undefined;
      if (!row) return res.status(404).json({ error: "Sales packet not found." });
      if (row.approval_status !== "pending_owner_approval") {
        return res.status(409).json({ error: "Sales packet is no longer awaiting approval." });
      }
      const packet = row.packet;
      assertSalesPacketApproval(packet, approvalDigest);
      if (packet.actionType !== "generate_payment_link") {
        return res.status(409).json({ error: "This action type is preview-only in this release; no provider action was attempted." });
      }
      if (packet.provider !== "stripe") {
        return res.status(501).json({ error: "The selected provider adapter is not configured for live sales execution." });
      }
      if (!packet.customer.email) {
        return res.status(400).json({ error: "A customer email is required for the initial Stripe payment-link workflow." });
      }

      const claimed = await db.execute(sql`
        UPDATE sales_action_packets
        SET approval_status = 'execution_in_progress', updated_at = NOW()
        WHERE id = ${packet.packetId}::uuid AND approval_status = 'pending_owner_approval'
        RETURNING id
      `);
      if (claimed.rows.length !== 1) {
        return res.status(409).json({ error: "This packet was already approved or claimed." });
      }

      try {
        const stripe = await getUncachableStripeClient();
        const baseUrl = `${req.protocol}://${req.get("host")}`;
        const lineItems = packet.lineItems.map((item) => ({
          price_data: {
            currency: packet.currency.toLowerCase(),
            product_data: { name: item.description, metadata: { sku: item.sku } },
            unit_amount: item.unitPriceMinor,
          },
          quantity: item.quantity,
        }));
        if (packet.taxAmountMinor > 0) {
          lineItems.push({
            price_data: {
              currency: packet.currency.toLowerCase(),
              product_data: { name: "Sales tax", metadata: { sku: "sales-tax" } },
              unit_amount: packet.taxAmountMinor,
            },
            quantity: 1,
          });
        }
        const session = await stripe.checkout.sessions.create({
          mode: "payment",
          customer_email: packet.customer.email,
          line_items: lineItems,
          metadata: { sale_packet_id: packet.packetId, merchant_id: packet.merchantId },
          payment_intent_data: {
            metadata: { sale_packet_id: packet.packetId, merchant_id: packet.merchantId },
          },
          success_url: `${baseUrl}/payments.html?status=processing&packet=${packet.packetId}`,
          cancel_url: `${baseUrl}/payments.html?status=canceled&packet=${packet.packetId}`,
        }, { idempotencyKey: `dreamco-sales-${packet.packetId}` });

        await db.execute(sql`
          UPDATE sales_action_packets
          SET approval_status = 'payment_link_created',
              payment_status = 'pending',
              provider_reference = ${session.id},
              payment_url = ${session.url},
              updated_at = NOW()
          WHERE id = ${packet.packetId}::uuid
        `);
        await db.execute(sql`
          INSERT INTO sales_action_events (packet_id, provider, provider_event_id, event_type, event_status, amount_minor, currency, evidence)
          VALUES (${packet.packetId}::uuid, 'stripe', ${`created:${session.id}`}, 'checkout.session.created', 'pending', ${packet.totalAmountMinor}, ${packet.currency}, ${JSON.stringify({ sessionId: session.id, approvalDigest })}::jsonb)
          ON CONFLICT (provider_event_id) DO NOTHING
        `);
        return res.status(201).json({
          packetId: packet.packetId,
          approvalStatus: "payment_link_created",
          paymentStatus: "pending",
          paymentUrl: session.url,
          message: "Payment link created after owner approval. Revenue remains pending until a verified provider webhook confirms payment.",
        });
      } catch (error) {
        await db.execute(sql`
          UPDATE sales_action_packets
          SET approval_status = 'execution_failed', updated_at = NOW()
          WHERE id = ${packet.packetId}::uuid AND approval_status = 'execution_in_progress'
        `);
        throw error;
      }
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      return res.status(400).json({ error: error instanceof Error ? error.message : "Sales approval failed." });
    }
  });

  // Cached so that this public status route cannot be used to flood the Stripe API.
  let checkoutAvailability: { expiresAt: number; value: ReturnType<typeof resolveCheckoutAvailability> } | null = null;
  app.get("/api/stripe/checkout-availability", async (req, res) => {
    if (!checkoutAvailability || checkoutAvailability.expiresAt <= Date.now()) {
      const value = resolveCheckoutAvailability({
        configuredPublicUrl: process.env.PUBLIC_APP_URL,
        nodeEnv: process.env.NODE_ENV,
        developmentFallbackOrigin: `${req.protocol}://${req.get("host")}`,
        configuredPriceIds: process.env.BUDDY_STRIPE_CHECKOUT_PRICE_IDS,
      }, async (priceId) => (await getUncachableStripeClient()).prices.retrieve(priceId, { expand: ["product"] }));
      checkoutAvailability = { expiresAt: Date.now() + 5 * 60_000, value };
    }
    res.set("Cache-Control", "no-store").json(await checkoutAvailability.value);
  });

  const stripeCheckoutRateLimit = rateLimit({
    windowMs: 60_000,
    limit: 5,
    standardHeaders: true,
    legacyHeaders: false,
  });
  app.post("/api/stripe/checkout", stripeCheckoutRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    const decision = authorizeCheckoutRequest({
      body: req.body,
      ownerId: identity?.ownerId,
      sameOrigin: isSameOriginRequest(req),
      requestOrigin: req.get("origin"),
      configuredPublicUrl: process.env.PUBLIC_APP_URL,
      nodeEnv: process.env.NODE_ENV,
      developmentFallbackOrigin: `${req.protocol}://${req.get("host")}`,
      configuredPriceIds: process.env.BUDDY_STRIPE_CHECKOUT_PRICE_IDS,
    });
    if (!decision.ok) {
      return res.status(decision.status).json({
        error: decision.status === 401 ? "Sign in before starting checkout."
          : decision.status === 503 ? "Checkout is not configured."
          : "Checkout request rejected.",
        code: decision.code,
      });
    }
    try {
      const stripe = await getUncachableStripeClient();
      const result = await createAuthorizedCheckout(decision, {
        retrievePrice: (priceId) => stripe.prices.retrieve(priceId, { expand: ["product"] }),
        retrieveProduct: (productId) => stripe.products.retrieve(productId),
        createSession: (input) => stripe.checkout.sessions.create(input),
      });
      if (!result) return res.status(400).json({ error: "The selected price is not an active published DreamCo subscription tier." });
      return res.json(result);
    } catch {
      return res.status(502).json({ error: "Checkout could not be prepared." });
    }
  });

  app.get("/api/stripe/subscription-status", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      let hasActiveSubscription = false;
      let tier: string | null = null;

      // Try DB first — join through subscription_items → prices → products to get tier metadata
      try {
        const result = await db.execute(sql`
          SELECT s.id, p.metadata
          FROM stripe.subscriptions s
          LEFT JOIN stripe.subscription_items si ON si.subscription = s.id
          LEFT JOIN stripe.prices pr ON pr.id = si.price
          LEFT JOIN stripe.products p ON p.id = pr.product
          WHERE s.status IN ('active', 'trialing')
          ORDER BY s.created DESC
          LIMIT 1
        `);

        if (result.rows.length > 0) {
          hasActiveSubscription = true;
          const row = result.rows[0] as any;
          const metadata = typeof row.metadata === "string" ? JSON.parse(row.metadata) : row.metadata;
          tier = metadata?.tier ?? null;
        }
      } catch {
        // DB join failed (tables may not exist yet), fall through to live API
      }

      if (!hasActiveSubscription) {
        // Fall back to live Stripe API in case DB sync hasn't populated yet
        try {
          const stripe = await getUncachableStripeClient();

          // Check if a customer email was stored from a previous restore operation
          let customerEmail: string | null = null;
          try {
            const stored = await storage.getSetting("stripe_customer_email");
            if (stored && typeof stored.value === "string" && stored.value.includes("@")) {
              customerEmail = stored.value;
            }
          } catch { /* ignore */ }

          let subs;
          if (customerEmail) {
            // Look up the specific customer by email first, then list their subscriptions
            const customers = await stripe.customers.list({ email: customerEmail, limit: 1 });
            if (customers.data.length > 0) {
              subs = await stripe.subscriptions.list({
                customer: customers.data[0].id,
                status: "active",
                limit: 1,
                expand: ["data.items.data.price.product"],
              });
            }
          }

          if (!subs || subs.data.length === 0) {
            subs = await stripe.subscriptions.list({
              status: "active",
              limit: 1,
              expand: ["data.items.data.price.product"],
            });
          }

          if (subs.data.length > 0) {
            hasActiveSubscription = true;
            const sub = subs.data[0];
            const item = sub.items?.data?.[0];
            const product = item?.price?.product as any;
            tier = product?.metadata?.tier ?? null;
          }
        } catch {
          // Live API also failed — return no subscription
        }
      }

      res.json({ hasActiveSubscription, tier });
    } catch (error: any) {
      console.error("Subscription status error:", error.message);
      res.json({ hasActiveSubscription: false, tier: null });
    }
  });

  app.post("/api/stripe/restore-subscription", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { email } = req.body;
      if (!email || typeof email !== "string" || !email.includes("@")) {
        return res.status(400).json({ error: "A valid email address is required" });
      }

      const stripe = await getUncachableStripeClient();

      // Find Stripe customer by email
      const customers = await stripe.customers.list({ email: email.trim().toLowerCase(), limit: 5 });
      if (customers.data.length === 0) {
        return res.status(404).json({ error: "No Stripe account found for that email address" });
      }

      // Check each matching customer for an active subscription
      let hasActiveSubscription = false;
      let tier: string | null = null;
      let resolvedCustomerId: string | null = null;

      for (const customer of customers.data) {
        const subs = await stripe.subscriptions.list({
          customer: customer.id,
          status: "active",
          limit: 1,
          expand: ["data.items.data.price.product"],
        });
        if (subs.data.length > 0) {
          hasActiveSubscription = true;
          resolvedCustomerId = customer.id;
          const sub = subs.data[0];
          const item = sub.items?.data?.[0];
          const product = item?.price?.product as any;
          tier = product?.metadata?.tier ?? null;
          break;
        }
        // Also check trialing
        const trialSubs = await stripe.subscriptions.list({
          customer: customer.id,
          status: "trialing",
          limit: 1,
          expand: ["data.items.data.price.product"],
        });
        if (trialSubs.data.length > 0) {
          hasActiveSubscription = true;
          resolvedCustomerId = customer.id;
          const sub = trialSubs.data[0];
          const item = sub.items?.data?.[0];
          const product = item?.price?.product as any;
          tier = product?.metadata?.tier ?? null;
          break;
        }
      }

      if (!hasActiveSubscription) {
        return res.status(404).json({ error: "No active subscription found for that email address" });
      }

      // Persist the customer email server-side so subscription status survives browser data clearing
      await storage.upsertSetting("stripe_customer_email", email.trim().toLowerCase());
      if (resolvedCustomerId) {
        await storage.upsertSetting("stripe_customer_id", resolvedCustomerId);
      }

      res.json({ hasActiveSubscription, tier });
    } catch (error: any) {
      console.error("Restore subscription error:", error.message);
      res.status(500).json({ error: "Failed to look up subscription" });
    }
  });

  app.post("/api/stripe/portal", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      let publicOrigin: string;
      try {
        const configured = new URL(process.env.PUBLIC_APP_URL ?? "");
        if (
          configured.protocol !== "https:" ||
          !configured.host ||
          configured.pathname !== "/" ||
          configured.search ||
          configured.hash ||
          configured.username ||
          configured.password
        ) throw new Error("invalid public origin");
        publicOrigin = configured.origin;
      } catch {
        return res.status(503).json({
          error: "Billing portal is unavailable until PUBLIC_APP_URL is configured as the canonical HTTPS origin.",
          code: "public_app_url_not_configured",
        });
      }
      let customerId: string | null = null;

      try {
        const stored = await storage.getSetting("stripe_customer_id");
        if (stored && typeof stored.value === "string" && stored.value.startsWith("cus_")) {
          customerId = stored.value;
        }
      } catch { /* ignore */ }

      if (!customerId) {
        return res.status(404).json({ error: "No owner billing customer is stored" });
      }

      const stripe = await getUncachableStripeClient();
      const session = await stripe.billingPortal.sessions.create({
        customer: customerId,
        return_url: `${publicOrigin}/pricing`,
      });

      res.json({ url: session.url });
    } catch (error: any) {
      console.error("Portal error:", error.message);

      // Stripe not configured at all (missing keys)
      const msg: string = error?.message ?? "";
      if (msg.includes("Stripe not configured") || msg.includes("connection not found")) {
        return res.status(503).json({
          error: "Stripe is not configured on this server.",
          detail: "Add STRIPE_SECRET_KEY and STRIPE_PUBLISHABLE_KEY as environment secrets to enable billing.",
          code: "stripe_not_configured",
        });
      }

      // Stripe billing portal not set up in the Dashboard
      if (
        error?.type === "invalid_request_error" &&
        (msg.toLowerCase().includes("no configuration") ||
          msg.toLowerCase().includes("portal") ||
          msg.toLowerCase().includes("billing portal"))
      ) {
        return res.status(422).json({
          error: "Billing Portal is not enabled in your Stripe Dashboard.",
          detail: "Go to stripe.com/dashboard → Settings → Billing → Customer portal and activate it.",
          code: "portal_not_configured",
        });
      }

      // Stripe API key invalid / authentication failure
      if (error?.type === "authentication_error" || error?.statusCode === 401) {
        return res.status(503).json({
          error: "Stripe authentication failed.",
          detail: "Check that your STRIPE_SECRET_KEY secret is correct and has not expired.",
          code: "stripe_auth_error",
        });
      }

      res.status(500).json({
        error: "Failed to open billing portal.",
        detail: msg || "An unexpected error occurred. Please try again.",
        code: "portal_error",
      });
    }
  });

  const upload = multer({
    storage: multer.memoryStorage(),
    limits: { fileSize: 500 * 1024, files: 20 },
  });

  app.post("/api/batch/process", ownerMutationRateLimit, upload.array("files", 20), async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const files = req.files as Express.Multer.File[] | undefined;
      const { instruction, language, mode } = req.body;

      if (!instruction && (!files || files.length === 0)) {
        return res.status(400).json({ error: "Provide files or an instruction" });
      }

      res.setHeader("Content-Type", "text/event-stream");
      res.setHeader("Cache-Control", "no-cache");
      res.setHeader("Connection", "keep-alive");

      const sendEvent = (event: { type: string; [key: string]: unknown }) => {
        res.write(`data: ${JSON.stringify(event)}\n\n`);
      };

      let items: Array<{ name: string; content: string; type: string }> = [];

      if (files && files.length > 0) {
        items = files.map((f) => ({
          name: f.originalname,
          content: f.buffer.toString("utf-8").slice(0, 8000),
          type: f.mimetype || "text/plain",
        }));
      } else if (instruction) {
        const chunks = splitLongRequest(instruction, 2000);
        items = chunks.map((chunk, i) => ({
          name: `Part ${i + 1} of ${chunks.length}`,
          content: chunk,
          type: "text/request",
        }));
      }

      const batchInstruction = instruction || "Analyze and process this file. Provide a summary, key findings, and any suggestions for improvement.";

      await batchProcessWithSSE(
        items,
        async (item) => {
          const isDataFile = item.name.endsWith(".csv") || item.name.endsWith(".json") || item.name.endsWith(".tsv");
          const isCodeFile = /\.(ts|tsx|js|jsx|py|go|rs|java|kt|swift|cpp|cs|rb|php|sol|sql)$/i.test(item.name);

          let systemMsg = "";
          if (isDataFile) {
            systemMsg = `You are a data analyst AI. Process this ${item.name} data file. ${batchInstruction}. Be concise and actionable.`;
          } else if (isCodeFile) {
            systemMsg = `You are a senior code reviewer AI. Review this ${language || "code"} file named "${item.name}". ${batchInstruction}. Be concise.`;
          } else if (item.type === "text/request") {
            systemMsg = `You are DreamCodeLab's AI assistant. Complete this part of a larger request in ${language || "TypeScript"}. Be thorough and provide complete code/output.`;
          } else {
            systemMsg = `You are DreamCodeLab's AI assistant. Process this content from "${item.name}". ${batchInstruction}. Be concise.`;
          }

          const response = await openai.chat.completions.create({
            model: "gpt-4.1-mini",
            messages: [
              { role: "system", content: systemMsg },
              { role: "user", content: item.content },
            ],
            max_completion_tokens: 8192,
          });

          return response.choices[0]?.message?.content || "No output";
        },
        sendEvent,
        { retries: 3, minTimeout: 2000 }
      );

      res.end();
    } catch (error: any) {
      console.error("Batch process error:", error.message);
      if (!res.headersSent) {
        res.status(500).json({ error: "Batch processing failed" });
      } else {
        res.write(`data: ${JSON.stringify({ type: "error", message: error.message })}\n\n`);
        res.end();
      }
    }
  });

  function splitLongRequest(text: string, maxChunkSize: number): string[] {
    if (text.length <= maxChunkSize) return [text];
    const chunks: string[] = [];
    const paragraphs = text.split(/\n\n+/);
    let current = "";

    for (const para of paragraphs) {
      if (current.length + para.length + 2 > maxChunkSize && current.length > 0) {
        chunks.push(current.trim());
        current = "";
      }
      if (para.length > maxChunkSize) {
        if (current) { chunks.push(current.trim()); current = ""; }
        for (let i = 0; i < para.length; i += maxChunkSize) {
          chunks.push(para.slice(i, i + maxChunkSize));
        }
      } else {
        current += (current ? "\n\n" : "") + para;
      }
    }
    if (current.trim()) chunks.push(current.trim());
    return chunks.length > 0 ? chunks : [text];
  }

  const codeRunLimiter = new Map<string, number>();
  const CODE_MAX_LENGTH = 10000;
  const PROMPT_MAX_LENGTH = 1000;
  const RATE_LIMIT_MS = 3000;

  app.post("/api/code/run", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { code, language, prompt } = req.body;
      if (!code && !prompt) {
        return res.status(400).json({ error: "code or prompt is required" });
      }

      if (code && typeof code === "string" && code.length > CODE_MAX_LENGTH) {
        return res.status(400).json({ error: `Code must be under ${CODE_MAX_LENGTH} characters` });
      }
      if (prompt && typeof prompt === "string" && prompt.length > PROMPT_MAX_LENGTH) {
        return res.status(400).json({ error: `Prompt must be under ${PROMPT_MAX_LENGTH} characters` });
      }

      const clientIp = req.ip || "unknown";
      const lastCall = codeRunLimiter.get(clientIp) || 0;
      if (Date.now() - lastCall < RATE_LIMIT_MS) {
        return res.status(429).json({ error: "Please wait a moment before running again" });
      }
      codeRunLimiter.set(clientIp, Date.now());

      res.setHeader("Content-Type", "text/event-stream");
      res.setHeader("Cache-Control", "no-cache");
      res.setHeader("Connection", "keep-alive");

      const systemPrompt = prompt && !code
        ? `You are DreamCodeLab's AI coding assistant. The user wants you to generate code. Generate clean, production-ready code in ${language || "TypeScript"}. Respond with ONLY the code, no explanations. After the code block, add a separator "---OUTPUT---" followed by what the expected output would be if this code were run.`
        : `You are DreamCodeLab's AI code execution engine. The user has written code in ${language || "TypeScript"}. Analyze and simulate running this code. First, check for any syntax errors or issues. Then simulate the execution and provide the output. Format your response as:
---ANALYSIS---
Brief analysis of the code (1-2 sentences)
---OUTPUT---
The simulated output of running this code (show exactly what would print/return)
---SUGGESTIONS---
Any improvements or fixes (optional, 1-2 bullet points max)`;

      const userMessage = prompt && !code
        ? `Generate ${language || "TypeScript"} code for: ${prompt}`
        : `Run this ${language || "TypeScript"} code:\n\`\`\`\n${code}\n\`\`\``;

      const stream = await openai.chat.completions.create({
        model: "gpt-4.1-mini",
        messages: [
          { role: "system", content: systemPrompt },
          { role: "user", content: userMessage },
        ],
        stream: true,
        max_completion_tokens: 8192,
      });

      for await (const chunk of stream) {
        const content = chunk.choices[0]?.delta?.content;
        if (content) {
          res.write(`data: ${JSON.stringify({ content })}\n\n`);
        }
      }
      res.write(`data: ${JSON.stringify({ done: true })}\n\n`);
      res.end();
    } catch (error: any) {
      console.error("Code run error:", error.message);
      if (!res.headersSent) {
        res.status(500).json({ error: "Code execution failed" });
      } else {
        res.write(`data: ${JSON.stringify({ error: error.message })}\n\n`);
        res.end();
      }
    }
  });

  // ===== PLATFORM CONNECTIONS =====
  app.get("/api/platform-connections", ownerReadRateLimit, ownerReadMiddleware, async (_req, res) => {
    const connections = await storage.listPlatformConnections();
    res.json(connections.map(toPublicConnection));
  });

  const createConnectionPlan = async (req: Request, res: Response) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Connection planning is locked by the kill switch" });
    }
    const parsed = connectionPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    const connection = await storage.createPlatformConnection(toStoredConnection(parsed.data));
    return res.status(201).json(toPublicConnection(connection));
  };

  app.post("/api/platform-connections", ownerMutationRateLimit, ownerActionMiddleware, createConnectionPlan);
  app.post("/api/connections", ownerMutationRateLimit, ownerActionMiddleware, createConnectionPlan);

  app.post("/api/buddy/device-actions/plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Device action planning is locked by the kill switch" });
    }
    const parsed = deviceActionPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    res.status(201).json(createDeviceActionPlan(parsed.data));
  });

  const buddyArenaGatewayRateLimit = rateLimit({
    windowMs: 60_000,
    limit: 30,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });

  app.get("/api/buddy/arena/telemetry", buddyArenaGatewayRateLimit, (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    res.setHeader("Cache-Control", "no-store");
    try {
      const snapshot = readArenaTelemetrySnapshot();
      if (snapshot.status !== "evidence_available") {
        return res.status(503).json({
          ...snapshot,
          reason: "arena_evidence_not_available",
        });
      }
      return res.json(snapshot);
    } catch {
      return res.status(503).json({
        schema: "dreamco.language_arena_leaderboard.v1",
        status: "not_available",
        reason: "arena_telemetry_artifact_missing_or_invalid",
        freshness: "unavailable",
        live_database_connected: false,
        production_ready: false,
        challenges: [],
      });
    }
  });

  app.post("/api/buddy/code/dispatch", buddyArenaGatewayRateLimit, (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    if (!isSameOriginRequest(req)) {
      return res.status(403).json({ message: "A same-origin request is required." });
    }
    const parsed = buddyCodeDispatchRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    res.setHeader("Cache-Control", "no-store");
    try {
      const plan = buildCodeDispatchPlan(parsed.data);
      const statusCode = plan.reason === "unknown_capability"
        ? 404
        : plan.status === "approval_required"
          ? 428
          : 409;
      return res.status(statusCode).json(plan);
    } catch {
      return res.status(503).json({
        schema: "dreamco.buddy_code_dispatch_plan.v1",
        status: "blocked",
        dispatch_performed: false,
        target_repository: null,
        capability_id: parsed.data.capability_id,
        task_id: parsed.data.task_id,
        runtime_verified: false,
        current_state: null,
        registry_status: null,
        reason: "specialist_registry_unavailable_or_invalid",
        next_gate: "restore_and_verify_the_canonical_specialist_registry",
      });
    }
  });

  app.get("/api/buddy/model-benchmarks/catalog-audit", buddyModelRouteGate("catalog"), (_req, res) => {
    res.json(runModelCatalogAudit());
  });

  app.get("/api/buddy/models/encyclopedia", buddyModelRouteGate("catalog"), (_req, res) => {
    res.json(getModelBenchmarkEncyclopedia());
  });

  app.get("/api/buddy/models/connections", buddyModelRouteGate("catalog"), (_req, res) => {
    res.json(getModelSourceConnectionAudit());
  });

  app.get("/api/buddy/models/progress", buddyModelRouteGate("catalog"), (_req, res) => {
    res.json(getModelProgressCenter());
  });

  app.get("/api/buddy/resources/onboarding-catalog", (_req, res) => {
    res.json(getResourceOnboardingCatalog());
  });

  app.post("/api/buddy/resources/onboarding-plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Resource onboarding planning is locked by the kill switch" });
    }
    const parsed = resourceOnboardingPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createResourceOnboardingPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid resource onboarding request" });
    }
  });

  app.get("/api/buddy/models/progress", (_req, res) => {
    res.json(getModelProgressCenter());
  });

  // Durable per-account model routing preferences. Paid approval remains per request, never stored here.
  app.get("/api/buddy/models/preferences",
    rateLimit({ windowMs: 60_000, limit: 60, standardHeaders: true, legacyHeaders: false }),
    buddyModelRouteGate("preferences"),
    async (req, res) => {
      const identity = getAuthenticatedOAuthIdentity(req);
      if (!identity) return res.status(401).json({ message: "Authentication required" });
      try {
        const preferences = await getBuddyModelPreferences(identity.ownerId);
        res.setHeader("Cache-Control", "no-store, private");
        return res.json({ preferences, persistence: "postgres_owner_scoped", providerCallExecuted: false });
      } catch {
        return res.status(503).json({ message: "Model preferences are temporarily unavailable." });
      }
    });

  app.put("/api/buddy/models/preferences",
    rateLimit({ windowMs: 60_000, limit: 20, standardHeaders: true, legacyHeaders: false }),
    buddyModelRouteGate("preferences"),
    async (req, res) => {
      if (!isSameOriginRequest(req)) return res.status(403).json({ message: "Same-origin request required" });
      const identity = getAuthenticatedOAuthIdentity(req);
      if (!identity) return res.status(401).json({ message: "Authentication required" });
      try {
        const preferences = await saveBuddyModelPreferences(identity.ownerId, req.body);
        res.setHeader("Cache-Control", "no-store, private");
        return res.json({ preferences, persistence: "postgres_owner_scoped", providerCallExecuted: false });
      } catch (error) {
        if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
        if (error instanceof Error && error.message === "custom_route_requires_exact_model_or_provider") {
          return res.status(400).json({ message: error.message });
        }
        return res.status(503).json({ message: "Model preferences could not be saved." });
      }
    });

  app.get("/api/buddy/models/council", buddyModelRouteGate("selection"), (req, res) => {
    const parsed = modelCouncilRequestSchema.safeParse({
      taskCategory: req.query.taskCategory,
      mode: req.query.mode || "free",
      approvePaidModelsForThisRequest: req.query.approvePaidModelsForThisRequest === "true",
    });
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.json(selectModelCouncil(parsed.data, buddyModelAccessFrom(res)));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid model council" });
    }
  });

  app.get("/api/buddy/models/demand-ontology", buddyModelRouteGate("catalog"), (_req, res) => {
    res.json(getDemandOntology());
  });

  app.post("/api/buddy/models/demand-match", buddyModelRouteGate("selection"), async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Demand matching is locked by the kill switch" });
    }
    const parsed = demandModelMatchRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(matchDemandReasonToModels(parsed.data, process.env, buddyModelAccessFrom(res)));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid demand match" });
    }
  });

  app.post("/api/buddy/models/select", buddyModelRouteGate("selection"), async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Model selection planning is locked by the kill switch" });
    }
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    let savedPreferences: Awaited<ReturnType<typeof getBuddyModelPreferences>>;
    try {
      savedPreferences = await getBuddyModelPreferences(identity.ownerId);
    } catch {
      return res.status(503).json({ message: "Private model preferences are unavailable; selection is paused." });
    }
    const { strategy, ...storedSelectionPreferences } = savedPreferences;
    const parsed = buddyModelSelectionRequestSchema.safeParse({
      ...storedSelectionPreferences,
      routingStrategy: strategy,
      ...req.body,
    });
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(selectBuddyModelsForTask(parsed.data, process.env, buddyModelAccessFrom(res)));
    } catch (error) {
      if (error instanceof BuddyModelAccessError) return res.status(403).json({ error: error.message, code: error.code });
      throw error;
    }
  });

  app.post("/api/buddy/model-benchmarks/plan", buddyModelRouteGate("plan"), async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Model benchmark planning is locked by the kill switch" });
    }
    const parsed = modelBenchmarkPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createModelBenchmarkPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid benchmark plan" });
    }
  });

  app.post("/api/buddy/models/improvement-plan", buddyModelRouteGate("plan"), async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Model improvement planning is locked by the kill switch" });
    }
    const parsed = modelImprovementPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createModelImprovementPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid improvement plan" });
    }
  });

  app.get("/api/buddy/open-model-lab/catalog", buddyModelRouteGate("catalog"), (_req, res) => {
    res.json({
      ...OPEN_MODEL_CATALOG,
      liveModelsCalled: 0,
      sourceProjectsExecuted: 0,
    });
  });

  app.get("/api/buddy/open-core/catalog", (_req, res) => {
    res.json(OPEN_MODEL_CATALOG.buddy_open_core);
  });

  app.get("/api/buddy/open-core/learning-strategies", (_req, res) => {
    res.json({
      ...BUDDY_LEARNING_STRATEGIES,
      summary: {
        techniques: BUDDY_LEARNING_STRATEGIES.techniques.length,
        categories: new Set(BUDDY_LEARNING_STRATEGIES.techniques.map((item) => item.category)).size,
        failureControls: BUDDY_LEARNING_STRATEGIES.failure_controls.length,
        liveTrialsRun: 0,
      },
      trainingAdaptersImplemented: false,
    });
  });

  app.get("/api/buddy/expert-mode/catalog", (_req, res) => {
    res.json(BUDDY_EXPERT_MODE);
  });

  app.post("/api/buddy/expert-mode/sprint", (req, res) => {
    try {
      const request = expertSprintRequestSchema.parse(req.body);
      res.status(201).json(createBuddyExpertSprint(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Buddy Expert Mode sprint creation failed." });
    }
  });

  app.post("/api/buddy/expert-mode/evaluate", (req, res) => {
    try {
      const evidence = expertSprintEvidenceSchema.parse(req.body);
      res.status(200).json(evaluateBuddyExpertSprint(evidence));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Buddy Expert Mode evidence review failed." });
    }
  });

  app.post("/api/buddy/inventions/project", (req, res) => {
    try {
      const request = inventionProjectRequestSchema.parse(req.body);
      res.status(201).json(createBuddyInventionProject(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Buddy invention project creation failed." });
    }
  });

  app.post("/api/buddy/open-core/manifest", (req, res) => {
    try {
      const request = buddyOpenCoreManifestRequestSchema.parse(req.body);
      res.status(202).json(createBuddyOpenCoreManifest(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Buddy Open Core manifest failed." });
    }
  });

  app.post("/api/buddy/open-core/learning-evidence", (req, res) => {
    try {
      const request = buddyLearningEvidenceRequestSchema.parse(req.body);
      res.status(200).json(evaluateBuddyLearningEvidence(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Buddy learning evidence review failed." });
    }
  });

  app.post("/api/buddy/open-core/learning-study", (req, res) => {
    try {
      const request = buddyLearningStudyRequestSchema.parse(req.body);
      res.status(201).json(createBuddyLearningStudy(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Buddy learning study creation failed." });
    }
  });

  app.post("/api/buddy/open-core/learning-study/evaluate", (req, res) => {
    try {
      const request = buddyLearningStudyResultsSchema.parse(req.body);
      res.status(200).json(evaluateBuddyLearningStudy(request));
    } catch (error) {
      if (error instanceof z.ZodError) return res.status(400).json(zodValidationError(error));
      res.status(400).json({ error: error instanceof Error ? error.message : "Buddy learning study evaluation failed." });
    }
  });

  app.post("/api/buddy/open-model-lab/comparison-plan", buddyModelRouteGate("plan"), async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Open-model comparison planning is locked by the kill switch" });
    }
    const parsed = openModelComparisonRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createOpenModelComparisonPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid comparison plan" });
    }
  });

  app.post("/api/buddy/open-source/tracking-plan", async (req, res) => {
    const parsed = repositoryTrackingPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createRepositoryTrackingPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid repository tracking plan" });
    }
  });

  app.post("/api/buddy/open-source/sandbox-plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Open-source sandbox planning is locked by the kill switch" });
    }
    const parsed = openSourceSandboxPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createOpenSourceSandboxPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid sandbox plan" });
    }
  });

  app.get("/api/buddy/open-secure-ai-defense/catalog", (_req, res) => {
    res.json({
      ...OPEN_SECURE_AI_DEFENSE_CATALOG,
      liveCompanyConnections: 0,
      allianceMembershipClaimed: false,
    });
  });

  app.post("/api/buddy/open-secure-ai-defense/assessment", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Defense assessment planning is locked by the kill switch" });
    }
    const parsed = defenseAssessmentRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createDefenseAssessment(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid defense assessment" });
    }
  });

  app.post("/api/buddy/open-secure-ai-defense/authorized-security-review", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Authorized security review planning is locked by the kill switch" });
    }
    const parsed = defensiveSecurityReviewRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createDefensiveSecurityReviewPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid authorized security review" });
    }
  });

  app.post("/api/buddy/open-secure-ai-defense/github-profile-plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "GitHub profile planning is locked by the kill switch" });
    }
    const parsed = githubProfileConnectionPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createGitHubProfileConnectionPlan(parsed.data, {
        oauthClientIdConfigured: Boolean(process.env.GITHUB_OAUTH_CLIENT_ID),
        githubAppConfigured: Boolean(process.env.GITHUB_APP_ID),
        encryptedVaultConfigured: Boolean(process.env.BUDDY_SECRET_VAULT_URL),
      }));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid GitHub profile plan" });
    }
  });

  app.post("/api/buddy/open-secure-ai-defense/model-discovery-plan", buddyModelRouteGate("discovery_plan"), async (req, res) => {
    const parsed = modelDiscoveryPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createModelDiscoveryPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid model discovery plan" });
    }
  });

  app.post("/api/buddy/open-secure-ai-defense/upgrade-plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Open-source upgrade planning is locked by the kill switch" });
    }
    const parsed = openSourceUpgradePlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createOpenSourceUpgradePlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid upgrade plan" });
    }
  });

  app.post("/api/buddy/success/profile-plan", (req, res) => {
    const parsed = successProfileRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createSuccessProfilePlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid success profile" });
    }
  });

  app.post("/api/buddy/success/growth-plan", (req, res) => {
    const parsed = growthExperimentRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createGrowthExperimentPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid growth experiment" });
    }
  });

  app.post("/api/buddy/success/ontology-plan", (req, res) => {
    const parsed = ontologyPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createOntologyPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid ontology plan" });
    }
  });

  app.post("/api/buddy/success/intent", (req, res) => {
    const parsed = intentRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    return res.status(200).json(createIntentResult(parsed.data));
  });

  app.get("/api/buddy/divisions/production-registry", (_req, res) => {
    return res.json(buildDivisionProductionRegistry());
  });

  app.post("/api/buddy/divisions/daily-benchmark-plan", (req, res) => {
    const parsed = dailyDivisionBenchmarkRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createDailyDivisionBenchmarkPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid daily benchmark plan" });
    }
  });

  app.post("/api/buddy/divisions/capability-gap-plan", (req, res) => {
    const parsed = capabilityGapRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createCapabilityGapPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid capability gap plan" });
    }
  });

  app.get("/api/buddy/ai-organizations", (_req, res) => {
    try {
      return res.json(loadOrganizationIntelligenceRegistry());
    } catch (error) {
      return res.status(503).json({ error: error instanceof Error ? error.message : "Organization registry unavailable" });
    }
  });

  app.post("/api/buddy/ai-organizations/benchmark-plan", (req, res) => {
    const parsed = organizationBenchmarkPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createOrganizationBenchmarkPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid organization benchmark plan" });
    }
  });

  app.get("/api/buddy/repository-test-registry", (_req, res) => {
    try {
      return res.json(loadRepositoryTestRegistry());
    } catch (error) {
      return res.status(503).json({
        error: "Repository test registry is unavailable.",
        detail: error instanceof Error ? error.message : "unknown error",
      });
    }
  });

  app.post("/api/buddy/repository-test-plan", (req, res) => {
    const parsed = repositoryTestPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createRepositoryTestPlan(parsed.data, loadRepositoryTestRegistry()));
    } catch (error) {
      return res.status(400).json({
        error: error instanceof Error ? error.message : "Invalid repository test plan",
      });
    }
  });

  app.post("/api/buddy/task-discovery/plan", (req, res) => {
    const parsed = taskDiscoveryRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    return res.status(201).json(createTaskDiscoveryPlan(parsed.data));
  });

  app.post("/api/buddy/data/import-plan", (req, res) => {
    const parsed = dataImportPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createDataImportPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid data import plan" });
    }
  });

  app.post("/api/buddy/data/privacy-request-plan", (req, res) => {
    const parsed = privacyRightsPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createPrivacyRightsPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid privacy rights plan" });
    }
  });

  app.post("/api/buddy/data/package-plan", (req, res) => {
    const parsed = dataPackagePlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createDataPackagePlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid data package plan" });
    }
  });

  app.post("/api/buddy/memory/preferences-plan", (req, res) => {
    const parsed = memoryPreferencePlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createMemoryPreferencePlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid memory preference plan" });
    }
  });

  app.get("/api/buddy/connected-life/catalog", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "buddy-connected-life.json");
      return res.json(JSON.parse(readFileSync(path, "utf-8")));
    } catch (_error) {
      return res.status(503).json({ error: "Buddy Connected Life catalog is unavailable." });
    }
  });

  app.post("/api/buddy/apps/connection-plan", (req, res) => {
    const parsed = appConnectionPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createAppConnectionPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid app connection plan" });
    }
  });

  app.post("/api/buddy/apps/group-workflow-plan", (req, res) => {
    const parsed = appGroupWorkflowPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createAppGroupWorkflowPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid grouped app workflow" });
    }
  });

  app.post("/api/buddy/social/workspace-plan", (req, res) => {
    const parsed = socialWorkspacePlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createSocialWorkspacePlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid social workspace plan" });
    }
  });

  app.post("/api/buddy/finance/workspace-plan", (req, res) => {
    const parsed = financeWorkspacePlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createFinanceWorkspacePlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid finance workspace plan" });
    }
  });

  app.get("/api/buddy/practice/catalog", (_req, res) => {
    try {
      const path = resolve(process.cwd(), "config", "buddy-practice-lab.json");
      return res.json(JSON.parse(readFileSync(path, "utf-8")));
    } catch (_error) {
      return res.status(503).json({ error: "Buddy practice catalog is unavailable." });
    }
  });

  app.post("/api/buddy/practice/session-plan", (req, res) => {
    const parsed = practiceSessionRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    try {
      return res.status(201).json(createPracticeSessionPlan(parsed.data));
    } catch (error) {
      return res.status(400).json({ error: error instanceof Error ? error.message : "Invalid practice session" });
    }
  });

  app.post("/api/buddy/crypto/wallet-plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Crypto planning is locked by the kill switch" });
    }
    const parsed = cryptoWalletPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    return res.status(201).json(createCryptoWalletPlan(parsed.data));
  });

  app.post("/api/buddy/crypto/mining-plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Crypto planning is locked by the kill switch" });
    }
    const parsed = cryptoMiningPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    return res.status(201).json(createCryptoMiningPlan(parsed.data));
  });

  app.post("/api/buddy/crypto/dreamcoin-plan", async (req, res) => {
    const parsed = dreamCoinPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    return res.status(201).json(createDreamCoinPlan(parsed.data));
  });

  app.get("/api/buddy/government/resources", (_req, res) => {
    return res.json({
      schema: "dreamco.buddy_government_resource_catalog.v1",
      coverage: "US federal verified; other jurisdictions require official-source verification",
      resources: GOVERNMENT_RESOURCES,
    });
  });

  app.post("/api/buddy/government/plan", async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Government assistance planning is locked by the kill switch" });
    }
    const parsed = governmentResourcePlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    return res.status(201).json(createGovernmentResourcePlan(parsed.data));
  });

  app.patch("/api/platform-connections/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    if (!Number.isInteger(id) || id < 1) return res.status(400).json({ error: "Invalid connection id" });
    const parsed = connectionStatusUpdateSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    const conn = await storage.updatePlatformConnection(id, parsed.data);
    if (!conn) return res.status(404).json({ error: "Connection not found" });
    res.json(toPublicConnection(conn));
  });

  app.delete("/api/platform-connections/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    if (!Number.isInteger(id) || id < 1) return res.status(400).json({ error: "Invalid connection id" });
    await storage.deletePlatformConnection(id);
    res.json({ success: true, providerRevocationRequired: true });
  });

  app.post("/api/platform-connections/disconnect-all", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const connections = await storage.listPlatformConnections();
    for (const conn of connections) {
      await storage.deletePlatformConnection(conn.id);
    }
    res.json({
      success: true,
      localRecordsDeleted: connections.length,
      providerRevocationRequired: connections.length > 0,
    });
  });

  app.post("/api/signup-handoffs", publicSignupRateLimit, async (req, res) => {
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Signup handoffs are locked by the kill switch" });
    }
    const parsed = signupHandoffRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    res.status(201).json(createSignupHandoff(parsed.data));
  });

  app.post("/api/token-transfer-plans", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const killSwitch = await storage.getSetting("kill_switch");
    if ((killSwitch?.value as { enabled?: boolean } | undefined)?.enabled) {
      return res.status(423).json({ message: "Token transfers are locked by the kill switch" });
    }
    const parsed = tokenTransferPlanRequestSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    const plan = createPrivateTokenTransferPlan(parsed.data);
    res.status(201).json(toPublicTokenTransferPlan(plan));
  });

  // ===== KILL SWITCH =====
  app.get("/api/kill-switch", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const setting = await storage.getSetting("kill_switch");
    res.json({ enabled: (setting?.value as any)?.enabled ?? false, updatedAt: setting?.updatedAt });
  });

  app.post("/api/kill-switch", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const { enabled } = req.body;
    const setting = await storage.upsertSetting("kill_switch", { enabled: !!enabled, triggeredAt: new Date().toISOString() });
    res.json({ enabled: (setting.value as any)?.enabled ?? false, updatedAt: setting.updatedAt });
  });

  // ===== PLUGINS =====
  app.get("/api/plugins", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const allPlugins = await storage.listPlugins();
    const search = (req.query.search as string)?.toLowerCase();
    const category = req.query.category as string;
    let filtered = allPlugins;
    if (search) filtered = filtered.filter(p => p.name.toLowerCase().includes(search) || p.description.toLowerCase().includes(search));
    if (category && category !== "all") filtered = filtered.filter(p => p.category === category);
    res.json(filtered);
  });

  app.post("/api/plugins", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const parsed = insertPluginSchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    const plugin = await storage.createPlugin(parsed.data);
    res.json(plugin);
  });

  app.patch("/api/plugins/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    const plugin = await storage.updatePlugin(id, req.body);
    if (!plugin) return res.status(404).json({ error: "Plugin not found" });
    res.json(plugin);
  });

  app.post("/api/plugins/:id/download", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    const plugin = await storage.incrementPluginDownloads(id);
    if (!plugin) return res.status(404).json({ error: "Plugin not found" });
    res.json(plugin);
  });

  app.post("/api/plugins/:id/install", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    const plugin = await storage.updatePlugin(id, { installed: true });
    if (!plugin) return res.status(404).json({ error: "Plugin not found" });
    res.json(plugin);
  });

  app.post("/api/plugins/:id/uninstall", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    const plugin = await storage.updatePlugin(id, { installed: false });
    if (!plugin) return res.status(404).json({ error: "Plugin not found" });
    res.json(plugin);
  });

  app.delete("/api/plugins/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    await storage.deletePlugin(id);
    res.json({ success: true });
  });

  // ===== BOT MEMORY =====
  app.get("/api/bots/:botId/memory", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const botId = parseInt(req.params.botId as string);
    const memories = await storage.listBotMemory(botId);
    res.json(memories);
  });

  app.post("/api/bots/:botId/memory", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const botId = parseInt(req.params.botId as string);
    const parsed = insertBotMemorySchema.safeParse({ ...req.body, botId });
    if (!parsed.success) return res.status(400).json(zodValidationError(parsed.error));
    const mem = await storage.createBotMemory(parsed.data);
    res.json(mem);
  });

  app.delete("/api/bots/:botId/memory/:memId", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const memId = parseInt(req.params.memId as string);
    await storage.deleteBotMemory(memId);
    res.json({ success: true });
  });

  // ===== SYSTEM SNAPSHOTS (TIME CAPSULE) =====
  app.get("/api/snapshots", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const snapshots = await storage.listSystemSnapshots();
    res.json(snapshots);
  });

  app.post("/api/snapshots", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const bots = await storage.listBotProfiles();
      const tasks = await storage.listTasks();
      const settings: any[] = [];
      for (const key of ["autonomy_mode", "kill_switch"]) {
        const s = await storage.getSetting(key);
        if (s) settings.push(s);
      }
      const snapshot = await storage.createSystemSnapshot({
        name: req.body.name || `Snapshot ${new Date().toLocaleString()}`,
        description: req.body.description || "",
        snapshotData: { botCount: bots.length, taskCount: tasks.length, settings, timestamp: new Date().toISOString() },
        botCount: bots.length,
        taskCount: tasks.length,
        settingsCount: settings.length,
      });
      res.json(snapshot);
    } catch (err: any) {
      res.status(500).json({ error: err.message });
    }
  });

  app.delete("/api/snapshots/:id", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const id = parseInt(req.params.id as string);
    await storage.deleteSystemSnapshot(id);
    res.json({ success: true });
  });

  // ===== COST TRACKING =====
  app.get("/api/costs", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const events = await storage.listCostEvents(100);
    res.json(events);
  });

  app.get("/api/costs/summary", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const summary = await storage.getCostSummary();
    res.json(summary);
  });

  // ===== GITHUB SYNC =====
  app.get("/api/github/status", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      const { getRepoInfo, getPullRequests } = await import("./github-sync");
      const [repo, prs] = await Promise.all([getRepoInfo(), getPullRequests()]);
      res.json({ connected: true, repo: { name: repo.full_name, stars: repo.stargazers_count, forks: repo.forks_count, description: repo.description, url: repo.html_url, defaultBranch: repo.default_branch }, pullRequests: prs.map((pr: any) => ({ id: pr.number, title: pr.title, state: pr.state, url: pr.html_url, createdAt: pr.created_at, author: pr.user?.login })) });
    } catch (e: any) {
      // Try unauthenticated fetch for public repo info as fallback
      try {
        const r = await fetch("https://api.github.com/repos/DreamCo-Technologies/Dreamcobots", {
          headers: { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
        });
        if (r.ok) {
          const repo = await r.json();
          res.json({ connected: true, tokenValid: false, repo: { name: repo.full_name, stars: repo.stargazers_count, forks: repo.forks_count, description: repo.description, url: repo.html_url, defaultBranch: repo.default_branch }, pullRequests: [] });
          return;
        }
      } catch {
        console.warn("[github/status] unauthenticated public fallback failed");
      }
      // Return graceful 200 so frontend shows "offline" state rather than crashing
      res.json({ connected: false, error: e.message?.replace(/ghp_[a-zA-Z0-9]+|ghs_[a-zA-Z0-9]+/, "***") ?? "GitHub token not configured" });
    }
  });

  app.post("/api/github/sync", ownerActionRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { getSyncBranch, runAutoSync } = await import("./github-sync");
      const result = await runAutoSync();
      res.json({
        success: true,
        status: result.skipped ? "unchanged" : "updated",
        branch: getSyncBranch(),
        sha: result.sha,
        pushed: result.pushed,
        errors: result.errors.slice(0, 10),
        lastSync: new Date().toISOString(),
      });
    } catch (e: any) {
      res.status(403).json({ success: false, error: String(e.message || "GitHub sync failed").slice(0, 300) });
    }
  });

  app.post("/api/github/push-all", ownerActionRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { pushAllBotsToGitHub, pushFile, buildMasterReadme } = await import("./github-sync");
      const bots = await storage.listBotProfiles();
      const result = await pushAllBotsToGitHub(bots);
      const errors = [...result.errors];
      // Push the master README after all bot files; preserve any partial failure.
      try {
        await pushFile("README.md", buildMasterReadme(bots, result.byLang), "docs: update master README from Empire OS");
      } catch {
        errors.push("README update failed after bot files were processed");
        console.warn("[github/push-all] master README update failed");
      }
      res.json({ success: true, pushed: result.pushed, errors: errors.slice(0, 20), byLang: result.byLang, total: bots.length });
    } catch (e: any) {
      res.status(500).json({ success: false, error: e.message });
    }
  });

  app.post("/api/github/push-source", ownerActionRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { pushSourceCode } = await import("./github-sync");
      const result = await pushSourceCode();
      res.json({ success: true, pushed: result.pushed, sha: result.sha, errors: result.errors.slice(0, 10), skipped: result.skipped ?? false });
    } catch (e: any) {
      res.status(500).json({ success: false, error: e.message });
    }
  });

  // Auto-sync status + manual trigger
  app.get("/api/github/auto-sync", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      const { getAutoSyncStatus } = await import("./github-sync");
      res.json(getAutoSyncStatus());
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  app.post("/api/github/auto-sync", ownerActionRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const { runAutoSync } = await import("./github-sync");
      const result = await runAutoSync();
      res.json({ success: true, pushed: result.pushed, sha: result.sha, errors: result.errors.slice(0, 10), skipped: result.skipped ?? false });
    } catch (e: any) {
      res.status(500).json({ success: false, error: e.message });
    }
  });

  app.get("/api/github/contents", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      const { getRepoContents } = await import("./github-sync");
      const path = (req.query.path as string) ?? "";
      const contents = await getRepoContents(path);
      res.json(contents);
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  app.get("/api/github/classify", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    const { classifyBotLanguage } = await import("./github-sync");
    const bots = await storage.listBotProfiles();
    const classified = bots.map(b => ({ id: b.id, slug: b.slug, displayName: b.displayName, division: b.division, language: classifyBotLanguage(b) }));
    const summary = { python: classified.filter(b => b.language === "python").length, java: classified.filter(b => b.language === "java").length, typescript: classified.filter(b => b.language === "typescript").length, general: classified.filter(b => b.language === "general").length, total: classified.length };
    res.json({ summary, bots: classified });
  });

  // List workflows + recent runs for Live Dashboard tab
  app.get("/api/github/workflows", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      const { getToken } = await import("./github-sync");
      const token = getToken();
      const REPO = "DreamCo-Technologies/Dreamcobots";
      const headers = { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DreamCo-Empire-OS" };
      const [wfRes, runsRes] = await Promise.all([
        fetch(`https://api.github.com/repos/${REPO}/actions/workflows?per_page=50`, { headers }),
        fetch(`https://api.github.com/repos/${REPO}/actions/runs?per_page=20`, { headers }),
      ]);
      const [wfData, runsData] = await Promise.all([wfRes.json() as any, runsRes.json() as any]);
      res.json({
        workflows: (wfData.workflows ?? []).map((w: any) => ({ id: w.id, name: w.name, path: w.path, state: w.state, html_url: w.html_url })),
        runs: (runsData.workflow_runs ?? []).map((r: any) => ({ id: r.id, name: r.name, status: r.status, conclusion: r.conclusion, created_at: r.created_at, html_url: r.html_url, workflow_id: r.workflow_id })),
      });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // Get last completed Live Dashboard run with job results
  app.get("/api/github/last-dashboard-run", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      const { getToken } = await import("./github-sync");
      const token = getToken();
      const REPO = "DreamCo-Technologies/Dreamcobots";
      const DASHBOARD_WF_ID = 284581909;
      const headers = { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DreamCo-Empire-OS" };
      // Get last 5 runs of the dashboard workflow
      const runsRes = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${DASHBOARD_WF_ID}/runs?per_page=5&status=completed`, { headers });
      const runsData = await runsRes.json() as any;
      const runs = runsData.workflow_runs ?? [];
      if (runs.length === 0) return res.json({ run: null, jobs: [] });
      const lastRun = runs[0];
      // Get jobs for the last run
      const jobsRes = await fetch(`https://api.github.com/repos/${REPO}/actions/runs/${lastRun.id}/jobs?filter=all`, { headers });
      const jobsData = await jobsRes.json() as any;
      // Get artifacts for the last run
      const artRes = await fetch(`https://api.github.com/repos/${REPO}/actions/runs/${lastRun.id}/artifacts`, { headers });
      const artData = await artRes.json() as any;
      res.json({
        run: { id: lastRun.id, conclusion: lastRun.conclusion, created_at: lastRun.created_at, html_url: lastRun.html_url },
        jobs: (jobsData.jobs ?? []).map((j: any) => ({ id: j.id, name: j.name, conclusion: j.conclusion, status: j.status, started_at: j.started_at, completed_at: j.completed_at })),
        artifacts: (artData.artifacts ?? []).map((a: any) => ({ id: a.id, name: a.name, size_in_bytes: a.size_in_bytes, url: `https://github.com/${REPO}/actions/runs/${lastRun.id}/artifacts/${a.id}` })),
      });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // Trigger a workflow dispatch (Live Dashboard) — uses numeric ID for reliability
  app.post("/api/github/trigger-workflow", ownerActionRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const request = z.object({
        workflow: z.string().optional(),
        module: z.enum(["all", "buddy", "fleet", "resources", "website", "actions"]).default("all"),
      }).strict().parse(req.body ?? {});
      if (request.workflow && request.workflow !== "dreamco-live-dashboard.yml") {
        return res.status(403).json({ error: "Only the read-only DreamCo Live Dashboard workflow is allowed." });
      }
      const { getToken } = await import("./github-sync");
      const token = getToken();
      const REPO = "DreamCo-Technologies/Dreamcobots";
      const DASHBOARD_WF_ID = 284581909;
      const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${DASHBOARD_WF_ID}/dispatches`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DreamCo-Empire-OS" },
        body: JSON.stringify({ ref: "main", inputs: { module: request.module } }),
      });
      if (r.status === 204) {
        res.json({ success: true, message: "Workflow triggered — check GitHub Actions in ~2 minutes" });
      } else {
        const body = await r.json() as any;
        res.status(r.status).json({ success: false, error: body.message ?? "Unknown error" });
      }
    } catch (e: any) {
      res.status(500).json({ success: false, error: e.message });
    }
  });

  // ===== MODULE STATUS — 24-module command center status =====
  app.get("/api/modules/status", async (_req, res) => {
    const MODULES = [
      { id: "fleet", name: "Bot Fleet", path: "/bots", jobKeyword: "Fleet Scan", icon: "Bot", color: "blue" },
      { id: "buddy", name: "Buddy Bot", path: "/bots/buddy-bot", jobKeyword: "Buddy Bot", icon: "BrainCircuit", color: "violet" },
      { id: "divisions", name: "Divisions", path: "/divisions", jobKeyword: "Fleet Scan", icon: "Building2", color: "indigo" },
      { id: "deals", name: "Deal Analyzer", path: "/deals", jobKeyword: "deal-analyzer", icon: "Calculator", color: "emerald" },
      { id: "formulas", name: "Formula Vault", path: "/formulas", jobKeyword: "formula-vault", icon: "FlaskConical", color: "amber" },
      { id: "learning", name: "Learning Matrix", path: "/learning-matrix", jobKeyword: "learning-matrix", icon: "Brain", color: "cyan" },
      { id: "ai-leaders", name: "AI Leaders", path: "/ai-leaders", jobKeyword: "ai-leaders", icon: "Trophy", color: "yellow" },
      { id: "ai-models", name: "AI Models Hub", path: "/ai-models", jobKeyword: "ai-models", icon: "Cpu", color: "pink" },
      { id: "ecosystem", name: "AI Ecosystem", path: "/ecosystem", jobKeyword: "Global AI", icon: "Globe", color: "teal" },
      { id: "orchestration", name: "Orchestration", path: "/orchestration", jobKeyword: "orchestration", icon: "Network", color: "purple" },
      { id: "marketplace", name: "Marketplace", path: "/marketplace", jobKeyword: "marketplace", icon: "Store", color: "orange" },
      { id: "crypto", name: "Crypto", path: "/crypto", jobKeyword: "crypto", icon: "Wallet", color: "green" },
      { id: "payments", name: "Payments", path: "/payments", jobKeyword: "payments", icon: "CreditCard", color: "blue" },
      { id: "business", name: "Biz Launch", path: "/business", jobKeyword: "biz-launch", icon: "Rocket", color: "rose" },
      { id: "code-lab", name: "Code Lab", path: "/code-lab", jobKeyword: "code-lab", icon: "Code", color: "cyan" },
      { id: "loans", name: "Loans & Deals", path: "/loans", jobKeyword: "loans", icon: "Landmark", color: "lime" },
      { id: "debug", name: "Debug Intel", path: "/debug", jobKeyword: "debug-intel", icon: "Bug", color: "red" },
      { id: "revenue", name: "Revenue", path: "/revenue", jobKeyword: "revenue", icon: "TrendingUp", color: "green" },
      { id: "pricing", name: "Pricing", path: "/pricing", jobKeyword: "pricing", icon: "Tag", color: "violet" },
      { id: "connections", name: "Connections", path: "/connections", jobKeyword: "connections", icon: "Plug", color: "sky" },
      { id: "time-capsule", name: "Time Capsule", path: "/time-capsule", jobKeyword: "time-capsule", icon: "Clock", color: "slate" },
      { id: "costs", name: "Cost Tracking", path: "/costs", jobKeyword: "cost-tracking", icon: "DollarSign", color: "amber" },
      { id: "autonomy", name: "Autonomy", path: "/autonomy", jobKeyword: "autonomy", icon: "Zap", color: "yellow" },
      { id: "era-testing", name: "Era Testing", path: "/bot-activity", jobKeyword: "Era Testing", icon: "Activity", color: "indigo" },
    ];
    try {
      const { getToken } = await import("./github-sync");
      const token = getToken();
      const REPO = "DreamCo-Technologies/Dreamcobots";
      const DASHBOARD_WF_ID = 284581909;
      const headers = { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DreamCo-Empire-OS" };
      const runsRes = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${DASHBOARD_WF_ID}/runs?per_page=3&status=completed`, { headers });
      const runsData = await runsRes.json() as any;
      const lastRun = (runsData.workflow_runs ?? [])[0];
      let jobs: any[] = [];
      if (lastRun) {
        const jobsRes = await fetch(`https://api.github.com/repos/${REPO}/actions/runs/${lastRun.id}/jobs?filter=all`, { headers });
        const jobsData = await jobsRes.json() as any;
        jobs = jobsData.jobs ?? [];
      }
      const modules = MODULES.map(m => {
        const matchedJob = jobs.find((j: any) => j.name.toLowerCase().includes(m.jobKeyword.toLowerCase()));
        return {
          ...m,
          status: matchedJob ? (matchedJob.conclusion ?? matchedJob.status) : "unknown",
          jobName: matchedJob?.name ?? null,
          lastRunAt: lastRun?.created_at ?? null,
          runUrl: lastRun?.html_url ?? null,
        };
      });
      const passCount = modules.filter(m => m.status === "success").length;
      res.json({ modules, lastRunId: lastRun?.id, lastRunAt: lastRun?.created_at, lastRunUrl: lastRun?.html_url, overallHealth: Math.round((passCount / modules.length) * 100) });
    } catch (_e) {
      res.json({ modules: MODULES.map(m => ({ ...m, status: "unknown", jobName: null, lastRunAt: null, runUrl: null })), overallHealth: 0, offline: true });
    }
  });

  // ===== BOT BUILDER =====
  app.post("/api/bot-builder/generate", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const { libraries = [], name, division = "DreamCodeLab", description = "" } = req.body;
    if (!name) return res.status(400).json({ error: "name is required" });
    try {
      const prompt = `You are a DreamCo Empire OS bot architect. Generate a complete bot profile as JSON for a bot named "${name}" that specializes in: ${libraries.join(", ")}. Division: ${division}. Additional context: ${description}

Return ONLY valid JSON with this exact shape:
{
  "slug": "kebab-case-unique-slug",
  "displayName": "${name}",
  "division": "${division}",
  "category": "coding-library",
  "tier": "pro",
  "description": "2-3 sentence specialist description",
  "capabilities": ["10 specific capabilities as strings"],
  "systemPrompt": "Detailed system prompt paragraph for this specialist bot",
  "revenueModel": "SaaS subscription",
  "targetUsers": "target user description",
  "priceRange": "$99/mo"
}`;
      const completion = await openai.chat.completions.create({ model: "gpt-4.1-mini", messages: [{ role: "user", content: prompt }], response_format: { type: "json_object" }, max_completion_tokens: 1500 });
      const botData = JSON.parse(completion.choices[0].message.content ?? "{}");
      botData.status = "active";
      botData.traits = { division, category: "coding-library", tier: "pro", version: "1.0", engine: "GPT-4.1", autonomy: "full", libraries: libraries.join(",") };
      res.json({ success: true, bot: botData });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  app.post("/api/bot-builder/save", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    const { bot } = req.body;
    if (!bot?.slug) return res.status(400).json({ error: "bot with slug required" });
    try {
      const existing = await storage.getBotProfileBySlug(bot.slug);
      if (existing) {
        const updated = await storage.updateBotProfile(existing.id, bot);
        return res.json({ success: true, bot: updated, action: "updated" });
      }
      const created = await storage.createBotProfile(bot);
      res.json({ success: true, bot: created, action: "created" });
    } catch (e: any) {
      res.status(500).json({ error: e.message });
    }
  });

  // ===== TASK RESTART ENDPOINTS =====
  app.post("/api/tasks/restart-all", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const tasks = await storage.listTasks();
      let restarted = 0;
      for (const task of tasks) {
        await storage.updateTask(task.id, { status: "pending" });
        restarted++;
      }
      res.json({ success: true, restarted });
    } catch (e: any) {
      res.status(500).json({ success: false, error: e.message });
    }
  });

  app.post("/api/tasks/restart-failed", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const restarted = await storage.restartFailedTasks();
      res.json({ success: true, restarted: restarted.length, taskIds: restarted.map((task) => task.id) });
    } catch (e: any) {
      res.status(500).json({ success: false, error: e.message });
    }
  });

  app.post("/api/tasks/:id/restart", ownerMutationRateLimit, async (req, res) => {
    if (!requireOwnerAction(req, res)) return;
    try {
      const id = Number(req.params.id);
      const updated = await storage.updateTask(id, { status: "pending" });
      if (!updated) return res.status(404).json({ error: "Task not found" });
      res.json({ success: true, task: updated });
    } catch (e: any) {
      res.status(500).json({ success: false, error: e.message });
    }
  });

  // ===== GITHUB PULLS =====
  app.get("/api/github/pulls", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      const { getPullRequests, getRepoInfo } = await import("./github-sync");
      const [prs, repo] = await Promise.all([getPullRequests(), getRepoInfo()]);
      res.json({
        connected: true,
        repo: { name: repo.full_name, url: repo.html_url, defaultBranch: repo.default_branch, stars: repo.stargazers_count },
        pullRequests: prs.map((pr: any) => ({
          id: pr.number, title: pr.title, state: pr.state,
          url: pr.html_url, createdAt: pr.created_at, author: pr.user?.login,
          body: pr.body?.slice(0, 200), draft: pr.draft,
        })),
      });
    } catch (e: any) {
      // Fallback: unauthenticated for public repo
      try {
        const r = await fetch("https://api.github.com/repos/DreamCo-Technologies/Dreamcobots/pulls?state=all&per_page=20", {
          headers: { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
        });
        if (r.ok) {
          const prs = await r.json() as any[];
          res.json({ connected: true, tokenValid: false, pullRequests: prs.map((pr: any) => ({ id: pr.number, title: pr.title, state: pr.state, url: pr.html_url, createdAt: pr.created_at, author: pr.user?.login })) });
          return;
        }
      } catch {
        console.warn("[github/pull-requests] unauthenticated public fallback failed");
      }
      res.json({ connected: false, pullRequests: [], error: e.message });
    }
  });

  // ===== GITHUB REPO TREE =====
  app.get("/api/github/repo-tree", ownerReadRateLimit, async (req, res) => {
    if (!requireOwnerRead(req, res)) return;
    try {
      const { getToken } = await import("./github-sync");
      const token = getToken();
      const REPO = "DreamCo-Technologies/Dreamcobots";
      const r = await fetch(`https://api.github.com/repos/${REPO}/git/trees/main?recursive=1`, {
        headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
      });
      if (!r.ok) throw new Error(`GitHub ${r.status}`);
      const data = await r.json() as any;
      const tree = (data.tree ?? [])
        .filter((f: any) => f.type === "blob" && !f.path.startsWith(".git"))
        .slice(0, 300)
        .map((f: any) => ({ path: f.path, type: f.type, size: f.size, html_url: `https://github.com/${REPO}/blob/main/${f.path}` }));
      res.json({ tree, truncated: data.truncated, total: data.tree?.length ?? 0 });
    } catch (e: any) {
      // Unauthenticated fallback — list top-level contents
      try {
        const r = await fetch("https://api.github.com/repos/DreamCo-Technologies/Dreamcobots/contents/", {
          headers: { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" },
        });
        if (r.ok) {
          const contents = await r.json() as any[];
          res.json({ tree: contents.map((f: any) => ({ path: f.name, type: f.type === "dir" ? "tree" : "blob", size: f.size, html_url: f.html_url })), truncated: false, total: contents.length });
          return;
        }
      } catch {
        console.warn("[github/repo-tree] unauthenticated public fallback failed");
      }
      res.json({ tree: [], error: e.message });
    }
  });

  // ===== BOT ACTIVITY =====
  app.get("/api/bot-activity", conversationApiRateLimit, async (req, res) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ message: "Authentication required" });
    res.setHeader("Cache-Control", "no-store");
    const bots = await storage.listBotProfiles();
    const convs = await storage.listConversations(identity.ownerId);
    const botItems = await Promise.all(bots.slice(0, 100).map(async (bot) => {
      const memories = await storage.listBotMemory(bot.id).catch(() => []);
      const lastActive = memories[0]?.createdAt ?? null;
      return {
        id: bot.id,
        slug: bot.slug,
        displayName: bot.displayName,
        division: bot.division,
        tier: bot.tier,
        status: bot.status,
        memoryCount: memories.length,
        lastLearning: memories[0]?.value ?? null,
        lastActive: lastActive instanceof Date ? lastActive.toISOString() : lastActive,
      };
    }));
    const response: BotActivityResponse = {
      totalBots: bots.length,
      totalConversations: convs.length,
      bots: botItems,
    };
    res.json(response);
  });

  // ===== BOT RECOMMENDATIONS =====
  app.get("/api/bots/recommend", async (req, res) => {
    const context = (req.query.context as string)?.toLowerCase() || "";
    const bots = await storage.listBotProfiles();
    const keywords: Record<string, string[]> = {
      finance: ["finance", "money", "invest", "loan", "bank", "payment", "crypto", "trade"],
      sales: ["sales", "lead", "crm", "email", "marketing", "outreach", "pipeline"],
      "real-estate": ["real estate", "property", "house", "flip", "renovation", "mortgage"],
      gaming: ["game", "gaming", "play", "simulator", "build game"],
      coding: ["code", "develop", "build", "software", "website", "app", "program"],
      travel: ["travel", "trip", "flight", "hotel", "vacation", "booking"],
      production: ["produce", "production", "media", "video", "content", "film"],
      trade: ["trade", "import", "export", "supply chain", "logistics"],
      security: ["security", "protect", "hack", "cyber", "compliance"],
      data: ["data", "analytics", "report", "insight", "research"],
    };
    let bestCategory = "general";
    let bestScore = 0;
    for (const [cat, words] of Object.entries(keywords)) {
      const score = words.filter(w => context.includes(w)).length;
      if (score > bestScore) { bestCategory = cat; bestScore = score; }
    }
    const recommended = bots
      .filter(b => bestScore > 0 ? b.category === bestCategory || b.division.toLowerCase().includes(bestCategory) : true)
      .slice(0, 5)
      .map(b => ({ id: b.id, slug: b.slug, displayName: b.displayName, division: b.division, category: b.category, description: b.description, tier: b.tier }));
    res.json({ context, matchedCategory: bestCategory, recommendations: recommended });
  });

  // Money OS is exposed only through the authenticated same-origin owner proxy.
  registerMoneyOsProxyRoutes(app);

  // Register media provider routes after core policies are installed.
  registerOAuthLoginRoutes(app);
  registerGmailOAuthRoutes(app);
  registerImageRoutes(app);
  registerAudioRoutes(app);

  return httpServer;
}

import { sql } from "drizzle-orm";
import {
  pgTable,
  serial,
  text,
  integer,
  boolean,
  timestamp,
  jsonb,
  doublePrecision,
  index,
  uniqueIndex,
  unique,
  foreignKey,
  check,
} from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod";

export const DIVISIONS = [
  "DreamFinance",
  "DreamRealEstate",
  "DreamSalesPro",
  "DreamAIInfra",
  "DreamRetail",
  "DreamProServices",
  "DreamData",
  "DreamGlobal",
  "DreamAutomation",
  "DreamEmpire",
  "DreamContent",
  "DreamTrade",
  "DreamFlow",
  "DreamMarket",
  "CommandCore",
  "GameTitan",
  "DreamInfluence",
  "DreamDecision",
  "DreamOps",
  "DreamPlanetary",
  "DreamEntFinance",
  "DreamCustIntel",
  "DreamLegal",
  "DreamCyber",
  "DreamHealth",
  "DreamEducation",
  "DreamConstruction",
  "DreamTransport",
  "DreamFood",
  "DreamScience",
  "DreamArts",
  "DreamProtection",
  "DreamAgriculture",
  "DreamMaintenance",
  "DreamProduction",
  "DreamSocial",
  "DreamAdmin",
  "DreamCrypto",
  "DreamPayments",
  "DreamBizLaunch",
  "DreamCodeLab",
  "DreamLoans",
  "DreamPersonalCare",
  "DreamMilitary",
  "DreamAgents",
] as const;

export type Division = (typeof DIVISIONS)[number];

export const AUTONOMY_MODES = [
  "guided",
  "semi-autonomous",
  "full-autonomy",
] as const;

export type AutonomyMode = (typeof AUTONOMY_MODES)[number];

export const BOT_TIERS = [
  "free",
  "pro",
  "enterprise",
  "elite",
] as const;

export type BotTier = (typeof BOT_TIERS)[number];

export const conversations = pgTable("conversations", {
  id: serial("id").primaryKey(),
  // Nullable only for legacy ownerless rows. New application writes always require
  // a verified OAuth owner ID; legacy rows remain inaccessible until safely resolved.
  ownerId: text("owner_id"),
  title: text("title").notNull(),
  createdAt: timestamp("created_at").default(sql`CURRENT_TIMESTAMP`).notNull(),
}, (table) => ({
  ownerCreatedAtIdx: index("conversations_owner_created_at_idx").on(table.ownerId, table.createdAt.desc()),
  idOwnerUnique: unique("conversations_id_owner_uidx").on(table.id, table.ownerId),
}));

export const messages = pgTable("messages", {
  id: serial("id").primaryKey(),
  conversationId: integer("conversation_id")
    .notNull()
    .references(() => conversations.id, { onDelete: "cascade" }),
  role: text("role").notNull(),
  content: text("content").notNull(),
  createdAt: timestamp("created_at").default(sql`CURRENT_TIMESTAMP`).notNull(),
});


export const CONVERSATION_TURN_STATUSES = ["pending", "streaming", "completed", "failed", "cancelled"] as const;
export type ConversationTurnStatus = (typeof CONVERSATION_TURN_STATUSES)[number];

export const conversationTurns = pgTable("conversation_turns", {
  id: serial("id").primaryKey(),
  conversationId: integer("conversation_id").notNull(),
  ownerId: text("owner_id").notNull(),
  requestId: text("request_id").notNull(),
  requestHash: text("request_hash").notNull(),
  status: text("status").$type<ConversationTurnStatus>().notNull().default("pending"),
  userMessageId: integer("user_message_id").references(() => messages.id, { onDelete: "set null" }),
  assistantMessageId: integer("assistant_message_id").references(() => messages.id, { onDelete: "set null" }),
  errorCode: text("error_code"),
  createdAt: timestamp("created_at").default(sql`CURRENT_TIMESTAMP`).notNull(),
  updatedAt: timestamp("updated_at").default(sql`CURRENT_TIMESTAMP`).notNull(),
  completedAt: timestamp("completed_at"),
}, (table) => ({
  ownerConversationRequestUnique: uniqueIndex("conversation_turns_owner_conversation_request_uidx")
    .on(table.ownerId, table.conversationId, table.requestId),
  ownerStatusCreatedIdx: index("conversation_turns_owner_status_created_idx")
    .on(table.ownerId, table.status, table.createdAt.desc()),
  ownerConversationFk: foreignKey({
    name: "conversation_turns_owner_conversation_fk",
    columns: [table.conversationId, table.ownerId],
    foreignColumns: [conversations.id, conversations.ownerId],
  }).onDelete("cascade"),
  requestIdCheck: check("conversation_turns_request_id_ck", sql`length(${table.requestId}) BETWEEN 1 AND 128`),
  requestHashCheck: check("conversation_turns_request_hash_ck", sql`${table.requestHash} ~ '^[a-f0-9]{64}
  "sandbox",
  "live",
  "offline",
] as const;

export type BotOperationalMode = (typeof BOT_OPERATIONAL_MODES)[number];

export const botProfiles = pgTable("bot_profiles", {
  id: serial("id").primaryKey(),
  slug: text("slug").notNull().unique(),
  displayName: text("display_name").notNull(),
  systemPrompt: text("system_prompt").notNull(),
  traits: jsonb("traits").notNull().default(sql`'{}'::jsonb`),
  isDefault: boolean("is_default").notNull().default(false),
  division: text("division").notNull().default("CommandCore"),
  category: text("category").notNull().default("general"),
  tier: text("tier").notNull().default("free"),
  description: text("description").notNull().default(""),
  capabilities: jsonb("capabilities").notNull().default(sql`'[]'::jsonb`),
  revenueModel: text("revenue_model").notNull().default(""),
  targetUsers: text("target_users").notNull().default(""),
  status: text("bot_status").notNull().default("active"),
  priceRange: text("price_range").notNull().default(""),
  autonomyLevel: text("autonomy_level").notNull().default("guided"),
  operationalMode: text("operational_mode").notNull().default("sandbox"),
});

export const autonomousTasks = pgTable("autonomous_tasks", {
  id: serial("id").primaryKey(),
  title: text("title").notNull(),
  objective: text("objective").notNull(),
  status: text("status").notNull().default("pending"),
  priority: integer("priority").notNull().default(3),
  autonomyMode: text("autonomy_mode").notNull().default("guided"),
  division: text("division").notNull().default("CommandCore"),
  assignedBotId: integer("assigned_bot_id"),
  lastRunAt: timestamp("last_run_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const taskRuns = pgTable("task_runs", {
  id: serial("id").primaryKey(),
  taskId: integer("task_id")
    .notNull()
    .references(() => autonomousTasks.id, { onDelete: "cascade" }),
  status: text("status").notNull(),
  summary: text("summary").notNull().default(""),
  output: jsonb("output").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const empireSettings = pgTable("empire_settings", {
  id: serial("id").primaryKey(),
  key: text("key").notNull().unique(),
  value: jsonb("value").notNull().default(sql`'{}'::jsonb`),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
});

export const botMetrics = pgTable("bot_metrics", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  cpuUsage: integer("cpu_usage").notNull().default(0),
  memoryUsage: integer("memory_usage").notNull().default(0),
  apiCalls: integer("api_calls").notNull().default(0),
  taskDuration: integer("task_duration").notNull().default(0),
  errorsCount: integer("errors_count").notNull().default(0),
  uptime: integer("uptime").notNull().default(100),
  tasksCompleted: integer("tasks_completed").notNull().default(0),
  tasksFailed: integer("tasks_failed").notNull().default(0),
  revenue: integer("revenue").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botErrors = pgTable("bot_errors", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  taskId: integer("task_id"),
  errorType: text("error_type").notNull(),
  stackTrace: text("stack_trace").notNull().default(""),
  resolved: boolean("resolved").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botInteractions = pgTable("bot_interactions", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  userId: text("user_id").notNull().default("system"),
  inputText: text("input_text").notNull(),
  outputText: text("output_text").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botFinancials = pgTable("bot_financials", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  transactionType: text("transaction_type").notNull(),
  amount: integer("amount").notNull().default(0),
  currency: text("currency").notNull().default("USD"),
  status: text("status").notNull().default("pending"),
  metadata: jsonb("metadata").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const alertRules = pgTable("alert_rules", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  trigger: text("trigger").notNull(),
  action: text("action").notNull(),
  threshold: integer("threshold").notNull().default(5),
  enabled: boolean("enabled").notNull().default(true),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertConversationSchema = createInsertSchema(conversations).omit({
  id: true,
  createdAt: true,
});

export const insertMessageSchema = createInsertSchema(messages).omit({
  id: true,
  createdAt: true,
});

export const insertBotProfileSchema = createInsertSchema(botProfiles).omit({
  id: true,
});

export const insertAutonomousTaskSchema = createInsertSchema(autonomousTasks).omit({
  id: true,
  createdAt: true,
  lastRunAt: true,
});

export const insertTaskRunSchema = createInsertSchema(taskRuns).omit({
  id: true,
  createdAt: true,
});

export const insertEmpireSettingSchema = createInsertSchema(empireSettings).omit({
  id: true,
  updatedAt: true,
});

export type Conversation = typeof conversations.$inferSelect;
export type InsertConversation = z.infer<typeof insertConversationSchema>;

export type Message = typeof messages.$inferSelect;
export type InsertMessage = z.infer<typeof insertMessageSchema>;

export type BotProfile = typeof botProfiles.$inferSelect;
export type InsertBotProfile = z.infer<typeof insertBotProfileSchema>;

export type AutonomousTask = typeof autonomousTasks.$inferSelect;
export type InsertAutonomousTask = z.infer<typeof insertAutonomousTaskSchema>;

export type TaskRun = typeof taskRuns.$inferSelect;
export type InsertTaskRun = z.infer<typeof insertTaskRunSchema>;

export type EmpireSetting = typeof empireSettings.$inferSelect;
export type InsertEmpireSetting = z.infer<typeof insertEmpireSettingSchema>;

export type CreateConversationRequest = InsertConversation;
export type CreateMessageRequest = { content: string; botSlug?: string };
export type CreateMessageResponse = { message: Message; assistantMessage?: Message };

export type CreateBotProfileRequest = InsertBotProfile;
export type UpdateBotProfileRequest = Partial<InsertBotProfile>;

export type CreateAutonomousTaskRequest = InsertAutonomousTask;
export type UpdateAutonomousTaskRequest = Partial<InsertAutonomousTask>;

export type CreateTaskRunRequest = InsertTaskRun;

export type ConversationResponse = Conversation;
export type MessageResponse = Message;
export type BotProfileResponse = BotProfile;
export type AutonomousTaskResponse = AutonomousTask;
export type TaskRunResponse = TaskRun;

export const insertBotMetricSchema = createInsertSchema(botMetrics).omit({ id: true, createdAt: true });
export const insertBotErrorSchema = createInsertSchema(botErrors).omit({ id: true, createdAt: true });
export const insertBotInteractionSchema = createInsertSchema(botInteractions).omit({ id: true, createdAt: true });
export const insertBotFinancialSchema = createInsertSchema(botFinancials).omit({ id: true, createdAt: true });
export const insertAlertRuleSchema = createInsertSchema(alertRules).omit({ id: true, createdAt: true });

export type BotMetric = typeof botMetrics.$inferSelect;
export type InsertBotMetric = z.infer<typeof insertBotMetricSchema>;
export type BotError = typeof botErrors.$inferSelect;
export type InsertBotError = z.infer<typeof insertBotErrorSchema>;
export type BotInteraction = typeof botInteractions.$inferSelect;
export type InsertBotInteraction = z.infer<typeof insertBotInteractionSchema>;
export type BotFinancial = typeof botFinancials.$inferSelect;
export type InsertBotFinancial = z.infer<typeof insertBotFinancialSchema>;
export type AlertRule = typeof alertRules.$inferSelect;
export type InsertAlertRule = z.infer<typeof insertAlertRuleSchema>;

export const TASK_STATUSES = [
  "pending",
  "running",
  "paused",
  "complete",
  "failed",
] as const;

export type TaskStatus = (typeof TASK_STATUSES)[number];

export const BOT_CATEGORIES = [
  "general", "trading", "portfolio", "analytics", "research",
  "sales", "marketing", "infrastructure", "automation", "content",
  "security", "compliance", "gaming", "real-estate", "retail",
  "finance", "data", "global", "services", "system",
] as const;

export type BotCategory = (typeof BOT_CATEGORIES)[number];

export interface DivisionStats {
  division: Division;
  botCount: number;
  activeTasks: number;
  completedTasks: number;
  revenue: string;
}

export interface EmpireOverview {
  totalBots: number;
  totalDivisions: number;
  activeTasks: number;
  completedTasks: number;
  autonomyMode: AutonomyMode;
  divisions: DivisionStats[];
}

export interface BotHealthSummary {
  totalBots: number;
  activeBots: number;
  pausedBots: number;
  totalErrors: number;
  avgUptime: number;
  totalRevenue: number;
  totalApiCalls: number;
  totalTasksCompleted: number;
}

export interface DivisionMetrics {
  division: string;
  botCount: number;
  totalRevenue: number;
  totalErrors: number;
  avgUptime: number;
  activeBots: number;
}

export const DEAL_TYPES = ["real_estate", "car"] as const;
export type DealType = (typeof DEAL_TYPES)[number];

export const DEAL_STATUSES = ["green", "yellow", "red"] as const;
export type DealStatus = (typeof DEAL_STATUSES)[number];

export const deals = pgTable("deals", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  dealType: text("deal_type").notNull().default("real_estate"),
  status: text("status").notNull().default("red"),
  inputs: jsonb("inputs").notNull().default(sql`'{}'::jsonb`),
  results: jsonb("results").notNull().default(sql`'{}'::jsonb`),
  netProfit: integer("net_profit").notNull().default(0),
  roi: integer("roi").notNull().default(0),
  capitalEfficiency: integer("capital_efficiency").notNull().default(0),
  daysHeld: integer("days_held").notNull().default(0),
  cashInvested: integer("cash_invested").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertDealSchema = createInsertSchema(deals).omit({ id: true, createdAt: true });
export type Deal = typeof deals.$inferSelect;
export type InsertDeal = z.infer<typeof insertDealSchema>;

export const DEBUG_EVENT_CATEGORIES = [
  "syntax_error", "runtime_crash", "api_failure", "auth_error",
  "logic_bug", "performance_issue", "ux_friction", "revenue_leak",
  "security_risk", "infinite_loop", "model_drift", "cost_explosion",
] as const;
export type DebugEventCategory = (typeof DEBUG_EVENT_CATEGORIES)[number];

export const DEBUG_EVENT_STATUSES = ["open", "investigating", "resolved", "ignored"] as const;
export type DebugEventStatus = (typeof DEBUG_EVENT_STATUSES)[number];

export const AUTO_FIX_STATUSES = ["queued", "applied", "rejected"] as const;
export type AutoFixStatus = (typeof AUTO_FIX_STATUSES)[number];

export const debugEvents = pgTable("debug_events", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  taskId: integer("task_id"),
  category: text("category").notNull().default("runtime_crash"),
  severity: integer("severity").notNull().default(5),
  revenueImpact: integer("revenue_impact").notNull().default(0),
  fixPriority: integer("fix_priority").notNull().default(5),
  status: text("status").notNull().default("open"),
  summary: text("summary").notNull(),
  details: jsonb("details").notNull().default(sql`'{}'::jsonb`),
  resolution: text("resolution"),
  resolvedAt: timestamp("resolved_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const autoFixes = pgTable("auto_fixes", {
  id: serial("id").primaryKey(),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  confidence: integer("confidence").notNull().default(0),
  status: text("status").notNull().default("queued"),
  patchSummary: text("patch_summary").notNull(),
  codeBefore: text("code_before").notNull().default(""),
  codeAfter: text("code_after").notNull().default(""),
  appliedAt: timestamp("applied_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const revenueLeaks = pgTable("revenue_leaks", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  leakType: text("leak_type").notNull(),
  impactEstimate: integer("impact_estimate").notNull().default(0),
  status: text("status").notNull().default("open"),
  notes: text("notes").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const securityScans = pgTable("security_scans", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  scanType: text("scan_type").notNull(),
  severity: integer("severity").notNull().default(5),
  status: text("status").notNull().default("open"),
  finding: text("finding").notNull(),
  mitigation: text("mitigation").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertDebugEventSchema = createInsertSchema(debugEvents).omit({ id: true, createdAt: true, resolvedAt: true });
export const insertAutoFixSchema = createInsertSchema(autoFixes).omit({ id: true, createdAt: true, appliedAt: true });
export const insertRevenueLeakSchema = createInsertSchema(revenueLeaks).omit({ id: true, createdAt: true });
export const insertSecurityScanSchema = createInsertSchema(securityScans).omit({ id: true, createdAt: true });

export type DebugEvent = typeof debugEvents.$inferSelect;
export type InsertDebugEvent = z.infer<typeof insertDebugEventSchema>;
export type AutoFix = typeof autoFixes.$inferSelect;
export type InsertAutoFix = z.infer<typeof insertAutoFixSchema>;
export type RevenueLeak = typeof revenueLeaks.$inferSelect;
export type InsertRevenueLeak = z.infer<typeof insertRevenueLeakSchema>;
export type SecurityScan = typeof securityScans.$inferSelect;
export type InsertSecurityScan = z.infer<typeof insertSecurityScanSchema>;

export interface DebugOverview {
  globalHealthScore: number;
  openEvents: number;
  criticalEvents: number;
  totalAutoFixes: number;
  appliedFixes: number;
  queuedFixes: number;
  rejectedFixes: number;
  totalRevenueLeaks: number;
  openRevenueLeaks: number;
  revenueAtRisk: number;
  totalSecurityIssues: number;
  openSecurityIssues: number;
  avgSeverity: number;
  eventsToday: number;
  fixSuccessRate: number;
}

export const ALERT_TRIGGERS = [
  "task_fail_consecutive",
  "cpu_high",
  "unauthorized_access",
  "model_drift",
  "high_error_rate",
  "revenue_drop",
  "bot_offline",
] as const;

export type AlertTrigger = (typeof ALERT_TRIGGERS)[number];

export const formulas = pgTable("formulas", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  category: text("category").notNull(),
  description: text("description").notNull(),
  formula: text("formula").notNull(),
  variables: jsonb("variables").notNull().default(sql`'[]'::jsonb`),
  target: text("target").notNull().default(""),
  tags: jsonb("tags").notNull().default(sql`'[]'::jsonb`),
  isSystem: boolean("is_system").notNull().default(false),
});

export const insertFormulaSchema = createInsertSchema(formulas).omit({ id: true });
export type Formula = typeof formulas.$inferSelect;
export type InsertFormula = z.infer<typeof insertFormulaSchema>;

export const PLATFORM_TYPES = [
  "telegram", "slack", "sms", "webhook", "api", "discord", "zoom", "roku", "mobile", "gaming",
] as const;
export type PlatformType = (typeof PLATFORM_TYPES)[number];

export const platformConnections = pgTable("platform_connections", {
  id: serial("id").primaryKey(),
  platform: text("platform").notNull(),
  name: text("name").notNull(),
  callbackUrl: text("webhook_url").notNull().default(""),
  secretReference: text("api_key").notNull().default(""),
  status: text("status").notNull().default("disconnected"),
  config: jsonb("config").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertPlatformConnectionSchema = createInsertSchema(platformConnections).omit({ id: true, createdAt: true });
export type PlatformConnection = typeof platformConnections.$inferSelect;
export type InsertPlatformConnection = z.infer<typeof insertPlatformConnectionSchema>;

export const plugins = pgTable("plugins", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  slug: text("slug").notNull().unique(),
  description: text("description").notNull(),
  category: text("category").notNull().default("general"),
  author: text("author").notNull().default("DreamCo"),
  version: text("version").notNull().default("1.0.0"),
  downloads: integer("downloads").notNull().default(0),
  rating: integer("rating").notNull().default(0),
  status: text("status").notNull().default("published"),
  config: jsonb("config").notNull().default(sql`'{}'::jsonb`),
  capabilities: jsonb("capabilities").notNull().default(sql`'[]'::jsonb`),
  installed: boolean("installed").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertPluginSchema = createInsertSchema(plugins).omit({ id: true, createdAt: true });
export type Plugin = typeof plugins.$inferSelect;
export type InsertPlugin = z.infer<typeof insertPluginSchema>;

export const botMemory = pgTable("bot_memory", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  key: text("key").notNull(),
  value: text("value").notNull(),
  category: text("category").notNull().default("general"),
  pinned: boolean("pinned").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertBotMemorySchema = createInsertSchema(botMemory).omit({ id: true, createdAt: true });
export type BotMemory = typeof botMemory.$inferSelect;
export type InsertBotMemory = z.infer<typeof insertBotMemorySchema>;

export const systemSnapshots = pgTable("system_snapshots", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  description: text("description").notNull().default(""),
  snapshotData: jsonb("snapshot_data").notNull().default(sql`'{}'::jsonb`),
  botCount: integer("bot_count").notNull().default(0),
  taskCount: integer("task_count").notNull().default(0),
  settingsCount: integer("settings_count").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertSystemSnapshotSchema = createInsertSchema(systemSnapshots).omit({ id: true, createdAt: true });
export type SystemSnapshot = typeof systemSnapshots.$inferSelect;
export type InsertSystemSnapshot = z.infer<typeof insertSystemSnapshotSchema>;

export const commandCenterRecords = pgTable("command_center_records", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  recordType: text("record_type").notNull(),
  recordKey: text("record_key").notNull(),
  source: text("source").notNull(),
  status: text("status").notNull().default("catalogued"),
  payload: jsonb("payload").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
}, (table) => ({
  ownerTypeKeyUnique: uniqueIndex("command_center_records_owner_type_key_uq").on(table.ownerId, table.recordType, table.recordKey),
  ownerUpdatedAtIdx: index("command_center_records_owner_updated_at_idx").on(table.ownerId, table.updatedAt.desc()),
}));

export const costEvents = pgTable("cost_events", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  service: text("service").notNull().default("openai"),
  tokens: integer("tokens").notNull().default(0),
  cost: integer("cost").notNull().default(0),
  endpoint: text("endpoint").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertCostEventSchema = createInsertSchema(costEvents).omit({ id: true, createdAt: true });
export type CostEvent = typeof costEvents.$inferSelect;
export type InsertCostEvent = z.infer<typeof insertCostEventSchema>;

// ── Bot Activity API response types ──────────────────────────────────────────

export interface BotActivityItem {
  id: number;
  slug: string;
  displayName: string;
  division: string;
  tier: string;
  status: string;
  memoryCount: number;
  lastLearning: string | null;
  lastActive: string | null;
}

export interface BotActivityResponse {
  totalBots: number;
  totalConversations: number;
  bots: BotActivityItem[];
}


// Shared Buddy spaced-repetition persistence. Review history and mastery
// evidence are separate ledgers: recall never silently grants mastery.
export const learningReviewHistory = pgTable("learning_review_history", {
  id: serial("id").primaryKey(),
  eventId: text("event_id").notNull(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  schedulerName: text("scheduler_name").notNull(),
  schedulerVersion: text("scheduler_version").notNull(),
  rating: integer("rating").notNull(),
  reviewedAt: timestamp("reviewed_at", { withTimezone: true }).notNull(),
  dueAt: timestamp("due_at", { withTimezone: true }).notNull(),
  priorState: jsonb("prior_state").notNull(),
  resultingState: jsonb("resulting_state").notNull(),
  predictedRetrievability: doublePrecision("predicted_retrievability"),
  actualRecall: boolean("actual_recall").notNull(),
  desiredRetention: doublePrecision("desired_retention"),
  schedulerConfig: jsonb("scheduler_config").notNull().default(sql`'{}'::jsonb`),
  parameterSetId: text("parameter_set_id"),
  provenance: jsonb("provenance").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  eventIdUnique: uniqueIndex("learning_review_history_event_id_uq").on(table.eventId),
  learnerItemTimeIdx: index("learning_review_history_learner_item_time_idx").on(
    table.learnerId, table.deckId, table.itemId, table.reviewedAt,
  ),
}));

export const learningCardStates = pgTable("learning_card_states", {
  id: serial("id").primaryKey(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  schedulerName: text("scheduler_name").notNull(),
  schedulerVersion: text("scheduler_version").notNull(),
  state: jsonb("state").notNull(),
  dueAt: timestamp("due_at", { withTimezone: true }).notNull(),
  lastReviewedAt: timestamp("last_reviewed_at", { withTimezone: true }).notNull(),
  desiredRetention: doublePrecision("desired_retention"),
  parameterSetId: text("parameter_set_id"),
  latestEventId: text("latest_event_id").notNull(),
  replayRequired: boolean("replay_required").notNull().default(false),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  learnerDeckItemUnique: uniqueIndex("learning_card_states_learner_deck_item_uq").on(
    table.learnerId, table.deckId, table.itemId,
  ),
  learnerDueIdx: index("learning_card_states_learner_due_idx").on(table.learnerId, table.dueAt),
}));

export const learningMasteryEvidence = pgTable("learning_mastery_evidence", {
  id: serial("id").primaryKey(),
  evidenceId: text("evidence_id").notNull(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  benchmarkId: text("benchmark_id").notNull(),
  passed: boolean("passed").notNull(),
  score: doublePrecision("score"),
  verifiedAt: timestamp("verified_at", { withTimezone: true }).notNull(),
  evidence: jsonb("evidence").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  evidenceIdUnique: uniqueIndex("learning_mastery_evidence_evidence_id_uq").on(table.evidenceId),
  learnerItemIdx: index("learning_mastery_evidence_learner_item_idx").on(
    table.learnerId, table.deckId, table.itemId,
  ),
}));

/**
 * Owner-scoped CRM persistence for the DreamCo Lead Engine.
 * Access is additionally protected by PostgreSQL RLS in migration 0002.
 */
export const leadEngineRecords = pgTable("lead_engine_records", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  leadId: text("lead_id").notNull(),
  organizationName: text("organization_name").notNull(),
  stage: text("stage").notNull(),
  qualificationScore: integer("qualification_score").notNull().default(0),
  qualificationTier: text("qualification_tier").notNull().default("cold"),
  suppressionStatus: text("suppression_status").notNull().default("active"),
  payload: jsonb("payload").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerLeadUnique: uniqueIndex("lead_engine_records_owner_lead_uq").on(table.ownerId, table.leadId),
  ownerStageIdx: index("lead_engine_records_owner_stage_idx").on(table.ownerId, table.stage),
  ownerUpdatedIdx: index("lead_engine_records_owner_updated_idx").on(table.ownerId, table.updatedAt),
}));

export const leadEngineActivities = pgTable("lead_engine_activities", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  leadId: text("lead_id").notNull(),
  eventId: text("event_id").notNull(),
  eventType: text("event_type").notNull(),
  details: jsonb("details").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerEventUnique: uniqueIndex("lead_engine_activities_owner_event_uq").on(table.ownerId, table.eventId),
  ownerLeadTimeIdx: index("lead_engine_activities_owner_lead_time_idx").on(table.ownerId, table.leadId, table.createdAt),
  ownerLeadFk: foreignKey({
    columns: [table.ownerId, table.leadId],
    foreignColumns: [leadEngineRecords.ownerId, leadEngineRecords.leadId],
    name: "lead_engine_activities_owner_lead_fk",
  }).onDelete("cascade"),
}));

export type LeadEngineRecordRow = typeof leadEngineRecords.$inferSelect;
export type LeadEngineActivityRow = typeof leadEngineActivities.$inferSelect;


/** Owner-scoped Buddy communication settings and mobile bridge state. */
export const communicationTwinSettings = pgTable("communication_twin_settings", {
  ownerId: text("owner_id").primaryKey(),
  settings: jsonb("settings").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
});

export const mobileBridgeDevices = pgTable("mobile_bridge_devices", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  platform: text("platform").notNull(),
  provider: text("provider").notNull(),
  enabled: boolean("enabled").notNull().default(false),
  sourceConsentGranted: boolean("source_consent_granted").notNull().default(false),
  secretReference: text("secret_reference").notNull(),
  allowedContactIds: jsonb("allowed_contact_ids").notNull().default(sql`'[]'::jsonb`),
  revokedAt: timestamp("revoked_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceUnique: unique("mobile_bridge_devices_owner_device_uq").on(table.ownerId, table.deviceId),
  ownerEnabledIdx: index("mobile_bridge_devices_owner_enabled_idx").on(table.ownerId, table.enabled),
}));

export const mobileBridgeContactMappings = pgTable("mobile_bridge_contact_mappings", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  providerContactHash: text("provider_contact_hash").notNull(),
  providerContactCiphertext: text("provider_contact_ciphertext").notNull(),
  providerContactIv: text("provider_contact_iv").notNull(),
  providerContactTag: text("provider_contact_tag").notNull(),
  contactId: text("contact_id").notNull(),
  revokedAt: timestamp("revoked_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceProviderHashUnique: uniqueIndex("mobile_bridge_contact_mapping_owner_device_hash_uq").on(
    table.ownerId, table.deviceId, table.providerContactHash,
  ),
  ownerDeviceContactIdx: index("mobile_bridge_contact_mapping_owner_device_contact_idx").on(
    table.ownerId, table.deviceId, table.contactId,
  ),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_contact_mapping_owner_device_fk",
  }).onDelete("cascade"),
}));

export const mobileBridgeReplayEvents = pgTable("mobile_bridge_replay_events", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  eventId: text("event_id").notNull(),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceEventUnique: uniqueIndex("mobile_bridge_replay_owner_device_event_uq").on(
    table.ownerId, table.deviceId, table.eventId,
  ),
  expiresAtIdx: index("mobile_bridge_replay_expires_at_idx").on(table.expiresAt),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_replay_owner_device_fk",
  }).onDelete("cascade"),
}));

/** Only generated drafts are stored; inbound raw message bodies are never persisted. */
export const communicationTwinDrafts = pgTable("communication_twin_drafts", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  draftId: text("draft_id").notNull(),
  deviceId: text("device_id").notNull(),
  messageId: text("message_id").notNull(),
  contactId: text("contact_id").notNull(),
  channel: text("channel").notNull(),
  draftBodyCiphertext: text("draft_body_ciphertext").notNull(),
  draftBodyIv: text("draft_body_iv").notNull(),
  draftBodyTag: text("draft_body_tag").notNull(),
  status: text("status").notNull().default("pending_approval"),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDraftUnique: uniqueIndex("communication_twin_drafts_owner_draft_uq").on(table.ownerId, table.draftId),
  ownerDeviceMessageUnique: uniqueIndex("communication_twin_drafts_owner_device_message_uq").on(
    table.ownerId, table.deviceId, table.messageId,
  ),
  ownerStatusIdx: index("communication_twin_drafts_owner_status_idx").on(table.ownerId, table.status),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "communication_twin_drafts_owner_device_fk",
  }).onDelete("cascade"),
}));

export const communicationTwinAuditEvents = pgTable("communication_twin_audit_events", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id"),
  action: text("action").notNull(),
  channel: text("channel").notNull(),
  contactId: text("contact_id").notNull(),
  decision: text("decision").notNull(),
  reason: text("reason").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerTimeIdx: index("communication_twin_audit_owner_time_idx").on(table.ownerId, table.createdAt),
}));

export const mobileBridgeDeliveryReceipts = pgTable("mobile_bridge_delivery_receipts", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  idempotencyKey: text("idempotency_key").notNull(),
  providerMessageId: text("provider_message_id").notNull(),
  contactId: text("contact_id").notNull(),
  channel: text("channel").notNull(),
  status: text("status").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceIdempotencyUnique: uniqueIndex("mobile_bridge_delivery_owner_device_idempotency_uq").on(
    table.ownerId, table.deviceId, table.idempotencyKey,
  ),
  ownerTimeIdx: index("mobile_bridge_delivery_owner_time_idx").on(table.ownerId, table.createdAt),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_delivery_owner_device_fk",
  }).onDelete("cascade"),
}));
`),
  statusCheck: check("conversation_turns_status_ck", sql`${table.status} IN ('pending', 'streaming', 'completed', 'failed', 'cancelled')`),
  errorCodeCheck: check("conversation_turns_error_code_ck", sql`${table.errorCode} IS NULL OR ${table.errorCode} ~ '^[a-z0-9_]{1,64}
  "sandbox",
  "live",
  "offline",
] as const;

export type BotOperationalMode = (typeof BOT_OPERATIONAL_MODES)[number];

export const botProfiles = pgTable("bot_profiles", {
  id: serial("id").primaryKey(),
  slug: text("slug").notNull().unique(),
  displayName: text("display_name").notNull(),
  systemPrompt: text("system_prompt").notNull(),
  traits: jsonb("traits").notNull().default(sql`'{}'::jsonb`),
  isDefault: boolean("is_default").notNull().default(false),
  division: text("division").notNull().default("CommandCore"),
  category: text("category").notNull().default("general"),
  tier: text("tier").notNull().default("free"),
  description: text("description").notNull().default(""),
  capabilities: jsonb("capabilities").notNull().default(sql`'[]'::jsonb`),
  revenueModel: text("revenue_model").notNull().default(""),
  targetUsers: text("target_users").notNull().default(""),
  status: text("bot_status").notNull().default("active"),
  priceRange: text("price_range").notNull().default(""),
  autonomyLevel: text("autonomy_level").notNull().default("guided"),
  operationalMode: text("operational_mode").notNull().default("sandbox"),
});

export const autonomousTasks = pgTable("autonomous_tasks", {
  id: serial("id").primaryKey(),
  title: text("title").notNull(),
  objective: text("objective").notNull(),
  status: text("status").notNull().default("pending"),
  priority: integer("priority").notNull().default(3),
  autonomyMode: text("autonomy_mode").notNull().default("guided"),
  division: text("division").notNull().default("CommandCore"),
  assignedBotId: integer("assigned_bot_id"),
  lastRunAt: timestamp("last_run_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const taskRuns = pgTable("task_runs", {
  id: serial("id").primaryKey(),
  taskId: integer("task_id")
    .notNull()
    .references(() => autonomousTasks.id, { onDelete: "cascade" }),
  status: text("status").notNull(),
  summary: text("summary").notNull().default(""),
  output: jsonb("output").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const empireSettings = pgTable("empire_settings", {
  id: serial("id").primaryKey(),
  key: text("key").notNull().unique(),
  value: jsonb("value").notNull().default(sql`'{}'::jsonb`),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
});

export const botMetrics = pgTable("bot_metrics", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  cpuUsage: integer("cpu_usage").notNull().default(0),
  memoryUsage: integer("memory_usage").notNull().default(0),
  apiCalls: integer("api_calls").notNull().default(0),
  taskDuration: integer("task_duration").notNull().default(0),
  errorsCount: integer("errors_count").notNull().default(0),
  uptime: integer("uptime").notNull().default(100),
  tasksCompleted: integer("tasks_completed").notNull().default(0),
  tasksFailed: integer("tasks_failed").notNull().default(0),
  revenue: integer("revenue").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botErrors = pgTable("bot_errors", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  taskId: integer("task_id"),
  errorType: text("error_type").notNull(),
  stackTrace: text("stack_trace").notNull().default(""),
  resolved: boolean("resolved").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botInteractions = pgTable("bot_interactions", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  userId: text("user_id").notNull().default("system"),
  inputText: text("input_text").notNull(),
  outputText: text("output_text").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botFinancials = pgTable("bot_financials", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  transactionType: text("transaction_type").notNull(),
  amount: integer("amount").notNull().default(0),
  currency: text("currency").notNull().default("USD"),
  status: text("status").notNull().default("pending"),
  metadata: jsonb("metadata").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const alertRules = pgTable("alert_rules", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  trigger: text("trigger").notNull(),
  action: text("action").notNull(),
  threshold: integer("threshold").notNull().default(5),
  enabled: boolean("enabled").notNull().default(true),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertConversationSchema = createInsertSchema(conversations).omit({
  id: true,
  createdAt: true,
});

export const insertMessageSchema = createInsertSchema(messages).omit({
  id: true,
  createdAt: true,
});

export const insertBotProfileSchema = createInsertSchema(botProfiles).omit({
  id: true,
});

export const insertAutonomousTaskSchema = createInsertSchema(autonomousTasks).omit({
  id: true,
  createdAt: true,
  lastRunAt: true,
});

export const insertTaskRunSchema = createInsertSchema(taskRuns).omit({
  id: true,
  createdAt: true,
});

export const insertEmpireSettingSchema = createInsertSchema(empireSettings).omit({
  id: true,
  updatedAt: true,
});

export type Conversation = typeof conversations.$inferSelect;
export type InsertConversation = z.infer<typeof insertConversationSchema>;

export type Message = typeof messages.$inferSelect;
export type InsertMessage = z.infer<typeof insertMessageSchema>;

export type BotProfile = typeof botProfiles.$inferSelect;
export type InsertBotProfile = z.infer<typeof insertBotProfileSchema>;

export type AutonomousTask = typeof autonomousTasks.$inferSelect;
export type InsertAutonomousTask = z.infer<typeof insertAutonomousTaskSchema>;

export type TaskRun = typeof taskRuns.$inferSelect;
export type InsertTaskRun = z.infer<typeof insertTaskRunSchema>;

export type EmpireSetting = typeof empireSettings.$inferSelect;
export type InsertEmpireSetting = z.infer<typeof insertEmpireSettingSchema>;

export type CreateConversationRequest = InsertConversation;
export type CreateMessageRequest = { content: string; botSlug?: string };
export type CreateMessageResponse = { message: Message; assistantMessage?: Message };

export type CreateBotProfileRequest = InsertBotProfile;
export type UpdateBotProfileRequest = Partial<InsertBotProfile>;

export type CreateAutonomousTaskRequest = InsertAutonomousTask;
export type UpdateAutonomousTaskRequest = Partial<InsertAutonomousTask>;

export type CreateTaskRunRequest = InsertTaskRun;

export type ConversationResponse = Conversation;
export type MessageResponse = Message;
export type BotProfileResponse = BotProfile;
export type AutonomousTaskResponse = AutonomousTask;
export type TaskRunResponse = TaskRun;

export const insertBotMetricSchema = createInsertSchema(botMetrics).omit({ id: true, createdAt: true });
export const insertBotErrorSchema = createInsertSchema(botErrors).omit({ id: true, createdAt: true });
export const insertBotInteractionSchema = createInsertSchema(botInteractions).omit({ id: true, createdAt: true });
export const insertBotFinancialSchema = createInsertSchema(botFinancials).omit({ id: true, createdAt: true });
export const insertAlertRuleSchema = createInsertSchema(alertRules).omit({ id: true, createdAt: true });

export type BotMetric = typeof botMetrics.$inferSelect;
export type InsertBotMetric = z.infer<typeof insertBotMetricSchema>;
export type BotError = typeof botErrors.$inferSelect;
export type InsertBotError = z.infer<typeof insertBotErrorSchema>;
export type BotInteraction = typeof botInteractions.$inferSelect;
export type InsertBotInteraction = z.infer<typeof insertBotInteractionSchema>;
export type BotFinancial = typeof botFinancials.$inferSelect;
export type InsertBotFinancial = z.infer<typeof insertBotFinancialSchema>;
export type AlertRule = typeof alertRules.$inferSelect;
export type InsertAlertRule = z.infer<typeof insertAlertRuleSchema>;

export const TASK_STATUSES = [
  "pending",
  "running",
  "paused",
  "complete",
  "failed",
] as const;

export type TaskStatus = (typeof TASK_STATUSES)[number];

export const BOT_CATEGORIES = [
  "general", "trading", "portfolio", "analytics", "research",
  "sales", "marketing", "infrastructure", "automation", "content",
  "security", "compliance", "gaming", "real-estate", "retail",
  "finance", "data", "global", "services", "system",
] as const;

export type BotCategory = (typeof BOT_CATEGORIES)[number];

export interface DivisionStats {
  division: Division;
  botCount: number;
  activeTasks: number;
  completedTasks: number;
  revenue: string;
}

export interface EmpireOverview {
  totalBots: number;
  totalDivisions: number;
  activeTasks: number;
  completedTasks: number;
  autonomyMode: AutonomyMode;
  divisions: DivisionStats[];
}

export interface BotHealthSummary {
  totalBots: number;
  activeBots: number;
  pausedBots: number;
  totalErrors: number;
  avgUptime: number;
  totalRevenue: number;
  totalApiCalls: number;
  totalTasksCompleted: number;
}

export interface DivisionMetrics {
  division: string;
  botCount: number;
  totalRevenue: number;
  totalErrors: number;
  avgUptime: number;
  activeBots: number;
}

export const DEAL_TYPES = ["real_estate", "car"] as const;
export type DealType = (typeof DEAL_TYPES)[number];

export const DEAL_STATUSES = ["green", "yellow", "red"] as const;
export type DealStatus = (typeof DEAL_STATUSES)[number];

export const deals = pgTable("deals", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  dealType: text("deal_type").notNull().default("real_estate"),
  status: text("status").notNull().default("red"),
  inputs: jsonb("inputs").notNull().default(sql`'{}'::jsonb`),
  results: jsonb("results").notNull().default(sql`'{}'::jsonb`),
  netProfit: integer("net_profit").notNull().default(0),
  roi: integer("roi").notNull().default(0),
  capitalEfficiency: integer("capital_efficiency").notNull().default(0),
  daysHeld: integer("days_held").notNull().default(0),
  cashInvested: integer("cash_invested").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertDealSchema = createInsertSchema(deals).omit({ id: true, createdAt: true });
export type Deal = typeof deals.$inferSelect;
export type InsertDeal = z.infer<typeof insertDealSchema>;

export const DEBUG_EVENT_CATEGORIES = [
  "syntax_error", "runtime_crash", "api_failure", "auth_error",
  "logic_bug", "performance_issue", "ux_friction", "revenue_leak",
  "security_risk", "infinite_loop", "model_drift", "cost_explosion",
] as const;
export type DebugEventCategory = (typeof DEBUG_EVENT_CATEGORIES)[number];

export const DEBUG_EVENT_STATUSES = ["open", "investigating", "resolved", "ignored"] as const;
export type DebugEventStatus = (typeof DEBUG_EVENT_STATUSES)[number];

export const AUTO_FIX_STATUSES = ["queued", "applied", "rejected"] as const;
export type AutoFixStatus = (typeof AUTO_FIX_STATUSES)[number];

export const debugEvents = pgTable("debug_events", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  taskId: integer("task_id"),
  category: text("category").notNull().default("runtime_crash"),
  severity: integer("severity").notNull().default(5),
  revenueImpact: integer("revenue_impact").notNull().default(0),
  fixPriority: integer("fix_priority").notNull().default(5),
  status: text("status").notNull().default("open"),
  summary: text("summary").notNull(),
  details: jsonb("details").notNull().default(sql`'{}'::jsonb`),
  resolution: text("resolution"),
  resolvedAt: timestamp("resolved_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const autoFixes = pgTable("auto_fixes", {
  id: serial("id").primaryKey(),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  confidence: integer("confidence").notNull().default(0),
  status: text("status").notNull().default("queued"),
  patchSummary: text("patch_summary").notNull(),
  codeBefore: text("code_before").notNull().default(""),
  codeAfter: text("code_after").notNull().default(""),
  appliedAt: timestamp("applied_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const revenueLeaks = pgTable("revenue_leaks", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  leakType: text("leak_type").notNull(),
  impactEstimate: integer("impact_estimate").notNull().default(0),
  status: text("status").notNull().default("open"),
  notes: text("notes").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const securityScans = pgTable("security_scans", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  scanType: text("scan_type").notNull(),
  severity: integer("severity").notNull().default(5),
  status: text("status").notNull().default("open"),
  finding: text("finding").notNull(),
  mitigation: text("mitigation").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertDebugEventSchema = createInsertSchema(debugEvents).omit({ id: true, createdAt: true, resolvedAt: true });
export const insertAutoFixSchema = createInsertSchema(autoFixes).omit({ id: true, createdAt: true, appliedAt: true });
export const insertRevenueLeakSchema = createInsertSchema(revenueLeaks).omit({ id: true, createdAt: true });
export const insertSecurityScanSchema = createInsertSchema(securityScans).omit({ id: true, createdAt: true });

export type DebugEvent = typeof debugEvents.$inferSelect;
export type InsertDebugEvent = z.infer<typeof insertDebugEventSchema>;
export type AutoFix = typeof autoFixes.$inferSelect;
export type InsertAutoFix = z.infer<typeof insertAutoFixSchema>;
export type RevenueLeak = typeof revenueLeaks.$inferSelect;
export type InsertRevenueLeak = z.infer<typeof insertRevenueLeakSchema>;
export type SecurityScan = typeof securityScans.$inferSelect;
export type InsertSecurityScan = z.infer<typeof insertSecurityScanSchema>;

export interface DebugOverview {
  globalHealthScore: number;
  openEvents: number;
  criticalEvents: number;
  totalAutoFixes: number;
  appliedFixes: number;
  queuedFixes: number;
  rejectedFixes: number;
  totalRevenueLeaks: number;
  openRevenueLeaks: number;
  revenueAtRisk: number;
  totalSecurityIssues: number;
  openSecurityIssues: number;
  avgSeverity: number;
  eventsToday: number;
  fixSuccessRate: number;
}

export const ALERT_TRIGGERS = [
  "task_fail_consecutive",
  "cpu_high",
  "unauthorized_access",
  "model_drift",
  "high_error_rate",
  "revenue_drop",
  "bot_offline",
] as const;

export type AlertTrigger = (typeof ALERT_TRIGGERS)[number];

export const formulas = pgTable("formulas", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  category: text("category").notNull(),
  description: text("description").notNull(),
  formula: text("formula").notNull(),
  variables: jsonb("variables").notNull().default(sql`'[]'::jsonb`),
  target: text("target").notNull().default(""),
  tags: jsonb("tags").notNull().default(sql`'[]'::jsonb`),
  isSystem: boolean("is_system").notNull().default(false),
});

export const insertFormulaSchema = createInsertSchema(formulas).omit({ id: true });
export type Formula = typeof formulas.$inferSelect;
export type InsertFormula = z.infer<typeof insertFormulaSchema>;

export const PLATFORM_TYPES = [
  "telegram", "slack", "sms", "webhook", "api", "discord", "zoom", "roku", "mobile", "gaming",
] as const;
export type PlatformType = (typeof PLATFORM_TYPES)[number];

export const platformConnections = pgTable("platform_connections", {
  id: serial("id").primaryKey(),
  platform: text("platform").notNull(),
  name: text("name").notNull(),
  callbackUrl: text("webhook_url").notNull().default(""),
  secretReference: text("api_key").notNull().default(""),
  status: text("status").notNull().default("disconnected"),
  config: jsonb("config").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertPlatformConnectionSchema = createInsertSchema(platformConnections).omit({ id: true, createdAt: true });
export type PlatformConnection = typeof platformConnections.$inferSelect;
export type InsertPlatformConnection = z.infer<typeof insertPlatformConnectionSchema>;

export const plugins = pgTable("plugins", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  slug: text("slug").notNull().unique(),
  description: text("description").notNull(),
  category: text("category").notNull().default("general"),
  author: text("author").notNull().default("DreamCo"),
  version: text("version").notNull().default("1.0.0"),
  downloads: integer("downloads").notNull().default(0),
  rating: integer("rating").notNull().default(0),
  status: text("status").notNull().default("published"),
  config: jsonb("config").notNull().default(sql`'{}'::jsonb`),
  capabilities: jsonb("capabilities").notNull().default(sql`'[]'::jsonb`),
  installed: boolean("installed").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertPluginSchema = createInsertSchema(plugins).omit({ id: true, createdAt: true });
export type Plugin = typeof plugins.$inferSelect;
export type InsertPlugin = z.infer<typeof insertPluginSchema>;

export const botMemory = pgTable("bot_memory", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  key: text("key").notNull(),
  value: text("value").notNull(),
  category: text("category").notNull().default("general"),
  pinned: boolean("pinned").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertBotMemorySchema = createInsertSchema(botMemory).omit({ id: true, createdAt: true });
export type BotMemory = typeof botMemory.$inferSelect;
export type InsertBotMemory = z.infer<typeof insertBotMemorySchema>;

export const systemSnapshots = pgTable("system_snapshots", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  description: text("description").notNull().default(""),
  snapshotData: jsonb("snapshot_data").notNull().default(sql`'{}'::jsonb`),
  botCount: integer("bot_count").notNull().default(0),
  taskCount: integer("task_count").notNull().default(0),
  settingsCount: integer("settings_count").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertSystemSnapshotSchema = createInsertSchema(systemSnapshots).omit({ id: true, createdAt: true });
export type SystemSnapshot = typeof systemSnapshots.$inferSelect;
export type InsertSystemSnapshot = z.infer<typeof insertSystemSnapshotSchema>;

export const commandCenterRecords = pgTable("command_center_records", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  recordType: text("record_type").notNull(),
  recordKey: text("record_key").notNull(),
  source: text("source").notNull(),
  status: text("status").notNull().default("catalogued"),
  payload: jsonb("payload").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
}, (table) => ({
  ownerTypeKeyUnique: uniqueIndex("command_center_records_owner_type_key_uq").on(table.ownerId, table.recordType, table.recordKey),
  ownerUpdatedAtIdx: index("command_center_records_owner_updated_at_idx").on(table.ownerId, table.updatedAt.desc()),
}));

export const costEvents = pgTable("cost_events", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  service: text("service").notNull().default("openai"),
  tokens: integer("tokens").notNull().default(0),
  cost: integer("cost").notNull().default(0),
  endpoint: text("endpoint").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertCostEventSchema = createInsertSchema(costEvents).omit({ id: true, createdAt: true });
export type CostEvent = typeof costEvents.$inferSelect;
export type InsertCostEvent = z.infer<typeof insertCostEventSchema>;

// ── Bot Activity API response types ──────────────────────────────────────────

export interface BotActivityItem {
  id: number;
  slug: string;
  displayName: string;
  division: string;
  tier: string;
  status: string;
  memoryCount: number;
  lastLearning: string | null;
  lastActive: string | null;
}

export interface BotActivityResponse {
  totalBots: number;
  totalConversations: number;
  bots: BotActivityItem[];
}


// Shared Buddy spaced-repetition persistence. Review history and mastery
// evidence are separate ledgers: recall never silently grants mastery.
export const learningReviewHistory = pgTable("learning_review_history", {
  id: serial("id").primaryKey(),
  eventId: text("event_id").notNull(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  schedulerName: text("scheduler_name").notNull(),
  schedulerVersion: text("scheduler_version").notNull(),
  rating: integer("rating").notNull(),
  reviewedAt: timestamp("reviewed_at", { withTimezone: true }).notNull(),
  dueAt: timestamp("due_at", { withTimezone: true }).notNull(),
  priorState: jsonb("prior_state").notNull(),
  resultingState: jsonb("resulting_state").notNull(),
  predictedRetrievability: doublePrecision("predicted_retrievability"),
  actualRecall: boolean("actual_recall").notNull(),
  desiredRetention: doublePrecision("desired_retention"),
  schedulerConfig: jsonb("scheduler_config").notNull().default(sql`'{}'::jsonb`),
  parameterSetId: text("parameter_set_id"),
  provenance: jsonb("provenance").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  eventIdUnique: uniqueIndex("learning_review_history_event_id_uq").on(table.eventId),
  learnerItemTimeIdx: index("learning_review_history_learner_item_time_idx").on(
    table.learnerId, table.deckId, table.itemId, table.reviewedAt,
  ),
}));

export const learningCardStates = pgTable("learning_card_states", {
  id: serial("id").primaryKey(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  schedulerName: text("scheduler_name").notNull(),
  schedulerVersion: text("scheduler_version").notNull(),
  state: jsonb("state").notNull(),
  dueAt: timestamp("due_at", { withTimezone: true }).notNull(),
  lastReviewedAt: timestamp("last_reviewed_at", { withTimezone: true }).notNull(),
  desiredRetention: doublePrecision("desired_retention"),
  parameterSetId: text("parameter_set_id"),
  latestEventId: text("latest_event_id").notNull(),
  replayRequired: boolean("replay_required").notNull().default(false),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  learnerDeckItemUnique: uniqueIndex("learning_card_states_learner_deck_item_uq").on(
    table.learnerId, table.deckId, table.itemId,
  ),
  learnerDueIdx: index("learning_card_states_learner_due_idx").on(table.learnerId, table.dueAt),
}));

export const learningMasteryEvidence = pgTable("learning_mastery_evidence", {
  id: serial("id").primaryKey(),
  evidenceId: text("evidence_id").notNull(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  benchmarkId: text("benchmark_id").notNull(),
  passed: boolean("passed").notNull(),
  score: doublePrecision("score"),
  verifiedAt: timestamp("verified_at", { withTimezone: true }).notNull(),
  evidence: jsonb("evidence").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  evidenceIdUnique: uniqueIndex("learning_mastery_evidence_evidence_id_uq").on(table.evidenceId),
  learnerItemIdx: index("learning_mastery_evidence_learner_item_idx").on(
    table.learnerId, table.deckId, table.itemId,
  ),
}));

/**
 * Owner-scoped CRM persistence for the DreamCo Lead Engine.
 * Access is additionally protected by PostgreSQL RLS in migration 0002.
 */
export const leadEngineRecords = pgTable("lead_engine_records", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  leadId: text("lead_id").notNull(),
  organizationName: text("organization_name").notNull(),
  stage: text("stage").notNull(),
  qualificationScore: integer("qualification_score").notNull().default(0),
  qualificationTier: text("qualification_tier").notNull().default("cold"),
  suppressionStatus: text("suppression_status").notNull().default("active"),
  payload: jsonb("payload").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerLeadUnique: uniqueIndex("lead_engine_records_owner_lead_uq").on(table.ownerId, table.leadId),
  ownerStageIdx: index("lead_engine_records_owner_stage_idx").on(table.ownerId, table.stage),
  ownerUpdatedIdx: index("lead_engine_records_owner_updated_idx").on(table.ownerId, table.updatedAt),
}));

export const leadEngineActivities = pgTable("lead_engine_activities", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  leadId: text("lead_id").notNull(),
  eventId: text("event_id").notNull(),
  eventType: text("event_type").notNull(),
  details: jsonb("details").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerEventUnique: uniqueIndex("lead_engine_activities_owner_event_uq").on(table.ownerId, table.eventId),
  ownerLeadTimeIdx: index("lead_engine_activities_owner_lead_time_idx").on(table.ownerId, table.leadId, table.createdAt),
  ownerLeadFk: foreignKey({
    columns: [table.ownerId, table.leadId],
    foreignColumns: [leadEngineRecords.ownerId, leadEngineRecords.leadId],
    name: "lead_engine_activities_owner_lead_fk",
  }).onDelete("cascade"),
}));

export type LeadEngineRecordRow = typeof leadEngineRecords.$inferSelect;
export type LeadEngineActivityRow = typeof leadEngineActivities.$inferSelect;


/** Owner-scoped Buddy communication settings and mobile bridge state. */
export const communicationTwinSettings = pgTable("communication_twin_settings", {
  ownerId: text("owner_id").primaryKey(),
  settings: jsonb("settings").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
});

export const mobileBridgeDevices = pgTable("mobile_bridge_devices", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  platform: text("platform").notNull(),
  provider: text("provider").notNull(),
  enabled: boolean("enabled").notNull().default(false),
  sourceConsentGranted: boolean("source_consent_granted").notNull().default(false),
  secretReference: text("secret_reference").notNull(),
  allowedContactIds: jsonb("allowed_contact_ids").notNull().default(sql`'[]'::jsonb`),
  revokedAt: timestamp("revoked_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceUnique: unique("mobile_bridge_devices_owner_device_uq").on(table.ownerId, table.deviceId),
  ownerEnabledIdx: index("mobile_bridge_devices_owner_enabled_idx").on(table.ownerId, table.enabled),
}));

export const mobileBridgeContactMappings = pgTable("mobile_bridge_contact_mappings", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  providerContactHash: text("provider_contact_hash").notNull(),
  providerContactCiphertext: text("provider_contact_ciphertext").notNull(),
  providerContactIv: text("provider_contact_iv").notNull(),
  providerContactTag: text("provider_contact_tag").notNull(),
  contactId: text("contact_id").notNull(),
  revokedAt: timestamp("revoked_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceProviderHashUnique: uniqueIndex("mobile_bridge_contact_mapping_owner_device_hash_uq").on(
    table.ownerId, table.deviceId, table.providerContactHash,
  ),
  ownerDeviceContactIdx: index("mobile_bridge_contact_mapping_owner_device_contact_idx").on(
    table.ownerId, table.deviceId, table.contactId,
  ),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_contact_mapping_owner_device_fk",
  }).onDelete("cascade"),
}));

export const mobileBridgeReplayEvents = pgTable("mobile_bridge_replay_events", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  eventId: text("event_id").notNull(),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceEventUnique: uniqueIndex("mobile_bridge_replay_owner_device_event_uq").on(
    table.ownerId, table.deviceId, table.eventId,
  ),
  expiresAtIdx: index("mobile_bridge_replay_expires_at_idx").on(table.expiresAt),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_replay_owner_device_fk",
  }).onDelete("cascade"),
}));

/** Only generated drafts are stored; inbound raw message bodies are never persisted. */
export const communicationTwinDrafts = pgTable("communication_twin_drafts", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  draftId: text("draft_id").notNull(),
  deviceId: text("device_id").notNull(),
  messageId: text("message_id").notNull(),
  contactId: text("contact_id").notNull(),
  channel: text("channel").notNull(),
  draftBodyCiphertext: text("draft_body_ciphertext").notNull(),
  draftBodyIv: text("draft_body_iv").notNull(),
  draftBodyTag: text("draft_body_tag").notNull(),
  status: text("status").notNull().default("pending_approval"),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDraftUnique: uniqueIndex("communication_twin_drafts_owner_draft_uq").on(table.ownerId, table.draftId),
  ownerDeviceMessageUnique: uniqueIndex("communication_twin_drafts_owner_device_message_uq").on(
    table.ownerId, table.deviceId, table.messageId,
  ),
  ownerStatusIdx: index("communication_twin_drafts_owner_status_idx").on(table.ownerId, table.status),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "communication_twin_drafts_owner_device_fk",
  }).onDelete("cascade"),
}));

export const communicationTwinAuditEvents = pgTable("communication_twin_audit_events", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id"),
  action: text("action").notNull(),
  channel: text("channel").notNull(),
  contactId: text("contact_id").notNull(),
  decision: text("decision").notNull(),
  reason: text("reason").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerTimeIdx: index("communication_twin_audit_owner_time_idx").on(table.ownerId, table.createdAt),
}));

export const mobileBridgeDeliveryReceipts = pgTable("mobile_bridge_delivery_receipts", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  idempotencyKey: text("idempotency_key").notNull(),
  providerMessageId: text("provider_message_id").notNull(),
  contactId: text("contact_id").notNull(),
  channel: text("channel").notNull(),
  status: text("status").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceIdempotencyUnique: uniqueIndex("mobile_bridge_delivery_owner_device_idempotency_uq").on(
    table.ownerId, table.deviceId, table.idempotencyKey,
  ),
  ownerTimeIdx: index("mobile_bridge_delivery_owner_time_idx").on(table.ownerId, table.createdAt),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_delivery_owner_device_fk",
  }).onDelete("cascade"),
}));
`),
}));

export const BOT_OPERATIONAL_MODES = [
  "sandbox",
  "live",
  "offline",
] as const;

export type BotOperationalMode = (typeof BOT_OPERATIONAL_MODES)[number];

export const botProfiles = pgTable("bot_profiles", {
  id: serial("id").primaryKey(),
  slug: text("slug").notNull().unique(),
  displayName: text("display_name").notNull(),
  systemPrompt: text("system_prompt").notNull(),
  traits: jsonb("traits").notNull().default(sql`'{}'::jsonb`),
  isDefault: boolean("is_default").notNull().default(false),
  division: text("division").notNull().default("CommandCore"),
  category: text("category").notNull().default("general"),
  tier: text("tier").notNull().default("free"),
  description: text("description").notNull().default(""),
  capabilities: jsonb("capabilities").notNull().default(sql`'[]'::jsonb`),
  revenueModel: text("revenue_model").notNull().default(""),
  targetUsers: text("target_users").notNull().default(""),
  status: text("bot_status").notNull().default("active"),
  priceRange: text("price_range").notNull().default(""),
  autonomyLevel: text("autonomy_level").notNull().default("guided"),
  operationalMode: text("operational_mode").notNull().default("sandbox"),
});

export const autonomousTasks = pgTable("autonomous_tasks", {
  id: serial("id").primaryKey(),
  title: text("title").notNull(),
  objective: text("objective").notNull(),
  status: text("status").notNull().default("pending"),
  priority: integer("priority").notNull().default(3),
  autonomyMode: text("autonomy_mode").notNull().default("guided"),
  division: text("division").notNull().default("CommandCore"),
  assignedBotId: integer("assigned_bot_id"),
  lastRunAt: timestamp("last_run_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const taskRuns = pgTable("task_runs", {
  id: serial("id").primaryKey(),
  taskId: integer("task_id")
    .notNull()
    .references(() => autonomousTasks.id, { onDelete: "cascade" }),
  status: text("status").notNull(),
  summary: text("summary").notNull().default(""),
  output: jsonb("output").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const empireSettings = pgTable("empire_settings", {
  id: serial("id").primaryKey(),
  key: text("key").notNull().unique(),
  value: jsonb("value").notNull().default(sql`'{}'::jsonb`),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
});

export const botMetrics = pgTable("bot_metrics", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  cpuUsage: integer("cpu_usage").notNull().default(0),
  memoryUsage: integer("memory_usage").notNull().default(0),
  apiCalls: integer("api_calls").notNull().default(0),
  taskDuration: integer("task_duration").notNull().default(0),
  errorsCount: integer("errors_count").notNull().default(0),
  uptime: integer("uptime").notNull().default(100),
  tasksCompleted: integer("tasks_completed").notNull().default(0),
  tasksFailed: integer("tasks_failed").notNull().default(0),
  revenue: integer("revenue").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botErrors = pgTable("bot_errors", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  taskId: integer("task_id"),
  errorType: text("error_type").notNull(),
  stackTrace: text("stack_trace").notNull().default(""),
  resolved: boolean("resolved").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botInteractions = pgTable("bot_interactions", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  userId: text("user_id").notNull().default("system"),
  inputText: text("input_text").notNull(),
  outputText: text("output_text").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const botFinancials = pgTable("bot_financials", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").notNull().references(() => botProfiles.id, { onDelete: "cascade" }),
  transactionType: text("transaction_type").notNull(),
  amount: integer("amount").notNull().default(0),
  currency: text("currency").notNull().default("USD"),
  status: text("status").notNull().default("pending"),
  metadata: jsonb("metadata").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const alertRules = pgTable("alert_rules", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  trigger: text("trigger").notNull(),
  action: text("action").notNull(),
  threshold: integer("threshold").notNull().default(5),
  enabled: boolean("enabled").notNull().default(true),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertConversationSchema = createInsertSchema(conversations).omit({
  id: true,
  createdAt: true,
});

export const insertMessageSchema = createInsertSchema(messages).omit({
  id: true,
  createdAt: true,
});

export const insertBotProfileSchema = createInsertSchema(botProfiles).omit({
  id: true,
});

export const insertAutonomousTaskSchema = createInsertSchema(autonomousTasks).omit({
  id: true,
  createdAt: true,
  lastRunAt: true,
});

export const insertTaskRunSchema = createInsertSchema(taskRuns).omit({
  id: true,
  createdAt: true,
});

export const insertEmpireSettingSchema = createInsertSchema(empireSettings).omit({
  id: true,
  updatedAt: true,
});

export type Conversation = typeof conversations.$inferSelect;
export type InsertConversation = z.infer<typeof insertConversationSchema>;

export type Message = typeof messages.$inferSelect;
export type InsertMessage = z.infer<typeof insertMessageSchema>;

export type BotProfile = typeof botProfiles.$inferSelect;
export type InsertBotProfile = z.infer<typeof insertBotProfileSchema>;

export type AutonomousTask = typeof autonomousTasks.$inferSelect;
export type InsertAutonomousTask = z.infer<typeof insertAutonomousTaskSchema>;

export type TaskRun = typeof taskRuns.$inferSelect;
export type InsertTaskRun = z.infer<typeof insertTaskRunSchema>;

export type EmpireSetting = typeof empireSettings.$inferSelect;
export type InsertEmpireSetting = z.infer<typeof insertEmpireSettingSchema>;

export type CreateConversationRequest = InsertConversation;
export type CreateMessageRequest = { content: string; botSlug?: string };
export type CreateMessageResponse = { message: Message; assistantMessage?: Message };

export type CreateBotProfileRequest = InsertBotProfile;
export type UpdateBotProfileRequest = Partial<InsertBotProfile>;

export type CreateAutonomousTaskRequest = InsertAutonomousTask;
export type UpdateAutonomousTaskRequest = Partial<InsertAutonomousTask>;

export type CreateTaskRunRequest = InsertTaskRun;

export type ConversationResponse = Conversation;
export type MessageResponse = Message;
export type BotProfileResponse = BotProfile;
export type AutonomousTaskResponse = AutonomousTask;
export type TaskRunResponse = TaskRun;

export const insertBotMetricSchema = createInsertSchema(botMetrics).omit({ id: true, createdAt: true });
export const insertBotErrorSchema = createInsertSchema(botErrors).omit({ id: true, createdAt: true });
export const insertBotInteractionSchema = createInsertSchema(botInteractions).omit({ id: true, createdAt: true });
export const insertBotFinancialSchema = createInsertSchema(botFinancials).omit({ id: true, createdAt: true });
export const insertAlertRuleSchema = createInsertSchema(alertRules).omit({ id: true, createdAt: true });

export type BotMetric = typeof botMetrics.$inferSelect;
export type InsertBotMetric = z.infer<typeof insertBotMetricSchema>;
export type BotError = typeof botErrors.$inferSelect;
export type InsertBotError = z.infer<typeof insertBotErrorSchema>;
export type BotInteraction = typeof botInteractions.$inferSelect;
export type InsertBotInteraction = z.infer<typeof insertBotInteractionSchema>;
export type BotFinancial = typeof botFinancials.$inferSelect;
export type InsertBotFinancial = z.infer<typeof insertBotFinancialSchema>;
export type AlertRule = typeof alertRules.$inferSelect;
export type InsertAlertRule = z.infer<typeof insertAlertRuleSchema>;

export const TASK_STATUSES = [
  "pending",
  "running",
  "paused",
  "complete",
  "failed",
] as const;

export type TaskStatus = (typeof TASK_STATUSES)[number];

export const BOT_CATEGORIES = [
  "general", "trading", "portfolio", "analytics", "research",
  "sales", "marketing", "infrastructure", "automation", "content",
  "security", "compliance", "gaming", "real-estate", "retail",
  "finance", "data", "global", "services", "system",
] as const;

export type BotCategory = (typeof BOT_CATEGORIES)[number];

export interface DivisionStats {
  division: Division;
  botCount: number;
  activeTasks: number;
  completedTasks: number;
  revenue: string;
}

export interface EmpireOverview {
  totalBots: number;
  totalDivisions: number;
  activeTasks: number;
  completedTasks: number;
  autonomyMode: AutonomyMode;
  divisions: DivisionStats[];
}

export interface BotHealthSummary {
  totalBots: number;
  activeBots: number;
  pausedBots: number;
  totalErrors: number;
  avgUptime: number;
  totalRevenue: number;
  totalApiCalls: number;
  totalTasksCompleted: number;
}

export interface DivisionMetrics {
  division: string;
  botCount: number;
  totalRevenue: number;
  totalErrors: number;
  avgUptime: number;
  activeBots: number;
}

export const DEAL_TYPES = ["real_estate", "car"] as const;
export type DealType = (typeof DEAL_TYPES)[number];

export const DEAL_STATUSES = ["green", "yellow", "red"] as const;
export type DealStatus = (typeof DEAL_STATUSES)[number];

export const deals = pgTable("deals", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  dealType: text("deal_type").notNull().default("real_estate"),
  status: text("status").notNull().default("red"),
  inputs: jsonb("inputs").notNull().default(sql`'{}'::jsonb`),
  results: jsonb("results").notNull().default(sql`'{}'::jsonb`),
  netProfit: integer("net_profit").notNull().default(0),
  roi: integer("roi").notNull().default(0),
  capitalEfficiency: integer("capital_efficiency").notNull().default(0),
  daysHeld: integer("days_held").notNull().default(0),
  cashInvested: integer("cash_invested").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertDealSchema = createInsertSchema(deals).omit({ id: true, createdAt: true });
export type Deal = typeof deals.$inferSelect;
export type InsertDeal = z.infer<typeof insertDealSchema>;

export const DEBUG_EVENT_CATEGORIES = [
  "syntax_error", "runtime_crash", "api_failure", "auth_error",
  "logic_bug", "performance_issue", "ux_friction", "revenue_leak",
  "security_risk", "infinite_loop", "model_drift", "cost_explosion",
] as const;
export type DebugEventCategory = (typeof DEBUG_EVENT_CATEGORIES)[number];

export const DEBUG_EVENT_STATUSES = ["open", "investigating", "resolved", "ignored"] as const;
export type DebugEventStatus = (typeof DEBUG_EVENT_STATUSES)[number];

export const AUTO_FIX_STATUSES = ["queued", "applied", "rejected"] as const;
export type AutoFixStatus = (typeof AUTO_FIX_STATUSES)[number];

export const debugEvents = pgTable("debug_events", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  taskId: integer("task_id"),
  category: text("category").notNull().default("runtime_crash"),
  severity: integer("severity").notNull().default(5),
  revenueImpact: integer("revenue_impact").notNull().default(0),
  fixPriority: integer("fix_priority").notNull().default(5),
  status: text("status").notNull().default("open"),
  summary: text("summary").notNull(),
  details: jsonb("details").notNull().default(sql`'{}'::jsonb`),
  resolution: text("resolution"),
  resolvedAt: timestamp("resolved_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const autoFixes = pgTable("auto_fixes", {
  id: serial("id").primaryKey(),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  confidence: integer("confidence").notNull().default(0),
  status: text("status").notNull().default("queued"),
  patchSummary: text("patch_summary").notNull(),
  codeBefore: text("code_before").notNull().default(""),
  codeAfter: text("code_after").notNull().default(""),
  appliedAt: timestamp("applied_at"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const revenueLeaks = pgTable("revenue_leaks", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  leakType: text("leak_type").notNull(),
  impactEstimate: integer("impact_estimate").notNull().default(0),
  status: text("status").notNull().default("open"),
  notes: text("notes").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const securityScans = pgTable("security_scans", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  debugEventId: integer("debug_event_id").references(() => debugEvents.id, { onDelete: "cascade" }),
  scanType: text("scan_type").notNull(),
  severity: integer("severity").notNull().default(5),
  status: text("status").notNull().default("open"),
  finding: text("finding").notNull(),
  mitigation: text("mitigation").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertDebugEventSchema = createInsertSchema(debugEvents).omit({ id: true, createdAt: true, resolvedAt: true });
export const insertAutoFixSchema = createInsertSchema(autoFixes).omit({ id: true, createdAt: true, appliedAt: true });
export const insertRevenueLeakSchema = createInsertSchema(revenueLeaks).omit({ id: true, createdAt: true });
export const insertSecurityScanSchema = createInsertSchema(securityScans).omit({ id: true, createdAt: true });

export type DebugEvent = typeof debugEvents.$inferSelect;
export type InsertDebugEvent = z.infer<typeof insertDebugEventSchema>;
export type AutoFix = typeof autoFixes.$inferSelect;
export type InsertAutoFix = z.infer<typeof insertAutoFixSchema>;
export type RevenueLeak = typeof revenueLeaks.$inferSelect;
export type InsertRevenueLeak = z.infer<typeof insertRevenueLeakSchema>;
export type SecurityScan = typeof securityScans.$inferSelect;
export type InsertSecurityScan = z.infer<typeof insertSecurityScanSchema>;

export interface DebugOverview {
  globalHealthScore: number;
  openEvents: number;
  criticalEvents: number;
  totalAutoFixes: number;
  appliedFixes: number;
  queuedFixes: number;
  rejectedFixes: number;
  totalRevenueLeaks: number;
  openRevenueLeaks: number;
  revenueAtRisk: number;
  totalSecurityIssues: number;
  openSecurityIssues: number;
  avgSeverity: number;
  eventsToday: number;
  fixSuccessRate: number;
}

export const ALERT_TRIGGERS = [
  "task_fail_consecutive",
  "cpu_high",
  "unauthorized_access",
  "model_drift",
  "high_error_rate",
  "revenue_drop",
  "bot_offline",
] as const;

export type AlertTrigger = (typeof ALERT_TRIGGERS)[number];

export const formulas = pgTable("formulas", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  category: text("category").notNull(),
  description: text("description").notNull(),
  formula: text("formula").notNull(),
  variables: jsonb("variables").notNull().default(sql`'[]'::jsonb`),
  target: text("target").notNull().default(""),
  tags: jsonb("tags").notNull().default(sql`'[]'::jsonb`),
  isSystem: boolean("is_system").notNull().default(false),
});

export const insertFormulaSchema = createInsertSchema(formulas).omit({ id: true });
export type Formula = typeof formulas.$inferSelect;
export type InsertFormula = z.infer<typeof insertFormulaSchema>;

export const PLATFORM_TYPES = [
  "telegram", "slack", "sms", "webhook", "api", "discord", "zoom", "roku", "mobile", "gaming",
] as const;
export type PlatformType = (typeof PLATFORM_TYPES)[number];

export const platformConnections = pgTable("platform_connections", {
  id: serial("id").primaryKey(),
  platform: text("platform").notNull(),
  name: text("name").notNull(),
  callbackUrl: text("webhook_url").notNull().default(""),
  secretReference: text("api_key").notNull().default(""),
  status: text("status").notNull().default("disconnected"),
  config: jsonb("config").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertPlatformConnectionSchema = createInsertSchema(platformConnections).omit({ id: true, createdAt: true });
export type PlatformConnection = typeof platformConnections.$inferSelect;
export type InsertPlatformConnection = z.infer<typeof insertPlatformConnectionSchema>;

export const plugins = pgTable("plugins", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  slug: text("slug").notNull().unique(),
  description: text("description").notNull(),
  category: text("category").notNull().default("general"),
  author: text("author").notNull().default("DreamCo"),
  version: text("version").notNull().default("1.0.0"),
  downloads: integer("downloads").notNull().default(0),
  rating: integer("rating").notNull().default(0),
  status: text("status").notNull().default("published"),
  config: jsonb("config").notNull().default(sql`'{}'::jsonb`),
  capabilities: jsonb("capabilities").notNull().default(sql`'[]'::jsonb`),
  installed: boolean("installed").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertPluginSchema = createInsertSchema(plugins).omit({ id: true, createdAt: true });
export type Plugin = typeof plugins.$inferSelect;
export type InsertPlugin = z.infer<typeof insertPluginSchema>;

export const botMemory = pgTable("bot_memory", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  key: text("key").notNull(),
  value: text("value").notNull(),
  category: text("category").notNull().default("general"),
  pinned: boolean("pinned").notNull().default(false),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertBotMemorySchema = createInsertSchema(botMemory).omit({ id: true, createdAt: true });
export type BotMemory = typeof botMemory.$inferSelect;
export type InsertBotMemory = z.infer<typeof insertBotMemorySchema>;

export const systemSnapshots = pgTable("system_snapshots", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  description: text("description").notNull().default(""),
  snapshotData: jsonb("snapshot_data").notNull().default(sql`'{}'::jsonb`),
  botCount: integer("bot_count").notNull().default(0),
  taskCount: integer("task_count").notNull().default(0),
  settingsCount: integer("settings_count").notNull().default(0),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertSystemSnapshotSchema = createInsertSchema(systemSnapshots).omit({ id: true, createdAt: true });
export type SystemSnapshot = typeof systemSnapshots.$inferSelect;
export type InsertSystemSnapshot = z.infer<typeof insertSystemSnapshotSchema>;

export const commandCenterRecords = pgTable("command_center_records", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  recordType: text("record_type").notNull(),
  recordKey: text("record_key").notNull(),
  source: text("source").notNull(),
  status: text("status").notNull().default("catalogued"),
  payload: jsonb("payload").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at").defaultNow().notNull(),
  updatedAt: timestamp("updated_at").defaultNow().notNull(),
}, (table) => ({
  ownerTypeKeyUnique: uniqueIndex("command_center_records_owner_type_key_uq").on(table.ownerId, table.recordType, table.recordKey),
  ownerUpdatedAtIdx: index("command_center_records_owner_updated_at_idx").on(table.ownerId, table.updatedAt.desc()),
}));

export const costEvents = pgTable("cost_events", {
  id: serial("id").primaryKey(),
  botId: integer("bot_id").references(() => botProfiles.id, { onDelete: "cascade" }),
  service: text("service").notNull().default("openai"),
  tokens: integer("tokens").notNull().default(0),
  cost: integer("cost").notNull().default(0),
  endpoint: text("endpoint").notNull().default(""),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const insertCostEventSchema = createInsertSchema(costEvents).omit({ id: true, createdAt: true });
export type CostEvent = typeof costEvents.$inferSelect;
export type InsertCostEvent = z.infer<typeof insertCostEventSchema>;

// ── Bot Activity API response types ──────────────────────────────────────────

export interface BotActivityItem {
  id: number;
  slug: string;
  displayName: string;
  division: string;
  tier: string;
  status: string;
  memoryCount: number;
  lastLearning: string | null;
  lastActive: string | null;
}

export interface BotActivityResponse {
  totalBots: number;
  totalConversations: number;
  bots: BotActivityItem[];
}


// Shared Buddy spaced-repetition persistence. Review history and mastery
// evidence are separate ledgers: recall never silently grants mastery.
export const learningReviewHistory = pgTable("learning_review_history", {
  id: serial("id").primaryKey(),
  eventId: text("event_id").notNull(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  schedulerName: text("scheduler_name").notNull(),
  schedulerVersion: text("scheduler_version").notNull(),
  rating: integer("rating").notNull(),
  reviewedAt: timestamp("reviewed_at", { withTimezone: true }).notNull(),
  dueAt: timestamp("due_at", { withTimezone: true }).notNull(),
  priorState: jsonb("prior_state").notNull(),
  resultingState: jsonb("resulting_state").notNull(),
  predictedRetrievability: doublePrecision("predicted_retrievability"),
  actualRecall: boolean("actual_recall").notNull(),
  desiredRetention: doublePrecision("desired_retention"),
  schedulerConfig: jsonb("scheduler_config").notNull().default(sql`'{}'::jsonb`),
  parameterSetId: text("parameter_set_id"),
  provenance: jsonb("provenance").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  eventIdUnique: uniqueIndex("learning_review_history_event_id_uq").on(table.eventId),
  learnerItemTimeIdx: index("learning_review_history_learner_item_time_idx").on(
    table.learnerId, table.deckId, table.itemId, table.reviewedAt,
  ),
}));

export const learningCardStates = pgTable("learning_card_states", {
  id: serial("id").primaryKey(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  schedulerName: text("scheduler_name").notNull(),
  schedulerVersion: text("scheduler_version").notNull(),
  state: jsonb("state").notNull(),
  dueAt: timestamp("due_at", { withTimezone: true }).notNull(),
  lastReviewedAt: timestamp("last_reviewed_at", { withTimezone: true }).notNull(),
  desiredRetention: doublePrecision("desired_retention"),
  parameterSetId: text("parameter_set_id"),
  latestEventId: text("latest_event_id").notNull(),
  replayRequired: boolean("replay_required").notNull().default(false),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  learnerDeckItemUnique: uniqueIndex("learning_card_states_learner_deck_item_uq").on(
    table.learnerId, table.deckId, table.itemId,
  ),
  learnerDueIdx: index("learning_card_states_learner_due_idx").on(table.learnerId, table.dueAt),
}));

export const learningMasteryEvidence = pgTable("learning_mastery_evidence", {
  id: serial("id").primaryKey(),
  evidenceId: text("evidence_id").notNull(),
  learnerId: text("learner_id").notNull(),
  deckId: text("deck_id").notNull(),
  itemId: text("item_id").notNull(),
  divisionIds: jsonb("division_ids").notNull().default(sql`'[]'::jsonb`),
  benchmarkId: text("benchmark_id").notNull(),
  passed: boolean("passed").notNull(),
  score: doublePrecision("score"),
  verifiedAt: timestamp("verified_at", { withTimezone: true }).notNull(),
  evidence: jsonb("evidence").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  evidenceIdUnique: uniqueIndex("learning_mastery_evidence_evidence_id_uq").on(table.evidenceId),
  learnerItemIdx: index("learning_mastery_evidence_learner_item_idx").on(
    table.learnerId, table.deckId, table.itemId,
  ),
}));

/**
 * Owner-scoped CRM persistence for the DreamCo Lead Engine.
 * Access is additionally protected by PostgreSQL RLS in migration 0002.
 */
export const leadEngineRecords = pgTable("lead_engine_records", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  leadId: text("lead_id").notNull(),
  organizationName: text("organization_name").notNull(),
  stage: text("stage").notNull(),
  qualificationScore: integer("qualification_score").notNull().default(0),
  qualificationTier: text("qualification_tier").notNull().default("cold"),
  suppressionStatus: text("suppression_status").notNull().default("active"),
  payload: jsonb("payload").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerLeadUnique: uniqueIndex("lead_engine_records_owner_lead_uq").on(table.ownerId, table.leadId),
  ownerStageIdx: index("lead_engine_records_owner_stage_idx").on(table.ownerId, table.stage),
  ownerUpdatedIdx: index("lead_engine_records_owner_updated_idx").on(table.ownerId, table.updatedAt),
}));

export const leadEngineActivities = pgTable("lead_engine_activities", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  leadId: text("lead_id").notNull(),
  eventId: text("event_id").notNull(),
  eventType: text("event_type").notNull(),
  details: jsonb("details").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerEventUnique: uniqueIndex("lead_engine_activities_owner_event_uq").on(table.ownerId, table.eventId),
  ownerLeadTimeIdx: index("lead_engine_activities_owner_lead_time_idx").on(table.ownerId, table.leadId, table.createdAt),
  ownerLeadFk: foreignKey({
    columns: [table.ownerId, table.leadId],
    foreignColumns: [leadEngineRecords.ownerId, leadEngineRecords.leadId],
    name: "lead_engine_activities_owner_lead_fk",
  }).onDelete("cascade"),
}));

export type LeadEngineRecordRow = typeof leadEngineRecords.$inferSelect;
export type LeadEngineActivityRow = typeof leadEngineActivities.$inferSelect;


/** Owner-scoped Buddy communication settings and mobile bridge state. */
export const communicationTwinSettings = pgTable("communication_twin_settings", {
  ownerId: text("owner_id").primaryKey(),
  settings: jsonb("settings").notNull().default(sql`'{}'::jsonb`),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
});

export const mobileBridgeDevices = pgTable("mobile_bridge_devices", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  platform: text("platform").notNull(),
  provider: text("provider").notNull(),
  enabled: boolean("enabled").notNull().default(false),
  sourceConsentGranted: boolean("source_consent_granted").notNull().default(false),
  secretReference: text("secret_reference").notNull(),
  allowedContactIds: jsonb("allowed_contact_ids").notNull().default(sql`'[]'::jsonb`),
  revokedAt: timestamp("revoked_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceUnique: unique("mobile_bridge_devices_owner_device_uq").on(table.ownerId, table.deviceId),
  ownerEnabledIdx: index("mobile_bridge_devices_owner_enabled_idx").on(table.ownerId, table.enabled),
}));

export const mobileBridgeContactMappings = pgTable("mobile_bridge_contact_mappings", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  providerContactHash: text("provider_contact_hash").notNull(),
  providerContactCiphertext: text("provider_contact_ciphertext").notNull(),
  providerContactIv: text("provider_contact_iv").notNull(),
  providerContactTag: text("provider_contact_tag").notNull(),
  contactId: text("contact_id").notNull(),
  revokedAt: timestamp("revoked_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceProviderHashUnique: uniqueIndex("mobile_bridge_contact_mapping_owner_device_hash_uq").on(
    table.ownerId, table.deviceId, table.providerContactHash,
  ),
  ownerDeviceContactIdx: index("mobile_bridge_contact_mapping_owner_device_contact_idx").on(
    table.ownerId, table.deviceId, table.contactId,
  ),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_contact_mapping_owner_device_fk",
  }).onDelete("cascade"),
}));

export const mobileBridgeReplayEvents = pgTable("mobile_bridge_replay_events", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  eventId: text("event_id").notNull(),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceEventUnique: uniqueIndex("mobile_bridge_replay_owner_device_event_uq").on(
    table.ownerId, table.deviceId, table.eventId,
  ),
  expiresAtIdx: index("mobile_bridge_replay_expires_at_idx").on(table.expiresAt),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_replay_owner_device_fk",
  }).onDelete("cascade"),
}));

/** Only generated drafts are stored; inbound raw message bodies are never persisted. */
export const communicationTwinDrafts = pgTable("communication_twin_drafts", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  draftId: text("draft_id").notNull(),
  deviceId: text("device_id").notNull(),
  messageId: text("message_id").notNull(),
  contactId: text("contact_id").notNull(),
  channel: text("channel").notNull(),
  draftBodyCiphertext: text("draft_body_ciphertext").notNull(),
  draftBodyIv: text("draft_body_iv").notNull(),
  draftBodyTag: text("draft_body_tag").notNull(),
  status: text("status").notNull().default("pending_approval"),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
  updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDraftUnique: uniqueIndex("communication_twin_drafts_owner_draft_uq").on(table.ownerId, table.draftId),
  ownerDeviceMessageUnique: uniqueIndex("communication_twin_drafts_owner_device_message_uq").on(
    table.ownerId, table.deviceId, table.messageId,
  ),
  ownerStatusIdx: index("communication_twin_drafts_owner_status_idx").on(table.ownerId, table.status),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "communication_twin_drafts_owner_device_fk",
  }).onDelete("cascade"),
}));

export const communicationTwinAuditEvents = pgTable("communication_twin_audit_events", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id"),
  action: text("action").notNull(),
  channel: text("channel").notNull(),
  contactId: text("contact_id").notNull(),
  decision: text("decision").notNull(),
  reason: text("reason").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerTimeIdx: index("communication_twin_audit_owner_time_idx").on(table.ownerId, table.createdAt),
}));

export const mobileBridgeDeliveryReceipts = pgTable("mobile_bridge_delivery_receipts", {
  id: serial("id").primaryKey(),
  ownerId: text("owner_id").notNull(),
  deviceId: text("device_id").notNull(),
  idempotencyKey: text("idempotency_key").notNull(),
  providerMessageId: text("provider_message_id").notNull(),
  contactId: text("contact_id").notNull(),
  channel: text("channel").notNull(),
  status: text("status").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
}, (table) => ({
  ownerDeviceIdempotencyUnique: uniqueIndex("mobile_bridge_delivery_owner_device_idempotency_uq").on(
    table.ownerId, table.deviceId, table.idempotencyKey,
  ),
  ownerTimeIdx: index("mobile_bridge_delivery_owner_time_idx").on(table.ownerId, table.createdAt),
  ownerDeviceFk: foreignKey({
    columns: [table.ownerId, table.deviceId],
    foreignColumns: [mobileBridgeDevices.ownerId, mobileBridgeDevices.deviceId],
    name: "mobile_bridge_delivery_owner_device_fk",
  }).onDelete("cascade"),
}));

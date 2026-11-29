import { z } from "zod";

export const CUSTOMER_TENANT_ROLES = ["owner", "admin", "model_manager", "member", "viewer"] as const;
export const CUSTOMER_TENANT_ACTIONS = ["read", "create", "update", "train", "deploy", "export", "publish", "delete"] as const;

export const customerTenantMembershipContextSchema = z.object({
  tenantId: z.string().trim().min(3).max(120).regex(/^[A-Za-z0-9_.:-]+$/),
  userId: z.string().trim().min(3).max(160).regex(/^[A-Za-z0-9_.:@/-]+$/),
  role: z.enum(CUSTOMER_TENANT_ROLES),
  status: z.enum(["active", "suspended", "revoked"]),
}).strict();

export type CustomerTenantMembershipContext = z.infer<typeof customerTenantMembershipContextSchema>;
export type CustomerTenantAction = (typeof CUSTOMER_TENANT_ACTIONS)[number];

export const customerModelProjectCreateSchema = z.object({
  name: z.string().trim().min(2).max(160),
  categoryIds: z.array(z.string().trim().min(2).max(120).regex(/^[a-z0-9][a-z0-9-]*$/)).max(30).default([]),
  purpose: z.string().trim().min(20).max(2_000),
  desiredDeliverable: z.enum(["adapter", "full_weights", "hosted_endpoint", "retrieval_package", "source_code"]),
  visibility: z.enum(["private", "team"]).default("private"),
  computeMode: z.enum(["local", "dedicated_hosted", "shared_hosted"]).default("local"),
  budgetCapUsd: z.number().finite().min(0).max(100_000).default(0),
  dataUse: z.enum(["retrieval_only", "private_training"]).default("retrieval_only"),
  customerDataMayImproveSharedModels: z.literal(false).default(false),
  externalTeacherUse: z.literal(false).default(false),
}).strict().superRefine((value, context) => {
  if (new Set(value.categoryIds).size !== value.categoryIds.length) {
    context.addIssue({ code: z.ZodIssueCode.custom, path: ["categoryIds"], message: "Category IDs must be unique." });
  }
  if (value.computeMode === "shared_hosted" && value.visibility === "team") {
    context.addIssue({ code: z.ZodIssueCode.custom, path: ["visibility"], message: "Shared hosting must remain private to the owning tenant until isolation is independently verified." });
  }
  if (value.dataUse === "private_training" && value.budgetCapUsd === 0) {
    context.addIssue({ code: z.ZodIssueCode.custom, path: ["budgetCapUsd"], message: "Private training requires an explicit non-zero budget cap or a separately approved zero-cost local run." });
  }
});

export type CustomerModelProjectCreate = z.infer<typeof customerModelProjectCreateSchema>;

export const customerModelProjectRecordSchema = customerModelProjectCreateSchema.extend({
  schema: z.literal("dreamco.customer_model_project.v1"),
  projectId: z.string().uuid(),
  tenantId: z.string().min(3).max(120),
  ownerUserId: z.string().min(3).max(160),
  status: z.enum(["draft", "rights_review", "data_review", "ready_for_training", "training", "evaluating", "approved", "blocked", "retired"]),
  trainingExecutionPerformed: z.literal(false),
  createdAt: z.string().datetime(),
}).strict();

export type CustomerModelProjectRecord = z.infer<typeof customerModelProjectRecordSchema>;

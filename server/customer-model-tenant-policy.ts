import { randomUUID } from "node:crypto";

import {
  customerModelProjectCreateSchema,
  customerModelProjectRecordSchema,
  customerTenantMembershipContextSchema,
  type CustomerTenantAction,
  type CustomerTenantMembershipContext,
  type CustomerModelProjectCreate,
} from "@shared/customer-model-tenant-contract";

const ROLE_ACTIONS: Record<CustomerTenantMembershipContext["role"], readonly CustomerTenantAction[]> = {
  owner: ["read", "create", "update", "train", "deploy", "export", "publish", "delete"],
  admin: ["read", "create", "update", "train", "deploy", "export", "publish", "delete"],
  model_manager: ["read", "create", "update", "train", "deploy", "export"],
  member: ["read", "create"],
  viewer: ["read"],
};

export type CustomerModelAuthorization =
  | { allowed: true; reason: "authorized"; tenantId: string; userId: string; action: CustomerTenantAction }
  | { allowed: false; reason: "invalid_context" | "membership_inactive" | "tenant_mismatch" | "role_insufficient"; action: CustomerTenantAction };

export function authorizeCustomerModelAction(
  contextInput: unknown,
  resourceTenantId: string,
  action: CustomerTenantAction,
): CustomerModelAuthorization {
  const parsed = customerTenantMembershipContextSchema.safeParse(contextInput);
  if (!parsed.success) return { allowed: false, reason: "invalid_context", action };
  const context = parsed.data;
  if (context.status !== "active") return { allowed: false, reason: "membership_inactive", action };
  if (context.tenantId !== resourceTenantId) return { allowed: false, reason: "tenant_mismatch", action };
  if (!ROLE_ACTIONS[context.role].includes(action)) return { allowed: false, reason: "role_insufficient", action };
  return { allowed: true, reason: "authorized", tenantId: context.tenantId, userId: context.userId, action };
}

/**
 * Build a customer project only from a server-verified membership context.
 * Tenant and owner identifiers are deliberately absent from the client request schema.
 */
export function createTenantScopedCustomerModelProject(
  contextInput: unknown,
  requestInput: unknown,
) {
  const context = customerTenantMembershipContextSchema.parse(contextInput);
  const authorization = authorizeCustomerModelAction(context, context.tenantId, "create");
  if (!authorization.allowed) throw new Error(`Customer model project creation denied: ${authorization.reason}`);

  const request = customerModelProjectCreateSchema.parse(requestInput) as CustomerModelProjectCreate;
  return customerModelProjectRecordSchema.parse({
    schema: "dreamco.customer_model_project.v1",
    projectId: randomUUID(),
    tenantId: authorization.tenantId,
    ownerUserId: authorization.userId,
    ...request,
    status: "draft",
    trainingExecutionPerformed: false,
    createdAt: new Date().toISOString(),
  });
}

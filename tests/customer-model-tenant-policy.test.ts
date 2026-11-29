import assert from "node:assert/strict";
import test from "node:test";

import {
  authorizeCustomerModelAction,
  createTenantScopedCustomerModelProject,
} from "../server/customer-model-tenant-policy";

const owner = { tenantId: "tenant-acme", userId: "user-owner", role: "owner", status: "active" } as const;
const member = { tenantId: "tenant-acme", userId: "user-member", role: "member", status: "active" } as const;
const viewer = { tenantId: "tenant-acme", userId: "user-viewer", role: "viewer", status: "active" } as const;
const projectInput = {
  name: "Acme Support Buddy",
  categoryIds: ["business-and-management", "customer-service"],
  purpose: "Answer approved internal support questions using Acme's authorized policies and procedures.",
  desiredDeliverable: "adapter",
};

test("tenant authorization denies cross-tenant access even for an owner in another tenant", () => {
  assert.deepEqual(
    authorizeCustomerModelAction(owner, "tenant-other", "read"),
    { allowed: false, reason: "tenant_mismatch", action: "read" },
  );
});

test("inactive memberships and invalid contexts fail closed", () => {
  assert.equal(authorizeCustomerModelAction({ ...owner, status: "revoked" }, "tenant-acme", "read").reason, "membership_inactive");
  assert.equal(authorizeCustomerModelAction({ tenantId: "tenant-acme" }, "tenant-acme", "read").reason, "invalid_context");
});

test("roles separate viewing, project creation, model training, publishing, and deletion", () => {
  assert.equal(authorizeCustomerModelAction(viewer, "tenant-acme", "read").allowed, true);
  assert.equal(authorizeCustomerModelAction(viewer, "tenant-acme", "create").reason, "role_insufficient");
  assert.equal(authorizeCustomerModelAction(member, "tenant-acme", "create").allowed, true);
  assert.equal(authorizeCustomerModelAction(member, "tenant-acme", "train").reason, "role_insufficient");
  assert.equal(authorizeCustomerModelAction(member, "tenant-acme", "publish").reason, "role_insufficient");
  assert.equal(authorizeCustomerModelAction(owner, "tenant-acme", "delete").allowed, true);
});

test("client cannot choose tenant or owner identity and new customer projects default private", () => {
  const project = createTenantScopedCustomerModelProject(owner, projectInput);
  assert.equal(project.tenantId, "tenant-acme");
  assert.equal(project.ownerUserId, "user-owner");
  assert.equal(project.visibility, "private");
  assert.equal(project.computeMode, "local");
  assert.equal(project.trainingExecutionPerformed, false);
  assert.equal(project.status, "draft");
  assert.throws(() => createTenantScopedCustomerModelProject(owner, { ...projectInput, tenantId: "tenant-other" }), /Unrecognized key/);
  assert.throws(() => createTenantScopedCustomerModelProject(owner, { ...projectInput, ownerUserId: "attacker" }), /Unrecognized key/);
});

test("private training requires an explicit bounded budget", () => {
  assert.throws(() => createTenantScopedCustomerModelProject(owner, {
    ...projectInput,
    dataUse: "private_training",
  }), /budgetCapUsd/);
  const project = createTenantScopedCustomerModelProject(owner, {
    ...projectInput,
    dataUse: "private_training",
    budgetCapUsd: 25,
  });
  assert.equal(project.dataUse, "private_training");
  assert.equal(project.budgetCapUsd, 25);
});

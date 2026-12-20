import assert from "node:assert/strict";
import { billingOwnerAuthorized } from "../server/billing-auth.ts";

const previous = process.env.OWNER_BILLING_TOKEN;
try {
  delete process.env.OWNER_BILLING_TOKEN;
  assert.equal(billingOwnerAuthorized({ header: () => "Bearer owner-secret" }), false);
  process.env.OWNER_BILLING_TOKEN = "owner-secret";
  assert.equal(billingOwnerAuthorized({ header: () => undefined }), false);
  assert.equal(billingOwnerAuthorized({ header: () => "Bearer wrong-secret" }), false);
  assert.equal(billingOwnerAuthorized({ header: () => "owner-secret" }), false);
  assert.equal(billingOwnerAuthorized({ header: () => "Bearer owner-secret" }), true);
  process.env.OWNER_BILLING_TOKEN = "é";
  assert.equal(billingOwnerAuthorized({ header: () => "Bearer x" }), false);
} finally {
  if (previous === undefined) delete process.env.OWNER_BILLING_TOKEN;
  else process.env.OWNER_BILLING_TOKEN = previous;
}
console.log("billing auth passed");

import assert from "node:assert/strict";
import test from "node:test";

import { verifiedClaimEmail } from "../server/oauth-login";

test("only provider-verified email addresses can enter a session", () => {
  const email = "owner@example.com";
  assert.equal(verifiedClaimEmail({ email, email_verified: true }), email);
  assert.equal(verifiedClaimEmail({ email, email_verified: "true" }), email);
  for (const email_verified of [undefined, false, "false"]) assert.equal(verifiedClaimEmail({ email, email_verified }), undefined);
});

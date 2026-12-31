"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  let lastInviteToken = "";

  function authHeaders() {
    const token = byId("accessToken").value.trim();
    if (!token) throw new Error("Paste a valid short-lived bearer token first.");
    return { Authorization: `Bearer ${token}`, "Content-Type": "application/json" };
  }

  async function request(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
      headers: { ...(options.headers || {}), "Cache-Control": "no-store" },
    });
    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json")
      ? await response.json()
      : { detail: "Unexpected response from the service." };
    if (!response.ok) {
      const message = typeof body.detail === "string" ? body.detail : `HTTP ${response.status}`;
      throw new Error(`${response.status}: ${message}`);
    }
    return body;
  }

  function showError(target, error) {
    target.textContent = error instanceof Error ? error.message : "Request failed.";
  }

  byId("clearSession").addEventListener("click", () => {
    byId("accessToken").value = "";
    lastInviteToken = "";
    byId("copyInvite").disabled = true;
    byId("inviteResult").textContent = "Session token and in-memory invite cleared.";
  });

  byId("checkStatus").addEventListener("click", async () => {
    const output = byId("readiness");
    output.textContent = "Checking consent-ledger readiness…";
    try {
      const state = await request("/readyz");
      output.textContent = `Ready: ${state.status}; mode: ${state.mode}; audit chain: ${state.audit_chain_valid ? "valid" : "invalid"}; model inference: disabled; production ready: no.`;
    } catch (error) {
      showError(output, error);
    }
  });

  byId("createInvite").addEventListener("click", async () => {
    const output = byId("inviteResult");
    const button = byId("createInvite");
    button.disabled = true;
    byId("copyInvite").disabled = true;
    lastInviteToken = "";
    output.textContent = "Creating one-time invite…";
    try {
      const projectId = byId("projectId").value.trim();
      const ttlHours = Number(byId("ttlHours").value);
      if (!projectId) throw new Error("Enter a project ID.");
      if (!Number.isInteger(ttlHours) || ttlHours < 1 || ttlHours > 168) {
        throw new Error("Invite expiry must be a whole number from 1 to 168 hours.");
      }
      const result = await request("/v1/projects/invites", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ project_id: projectId, ttl_hours: ttlHours }),
      });
      lastInviteToken = result.invite_token;
      byId("copyInvite").disabled = !lastInviteToken;
      output.textContent = [
        "Invite token created. It is shown once; copy it and deliver it only through a trusted private channel.",
        `Project: ${result.project_id}`,
        `Expires in: ${result.expires_in_hours} hours`,
        `Invite type: ${result.invite_type}`,
        `Consent granted: ${result.consent_granted ? "yes" : "no"}`,
        `Delivery: ${result.delivery}`,
        "",
        lastInviteToken,
        "",
        result.note,
      ].join("\n");
    } catch (error) {
      showError(output, error);
    } finally {
      button.disabled = false;
    }
  });

  byId("copyInvite").addEventListener("click", async () => {
    if (!lastInviteToken) return;
    try {
      await navigator.clipboard.writeText(lastInviteToken);
      byId("inviteResult").textContent += "\n\nCopied to clipboard. Treat this token as a secret.";
    } catch {
      byId("inviteResult").textContent += "\n\nClipboard access unavailable; select and copy the token manually.";
    }
  });

  byId("revokeConsent").addEventListener("click", async () => {
    const output = byId("revokeResult");
    if (!window.confirm("Revoke this identity's consent? This action cannot be undone.")) return;
    const button = byId("revokeConsent");
    button.disabled = true;
    output.textContent = "Submitting revocation…";
    try {
      const projectId = byId("projectId").value.trim();
      const identityId = byId("identityId").value.trim();
      if (!projectId || !identityId) throw new Error("Enter both project ID and identity ID.");
      const result = await request("/v1/consent/revoke", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ project_id: projectId, identity_id: identityId }),
      });
      output.textContent = `Identity ${result.identity_id}: ${result.status}`;
    } catch (error) {
      showError(output, error);
    } finally {
      button.disabled = false;
    }
  });
})();

import { createHmac } from "node:crypto";
import { z } from "zod";

export const buddyComplaintSubmissionSchema = z.object({
  title: z.string().trim().min(5).max(160),
  details: z.string().trim().min(10).max(4000),
  expectedBehavior: z.string().trim().max(1500).optional(),
  actualBehavior: z.string().trim().max(1500).optional(),
  reproductionSteps: z.string().trim().max(2000).optional(),
  area: z.enum(["buddy", "bot_fleet", "website", "api", "data", "other"]).default("other"),
  severity: z.enum(["low", "normal", "high", "critical"]).default("normal"),
  consentToDiagnostics: z.boolean().default(false),
}).strict();

export type BuddyComplaintSubmission = z.infer<typeof buddyComplaintSubmissionSchema>;

const REDACTIONS: Array<[RegExp, string]> = [
  [/\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/gi, "[REDACTED_SECRET]"],
  [/\b(?:api[_-]?key|access[_-]?token|secret|password)\s*[:=]\s*[^\s,;]+/gi, "[REDACTED_CREDENTIAL]"],
  [/\bBearer\s+[A-Za-z0-9._~+/-]{12,}/gi, "Bearer [REDACTED_TOKEN]"],
  [/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[REDACTED_EMAIL]"],
  [/(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)/g, "[REDACTED_PHONE]"],
  [/\b\d{3}-\d{2}-\d{4}\b/g, "[REDACTED_IDENTIFIER]"],
  [/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----/gi, "[REDACTED_PRIVATE_KEY]"],
  [/\bAKIA[0-9A-Z]{16}\b/g, "[REDACTED_AWS_KEY]"],
  [/\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9_-]{16,}\b/gi, "[REDACTED_STRIPE_KEY]"],
  [/\bsk-(?:proj|ant)-[A-Za-z0-9_-]{16,}\b/gi, "[REDACTED_MODEL_API_KEY]"],
  [/\b(?:xox[baprs])-[A-Za-z0-9-]{10,}\b/gi, "[REDACTED_SLACK_TOKEN]"],
  [/\b(?:glpat-[A-Za-z0-9_-]{20,}|npm_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,})\b/gi, "[REDACTED_PROVIDER_TOKEN]"],
  [/\bAIza[0-9A-Za-z_-]{30,}\b/g, "[REDACTED_GOOGLE_KEY]"],
  [/\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, "[REDACTED_JWT]"],
  [/\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?):\/\/[^\s]+/gi, "[REDACTED_CONNECTION_STRING]"],
];

export function redactComplaintText(value: string | undefined): string {
  let result = (value ?? "").slice(0, 4000);
  for (const [pattern, replacement] of REDACTIONS) result = result.replace(pattern, replacement);
  return result.trim();
}

export function buildBuddyComplaintRecord(
  ownerId: string,
  submission: BuddyComplaintSubmission,
  submittedAt = new Date().toISOString(),
) {
  const safe = {
    title: redactComplaintText(submission.title),
    details: redactComplaintText(submission.details),
    expectedBehavior: redactComplaintText(submission.expectedBehavior),
    actualBehavior: redactComplaintText(submission.actualBehavior),
    reproductionSteps: redactComplaintText(submission.reproductionSteps),
  };
  const normalized = [safe.title, safe.details].join(" ").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const sessionSecret = process.env.AUTH_SESSION_SECRET;
  if (!sessionSecret || Buffer.byteLength(sessionSecret, "utf8") < 32) {
    throw new Error("AUTH_SESSION_SECRET must contain at least 32 bytes before complaint fingerprints can be created.");
  }
  const purposeKey = createHmac("sha256", sessionSecret)
    .update("dreamco:buddy-complaint-record-key:v1")
    .digest();
  const recordKey = createHmac("sha256", purposeKey)
    .update(ownerId)
    .update("\\0")
    .update(normalized)
    .digest("hex")
    .slice(0, 32);
  return {
    recordKey,
    payload: {
      schema: "dreamco.buddy.user_complaint.v1",
      caseId: `BC-${recordKey}`,
      ...safe,
      area: submission.area,
      severity: submission.severity,
      consentToDiagnostics: submission.consentToDiagnostics,
      submittedAt,
      firstSubmittedAt: submittedAt,
      lastSubmittedAt: submittedAt,
      occurrenceCount: 1,
      lifecycle: "detected",
      reproductionStatus: "not_attempted",
      repairStatus: "not_started",
      verificationStatus: "not_run",
      trainingEligible: false,
      source: "authenticated_buddy_client",
      privacy: {
        commonSecretsAndContactIdentifiersRedacted: true,
        ownerScoped: true,
        rawRequestNotLogged: true,
      },
    },
  };
}

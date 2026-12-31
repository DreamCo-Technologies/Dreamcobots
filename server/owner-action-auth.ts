import type { Request } from "express";
import { timingSafeEqual } from "node:crypto";

/** Match the signed-in OAuth identity to the explicitly configured owner account. */
export function isOwnerEmail(identityEmail: string | undefined, configuredOwnerEmail: string | undefined): boolean {
  const identity = identityEmail?.trim().toLowerCase();
  const owner = configuredOwnerEmail?.trim().toLowerCase();
  return Boolean(identity && owner && identity === owner);
}

/** Separate high-entropy bearer token for privileged repository actions from trusted service clients. */
export function ownerActionAuthorized(req: Pick<Request, "header">): boolean {
  const expected = process.env.OWNER_ACTION_TOKEN;
  const authorization = req.header("authorization") ?? "";
  const provided = /^Bearer\s+(\S.*)$/i.exec(authorization)?.[1] ?? "";
  if (!expected || !provided) return false;
  const expectedBytes = Buffer.from(expected, "utf8");
  const providedBytes = Buffer.from(provided, "utf8");
  if (expectedBytes.length !== providedBytes.length) return false;
  return timingSafeEqual(expectedBytes, providedBytes);
}

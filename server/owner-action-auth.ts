import type { Request } from "express";
import { timingSafeEqual } from "node:crypto";

/** Separate high-entropy owner token for privileged repository actions. */
export function ownerActionAuthorized(req: Pick<Request, "header">): boolean {
  const expected = process.env.OWNER_ACTION_TOKEN;
  const authorization = req.header("authorization") ?? "";
  const provided = /^Bearer\s+(.+)$/i.exec(authorization)?.[1] ?? "";
  if (!expected || !provided || expected.length !== provided.length) return false;
  return timingSafeEqual(Buffer.from(expected), Buffer.from(provided));
}

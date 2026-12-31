const CONVERSATION_API_PREFIX = "/api/conversations";

export function isConversationApiUrl(url: string): boolean {
  try {
    const parsed = new URL(url, typeof window === "undefined" ? "https://buddy.invalid" : window.location.origin);
    return parsed.pathname === CONVERSATION_API_PREFIX || parsed.pathname.startsWith(`${CONVERSATION_API_PREFIX}/`);
  } catch {
    return false;
  }
}

/** Preserve the current same-origin page and start the configured Buddy sign-in flow. */
export function redirectToBuddySignIn(): void {
  if (typeof window === "undefined" || window.location.pathname === "/sign-in.html") return;
  const returnTo = `${window.location.pathname}${window.location.search}${window.location.hash}`;
  try {
    window.sessionStorage.setItem("buddy.returnTo", returnTo);
  } catch {
    // Sign-in still works if storage is unavailable; the user can navigate back manually.
  }
  window.location.assign("/sign-in.html");
}

/** The page to return to after sign-in, limited to this app's own pages. Reading it clears it. */
export function takeSignInReturnTo(): string {
  if (typeof window === "undefined") return "/";
  let saved: string | null = null;
  try {
    saved = window.sessionStorage.getItem("buddy.returnTo");
    window.sessionStorage.removeItem("buddy.returnTo");
  } catch {
    return "/";
  }
  return safeReturnTo(saved, window.location.origin);
}

export function safeReturnTo(value: string | null, origin: string): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) return "/";
  try {
    const target = new URL(value, origin);
    if (target.origin !== origin || target.pathname === "/sign-in.html" || target.pathname.startsWith("/api/")) return "/";
    return `${target.pathname}${target.search}${target.hash}`;
  } catch {
    return "/";
  }
}

/** Return true only when a private conversation endpoint rejected the current session. */
export function handleConversationUnauthorized(url: string, response: Response): boolean {
  if (response.status !== 401 || !isConversationApiUrl(url)) return false;
  redirectToBuddySignIn();
  return true;
}

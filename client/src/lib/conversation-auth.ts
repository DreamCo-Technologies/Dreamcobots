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

/** Return true only when a private conversation endpoint rejected the current session. */
export function handleConversationUnauthorized(url: string, response: Response): boolean {
  if (response.status !== 401 || !isConversationApiUrl(url)) return false;
  redirectToBuddySignIn();
  return true;
}

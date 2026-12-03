export type RouteRuntimeSnapshot = {
  initialized: boolean;
  failureCode: "route_registration_failed" | null;
};

export function createRouteRuntimeStatus() {
  let state: RouteRuntimeSnapshot = { initialized: false, failureCode: null };
  return {
    markInitialized() {
      state = { initialized: true, failureCode: null };
    },
    markUnavailable() {
      state = { initialized: false, failureCode: "route_registration_failed" };
    },
    snapshot(): RouteRuntimeSnapshot {
      return { ...state };
    },
  };
}

export function buildRuntimeMode(databaseConfigured: boolean, routeRuntime: RouteRuntimeSnapshot): "full" | "health-only" {
  return databaseConfigured && routeRuntime.initialized ? "full" : "health-only";
}

export function buildReadinessSnapshot(input: {
  databaseConfigured: boolean;
  databaseHealthy: boolean;
  stripeConfigured: boolean;
  stripeWebhookConfigured: boolean;
  routeRuntime: RouteRuntimeSnapshot;
}) {
  return {
    ready: input.databaseConfigured && input.databaseHealthy && input.stripeConfigured &&
      input.stripeWebhookConfigured && input.routeRuntime.initialized,
    checks: {
      databaseConfigured: input.databaseConfigured,
      databaseHealthy: input.databaseHealthy,
      stripeConfigured: input.stripeConfigured,
      stripeWebhookConfigured: input.stripeWebhookConfigured,
      routeRuntimeInitialized: input.routeRuntime.initialized,
      routeRuntimeFailure: input.routeRuntime.failureCode,
    },
  };
}

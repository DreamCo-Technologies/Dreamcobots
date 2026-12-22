import assert from "node:assert/strict";
import test from "node:test";

import { encodeMoneyOsRouteParam } from "../server/money-os-proxy";

test("Money OS route parameters are encoded as one path segment", () => {
  assert.equal(encodeMoneyOsRouteParam("offer/with spaces"), "offer%2Fwith%20spaces");
  assert.equal(encodeMoneyOsRouteParam(["single-id"]), "single-id");
});

test("ambiguous multi-value route parameters are rejected", () => {
  assert.throws(
    () => encodeMoneyOsRouteParam(["first", "second"]),
    /must be singular/,
  );
});

import assert from "node:assert/strict";
import test from "node:test";

import { encodeSingleRouteParam } from "../server/route-param";

test("Money OS route parameters are encoded as one path segment", () => {
  assert.equal(encodeSingleRouteParam("offer/with spaces"), "offer%2Fwith%20spaces");
  assert.equal(encodeSingleRouteParam(["single-id"]), "single-id");
});

test("ambiguous multi-value route parameters are rejected", () => {
  assert.throws(
    () => encodeSingleRouteParam(["first", "second"]),
    /Route parameter must be singular/,
  );
  assert.throws(
    () => encodeSingleRouteParam([]),
    /Route parameter must be singular/,
  );
});

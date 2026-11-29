import assert from "node:assert/strict";
import test from "node:test";
import { singleRouteParam } from "../server/route-params";

test("single route parameters remain unchanged", () => {
  assert.equal(singleRouteParam("device-123"), "device-123");
});

test("multi-valued or absent route parameters fail closed", () => {
  assert.equal(singleRouteParam(["one", "two"]), "");
  assert.equal(singleRouteParam([]), "");
  assert.equal(singleRouteParam(undefined), "");
});

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { tally, pose, metrics } from "../src/model.mjs";

test("bundled settings and changed limit", () => {
  const settings = new URL("../assets/limit.txt", import.meta.url);
  assert.equal(Number(readFileSync(settings)), 999);
  const change = tally("7\r\n");
  assert.equal(change("undo"), 0);
  for (let i = 0; i < 10; i++) assert.equal(change("add"), Math.min(i + 1, 7));
  assert.equal(change("undo"), 6);
  assert.equal(change("reset"), 0);
  assert.throws(() => change("bad"));
  for (const text of ["", "0", "7\n\n", "1000", " 7"]) assert.throws(() => tally(text));
});

test("cycle boundaries and statistics", () => {
  assert.deepEqual(pose(12 * 1e7), pose(0));
  assert.equal(pose(3).morph, 1);
  assert.equal(pose(6).x, 1);
  assert.equal(pose(1.5).y, 1);
  assert.deepEqual(metrics([10, 30, 20]), ["50.0", "20.0", "30.0"]);
});

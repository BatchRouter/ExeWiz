import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Tally } from "../dist/Tally.js";
import { orbit, summarize } from "../dist/orbit.js";
import { Trial } from "../dist/Trial.js";

test("settings and bounds", () => {
  const text = readFileSync(new URL("../assets/limit.txt", import.meta.url), "utf8");
  assert.equal(new Tally(text).limit, 999);
  const tally = new Tally("7\r\n");
  assert.equal(tally.apply("undo"), 0);
  for (let i = 0; i < 10; i++) assert.equal(tally.apply("add"), Math.min(i + 1, 7));
  assert.equal(tally.apply("undo"), 6);
  assert.equal(tally.apply("reset"), 0);
  assert.throws(() => tally.apply("bad"));
  for (const data of ["", "0", "7\n\n", "1000", " 7"]) assert.throws(() => new Tally(data));
});

test("orbit timing", () => {
  assert.deepEqual(orbit(12000 * 1e6), orbit(0));
  assert.equal(orbit(3000).mix, 1);
  assert.equal(orbit(6000).x, 1);
  assert.equal(orbit(1500).y, 1);
  assert.deepEqual(summarize([10, 30, 20]), { fps: 50, median: 20, p95: 30 });
});

test("unchanged frames fail both image tests", () => {
  const trial = new Trial();
  const grab = () => [new Uint8Array([200]), new Uint8Array([240])];
  trial.advance(100, 0, grab);
  trial.advance(1800, 1700, grab);
  assert.equal(trial.advance(6100, 4300, grab).failures, 2);
});

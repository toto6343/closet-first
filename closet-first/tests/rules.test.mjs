import assert from "node:assert/strict";
import test from "node:test";
import { STATES, judge, addDays, calendar } from "../src/rules.js";

const v = (states, once = false) => judge({ once }, states.map((state) => ({ state }))).verdict;

test("상태마다 판정이 정해져 있다", () => {
  assert.deepEqual(Object.keys(STATES).map((s) => v([s])), ["wear", "wear", "fix", "wash", "fix", "buy", "buy", "buy"]);
});
test("여러 벌이면 손이 가장 덜 가는 옷으로 판정한다", () => {
  const items = [{ state: "dead" }, { state: "dirty" }, { state: "ok" }];
  assert.equal(judge({}, items).item, items[2]);
  assert.equal(v(["fix", "dirty"]), "wash");
});
test("입을 정장이 없을 때 한두 번이면 빌리고, 자주면 산다", () => {
  assert.equal(v([], true), "rent");
  assert.equal(v(["fit"], true), "rent");
  assert.equal(v(["dirty"], true), "wash");
  assert.equal(v([]), "buy");
});
test("상태를 안 고른 옷이 있으면 사라고 하지 않는다", () => {
  assert.equal(v([""]), "ask");
  assert.equal(v(["dead", ""], true), "ask");
  assert.equal(v(["", "ok"]), "wear");
});
const w = (states, why, once = false) => judge({ once }, states.map((state) => ({ state })), why);
test("번갈아 입을 옷은 두 벌이 있어야 입으라고 한다", () => {
  assert.equal(w(["ok"], "spare").verdict, "buy");
  assert.equal(w(["ok", "ok"], "spare").verdict, "wear");
  assert.equal(w(["idle", "ok"], "spare").item.state, "idle");
  assert.equal(w(["ok", "dirty"], "spare").verdict, "wash");
  assert.equal(w(["ok", ""], "spare").verdict, "ask");
  assert.equal(w(["ok"], "spare", true).verdict, "wear");
});
test("쓰임이 다르면 가진 옷과 상관없이 사거나 빌린다", () => {
  assert.equal(w(["ok"], "other").verdict, "buy");
  assert.equal(w(["ok"], "other", true).verdict, "rent");
});
test("해 봐도 안 된 옷은 빼고 다음 옷으로 판정한다", () => {
  assert.equal(w(["tried", "fix"]).verdict, "fix");
  assert.equal(w(["tried"]).verdict, "buy");
  assert.equal(w(["tried"], "want", true).verdict, "rent");
});
test("30일 뒤 날짜와 달력 파일", () => {
  assert.equal(addDays(new Date(2026, 11, 30), 30), "2027-01-29");
  const ics = calendar("2026-12-31", "코트, 확인", new Date("2026-12-01T00:00:00Z"));
  assert.match(ics, /DTSTART;VALUE=DATE:20261231\r\nDTEND;VALUE=DATE:20270101\r\nSUMMARY:코트\\, 확인/);
});

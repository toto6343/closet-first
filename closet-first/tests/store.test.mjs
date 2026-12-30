import assert from "node:assert/strict";
import test from "node:test";
import { restore, switchKind, kindFor } from "../src/store.js";

const kinds = { heavy: { garment: "padding" }, light: { garment: "padding" }, coat: { garment: "coat" } };
const mine = [{ name: "내 패딩", state: "ok" }];

test("다른 옷을 눌렀다가 돌아와도 넣은 옷이 남는다", () => {
  const start = { kind: "light", closet: { light: mine }, holds: {}, example: false };
  const away = switchKind(start, "coat");
  assert.deepEqual(away.closet.coat, [{ name: "", state: "" }]);
  const back = kindFor("padding", kinds, away.closet);
  assert.equal(back, "light");
  assert.deepEqual(switchKind(away, back).closet.light, mine);
});
test("예시 옷은 내 옷으로 남기지 않는다", () => {
  const s = switchKind({ kind: "heavy", closet: { heavy: mine }, holds: {}, example: true }, "coat");
  assert.deepEqual(Object.keys(s.closet), ["coat"]);
  assert.equal(s.example, false);
});
test("저장한 내용을 그대로 되살린다", () => {
  const saved = { kind: "coat", closet: { heavy: mine, coat: [] }, holds: { heavy: "2027-01-29" }, whys: { coat: "spare" } };
  assert.deepEqual(restore(JSON.stringify(saved), kinds), saved);
});
test("깨진 내용은 버리고 멀쩡한 부분만 쓴다", () => {
  for (const t of [null, "", "{", "[]", '{"kind":"없음"}', '{"kind":"toString"}']) assert.equal(restore(t, kinds), null);
  const s = restore(JSON.stringify({ kind: "coat", closet: { heavy: [{ name: 1, state: "ok" }], light: [...mine, ...mine, ...mine, ...mine], x: mine }, holds: { heavy: "<b>" }, whys: { coat: "toString" } }), kinds);
  assert.deepEqual(s, { kind: "coat", closet: { light: [...mine, ...mine, ...mine] }, holds: {}, whys: {} });
});

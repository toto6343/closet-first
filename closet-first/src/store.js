// 기기에 저장한 내용을 읽고 검사한다. 옷 목록, 사는 이유, 미룬 날짜는 옷 종류마다 따로 둔다.
import { STATES, WHYS } from "./rules.js";

export const MAX = 3;

export function restore(text, kinds) {
  let saved = null;
  try { saved = JSON.parse(text); } catch { /* 깨진 내용은 버린다 */ }
  if (!saved || !Object.hasOwn(kinds, saved.kind)) return null;
  const okItem = (i) => i && typeof i.name === "string" && (i.state === "" || Object.hasOwn(STATES, i.state));
  const pick = (obj, test) => Object.fromEntries(Object.entries(obj ?? {}).filter(([k, v]) => Object.hasOwn(kinds, k) && test(v)));
  const closet = pick(saved.closet, (v) => Array.isArray(v) && v.every(okItem));
  for (const k of Object.keys(closet)) closet[k] = closet[k].slice(0, MAX);
  return { kind: saved.kind, closet, holds: pick(saved.holds, (v) => /^\d{4}-\d\d-\d\d$/.test(v)), whys: pick(saved.whys, (v) => Object.hasOwn(WHYS, v)) };
}

// 옷 종류를 바꿔도 다른 종류의 목록은 그대로 둔다
export function switchKind(state, kind) {
  const closet = state.example ? {} : state.closet; // 예시로 넣어 둔 옷은 내 옷이 아니다
  return { ...state, kind, example: false, closet: { ...closet, [kind]: closet[kind] ?? [{ name: "", state: "" }] } };
}

// 패딩, 코트 같은 큰 종류로 돌아오면 옷을 넣어 둔 세부 종류를 먼저 연다
export function kindFor(garment, kinds, closet) {
  const own = Object.keys(kinds).filter((k) => kinds[k].garment === garment);
  return own.find((k) => closet[k]?.some((i) => i.name || i.state)) ?? own[0];
}

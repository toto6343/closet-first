import { STATES, WHYS, judge, addDays, calendar } from "./rules.js";
import { MAX, restore, switchKind, kindFor } from "./store.js";

const data = JSON.parse(document.getElementById("data").textContent);
const $ = (id) => document.getElementById(id);
const KEY = "closet-first-v2";

// 케어라벨처럼 다섯 기호를 늘어놓고, 판정된 것만 진하게 보인다
const ICONS = {
  wear: ["입기", '<path d="M24 14v-2a4 4 0 1 1 4 4c-2 1-4 2-4 5L6 34c-2 2-1 4 2 4h32c3 0 4-2 2-4L24 21"/>'],
  wash: ["세탁", '<path d="M5 14l5 24h28l5-24M5 14c4 0 4 4 9.5 4s5-4 9.5-4 4 4 9.5 4 5-4 9.5-4"/>'],
  fix: ["손질", '<path d="M40 8L14 34M40 8c3 3 1 6-2 6M14 34l-4 4M18 30C10 24 6 30 8 34s8 8 14 6 6-10 14-8"/>'],
  rent: ["빌리기", '<path d="M8 20h28l-7-7M40 30H12l7 7"/>'],
  buy: ["사기", '<path d="M10 16h28l3 24H7zM17 20v-6a7 7 0 0 1 14 0v6"/>'],
};

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) n[k] = v;
    else if (v != null && v !== false) n.setAttribute(k, v === true ? "" : v);
  }
  n.append(...kids.filter((k) => k != null));
  return n;
}

let state = load();

function load() {
  let text = null;
  try { text = localStorage.getItem(KEY); } catch { /* 저장소를 못 쓰면 새로 시작 */ }
  const saved = restore(text, data.kinds);
  if (saved) return switchKind({ ...saved, example: false }, data.example ? saved.kind : data.start);
  if (!data.example) return switchKind({ closet: {}, holds: {}, whys: {} }, data.start);
  return { kind: data.start, closet: { [data.start]: [{ name: data.kinds[data.start].sample, state: "dirty" }] }, holds: {}, whys: {}, example: true };
}

function save() {
  const { kind, closet, holds, whys } = state;
  try { localStorage.setItem(KEY, JSON.stringify({ kind, closet: state.example ? {} : closet, holds, whys })); } catch { /* 저장 없이 계속 */ }
}

function touch() {
  state.example = false;
  $("example").hidden = true;
  save();
  renderResult();
}

function radios(box, name, options, current, onpick) {
  const focused = box.contains(document.activeElement); // 키보드로 고르던 자리를 잃지 않게
  box.replaceChildren(...options.map(([value, label]) => el("label", {},
    el("input", { type: "radio", name, value, checked: value === current, onchange: () => onpick(value) }), el("span", {}, label))));
  box.hidden = options.length < 2;
  if (focused) box.querySelector(":checked").focus();
}

function pickKind(kind) {
  state = switchKind(state, kind);
  renderForm();
  touch();
}

const items = () => state.closet[state.kind];
const why = () => state.whys[state.kind] ?? "want";

function renderForm() {
  const kind = data.kinds[state.kind];
  document.body.dataset.fabric = kind.garment;
  radios($("garments"), "garment", Object.entries(data.garments), kind.garment,
    (g) => pickKind(kindFor(g, data.kinds, state.example ? {} : state.closet)));
  radios($("picks"), "pick", Object.entries(data.kinds).filter(([, k]) => k.garment === kind.garment).map(([k, v]) => [k, v.pick]),
    state.kind, pickKind);
  radios($("whys"), "why", Object.entries(WHYS).filter(([k]) => !(kind.once && k === "spare")), why(),
    (v) => { state.whys[state.kind] = v; touch(); });
  $("own-title").textContent = `집에 있는 ${own(kind)}`;
  $("example").hidden = !state.example;
  renderItems();
}

function renderItems(focus) {
  const kind = data.kinds[state.kind];
  $("items").replaceChildren(...items().map((item, i) => el("div", { class: "item" },
    el("input", { type: "text", maxlength: 20, value: item.name, placeholder: `예: ${kind.sample}`, "aria-label": `${i + 1}번째 옷 이름`,
      oninput: (e) => { item.name = e.target.value; touch(); } }),
    el("button", { type: "button", class: "x", "aria-label": `${i + 1}번째 옷 빼기`,
      onclick: () => { items().splice(i, 1); renderItems(); touch(); $("more").focus(); } }, "빼기"),
    stateSelect(item, i))));
  if (!items().length) $("items").append(el("p", { class: "none" }, "비슷한 옷이 한 벌도 없어요."));
  $("more").textContent = items().length ? "한 벌 더 넣기" : "집에 있는 옷 넣기";
  $("more").hidden = items().length >= MAX;
  if (focus) $("items").querySelector(".item:last-child input").focus();
}

function stateSelect(item, i) {
  const s = el("select", { "aria-label": `${i + 1}번째 옷 상태`, onchange: (e) => { item.state = e.target.value; touch(); } },
    el("option", { value: "", disabled: true }, "지금 상태를 골라 주세요"),
    ...Object.entries(STATES).map(([k, v]) => el("option", { value: k }, v)));
  s.value = item.state;
  return s;
}

const own = (kind) => (kind.garment === "suit" ? "정장" : kind.label);

function particle(word, withFinal, without) {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  if (code < 0 || code > 11171) return `${withFinal}(${without})`;
  return code % 28 ? withFinal : without;
}

// 해 봐도 안 되면 그 옷을 빼고 다시 판정한다
const markFailed = (item) => markDone(item, "해 봤지만 안 됐어요", "tried");

function copyButton(label, text) {
  return el("button", { type: "button", onclick: async (e) => {
    const b = e.currentTarget;
    try { await navigator.clipboard.writeText(text); b.textContent = "복사했어요"; setTimeout(() => { b.textContent = label; }, 2000); }
    catch { b.replaceWith(el("textarea", { readonly: true, rows: 3, "aria-label": "복사할 문장" }, text)); }
  } }, label);
}

function holdButton(label) {
  return el("button", { type: "button", onclick: () => {
    const day = addDays(new Date(), 30);
    state.holds[state.kind] = day;
    save();
    const file = new Blob([calendar(day, `${label}, 아직도 사고 싶은지 확인하기`)], { type: "text/calendar" });
    const a = el("a", { href: URL.createObjectURL(file), download: "closet-first.ics" });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    renderResult();
  } }, "30일 미루고 달력에 넣기");
}

function markDone(item, label, next = "ok") {
  return el("button", { type: "button", onclick: () => { item.state = next; renderItems(); touch(); $("result").focus(); } }, label);
}

function plan(kind, { verdict, item }) {
  const name = item ? item.name.trim() || `집에 있는 ${own(kind)}` : "";
  const eul = item && particle(name, "을", "를");
  const garment = data.garments[kind.garment];
  if (verdict === "ask") return { title: `집에 있는 ${own(kind)}, 지금 어떤 상태인가요?`,
    why: "상태를 고르면 입을지, 세탁할지, 손질할지, 살지 바로 알려 드립니다.", steps: [],
    buttons: [el("button", { type: "button", onclick: () => {
      state.closet[state.kind] = items().filter((i) => i.state); renderItems(); touch(); $("result").focus();
    } }, items().length > 1 ? "안 고른 옷은 빼기" : "한 벌도 없어요")], evidence: kind.questions };
  const spare = why() === "spare";
  const other = why() === "other";
  if (verdict === "wear") {
    const idle = item.state === "idle";
    return { title: `${name}${eul} 입으세요`,
      why: idle ? "1년 넘게 안 입었지만 멀쩡합니다. 새로 사기 전에 한 번 입고 나가 보세요." : spare ? "번갈아 입을 멀쩡한 옷이 이미 두 벌 있습니다." : "멀쩡한 비슷한 옷이 이미 있습니다.",
      steps: idle ? ["오늘 꺼내서 입어 봅니다.", "안 입은 이유가 사이즈라면 상태를 ‘몸에 안 맞아요’로 바꿉니다."]
        : ["그래도 사고 싶으면 30일 뒤에 다시 물어봅니다.", "새 옷에만 있어야 하는 점이 무엇인지 하나 적어 봅니다."],
      buttons: [holdButton(kind.label)], evidence: kind.questions };
  }
  if (verdict === "wash") return { title: `${name}${eul} 세탁해서 입으세요`,
    why: "얼룩이나 냄새는 새 옷을 살 이유가 아닐 수 있습니다. 세탁부터 해 봅니다.", steps: data.wash[kind.garment],
    buttons: [copyButton("세탁소에 보낼 말 복사", `${name} 세탁 문의합니다. 얼룩이나 냄새가 있어요. 케어라벨 사진을 보내면 세탁이 가능한지, 비용과 걸리는 날을 알 수 있을까요?`),
      markDone(item, "세탁했어요"), markFailed(item), holdButton(kind.label)], evidence: data.washQ };
  if (verdict === "fix" && item.state === "pill") return { title: `${name}의 보풀부터 정리하세요`,
    why: "보풀은 옷이 상한 것과 다릅니다. 정리하면 다시 입을 수 있습니다.",
    steps: ["평평한 곳에 옷을 펴 놓습니다.", "보풀을 손으로 뜯지 말고 보풀 제거기로 살살 밀어냅니다.", "가방이 닿는 옆구리와 소매 안쪽을 마지막에 확인합니다."],
    buttons: [markDone(item, "정리했어요"), markFailed(item), holdButton(kind.label)], evidence: kind.questions };
  if (verdict === "fix") return { title: `${name}${eul} 고쳐서 입으세요`,
    why: "단추, 지퍼, 작은 터짐은 수선집에서 고칠 수 있는지 먼저 물어봅니다.",
    steps: ["더 벌어지기 전에, 세탁보다 수선을 먼저 합니다.", "안감이나 라벨 쪽에 여분 단추가 있는지 봅니다.", "수선비를 듣고 새 옷값과 견줍니다."],
    buttons: [copyButton("수선집에 보낼 말 복사", `${name} 수선 문의합니다. 단추나 지퍼가 고장났거나 조금 터졌어요. 사진을 보내면 고칠 수 있는지, 비용과 걸리는 날을 알 수 있을까요?`),
      markDone(item, "고쳤어요"), markFailed(item), holdButton(kind.label)], evidence: kind.questions };
  const has = items().length > 0;
  if (verdict === "rent") return { title: "사지 말고 빌리는 것부터 알아보세요",
    why: other ? "지금 옷과 쓰임이 다르고, 한두 번만 입을 옷입니다." : `${has ? "지금 입을 수 있는 정장이 없고" : "집에 정장이 없고"}, 한두 번만 입을 옷입니다.`,
    steps: ["면접이라면 사는 지역에 청년 면접 정장 무료 대여가 있는지 찾아봅니다.", "재킷, 바지, 셔츠, 구두 중 무엇까지 빌려주는지 봅니다.", "입는 날 앞뒤로 받는 날과 돌려주는 날을 정합니다."],
    buttons: [copyButton("대여점에 보낼 말 복사", "정장 대여 문의합니다. 입는 날은 ○월 ○일이고 키 ○○○, 평소 사이즈는 ○○○입니다. 빌릴 수 있는 구성과 비용, 반납 날짜를 알 수 있을까요?")],
    evidence: data.rentQ };
  return { title: `${kind.label}${particle(kind.label, "은", "는")} 사도 됩니다`,
    why: other ? "지금 옷으로 대신할 수 없다고 하셨습니다. 무엇이 다른지 한 가지로 말할 수 있을 때 사세요."
      : spare && items().some((i) => i.state === "ok" || i.state === "idle") ? "입을 수 있는 옷이 한 벌뿐이라 번갈아 입을 수 없습니다."
      : has ? `넣은 옷 중에 지금 입을 수 있는 ${garment}${particle(garment, "이", "가")} 없습니다.` : "집에 비슷한 옷이 없습니다.",
    steps: ["아래 확인 사항을 보면서 후보를 두세 벌로 줄입니다.", "잘 맞는 옷의 어깨, 가슴, 기장을 재서 실측표와 견줍니다.",
      other ? "지금 옷에 없는 점을 적어 두고, 그 점이 없는 후보는 뺍니다." : items().some((i) => ["fit", "dead", "tried"].includes(i.state)) ? "못 입는 옷은 상태에 따라 기부하거나 정리합니다." : "산 뒤에는 목록에 넣어 다음에 또 사지 않게 합니다."],
    buttons: [items().length < MAX ? el("button", { type: "button", onclick: () => {
      items().push({ name: `새 ${kind.label}`, state: "ok" }); delete state.holds[state.kind]; delete state.whys[state.kind]; renderForm(); touch(); $("result").focus();
    } }, "샀어요, 목록에 넣기") : null, other && holdButton(kind.label)], evidence: kind.questions };
}

function reasonLine(r) {
  return r && el("p", { class: "data" }, r.text, " ",
    el("span", { class: "src" }, `출처: GenRank.com · ${r.week} · `, el("a", { href: r.url }, "답변 원문 보기")));
}

// 지금 보는 종류의 날짜와, 다른 종류 중 날짜가 지난 것을 알린다
function holdNotes() {
  const today = addDays(new Date(), 0);
  return Object.entries(state.holds).filter(([k, day]) => k === state.kind || day <= today).map(([k, day]) => {
    const label = data.kinds[k].label;
    const due = day <= today;
    const [, m, d] = day.split("-").map(Number);
    return el("p", { class: "hold" }, due ? `30일이 지났어요. ${label}, 아직도 사고 싶으세요? ` : `${label}: ${m}월 ${d}일까지 미뤘어요. `,
      el("button", { type: "button", class: "line", onclick: () => { delete state.holds[k]; save(); renderResult(); } }, due ? "확인했어요" : "취소"),
      due ? null : el("span", { class: "sub" }, "받은 파일을 열면 달력에 추가됩니다. 열지 않아도 그날 이 브라우저로 다시 오면 알려 드려요."));
  });
}

function renderResult() {
  const kind = data.kinds[state.kind];
  const result = judge(kind, items(), why());
  const p = plan(kind, result);
  $("result").replaceChildren(
    el("ul", { class: "symbols", "aria-hidden": "true" }, ...Object.entries(ICONS).map(([k, [label, path]]) => {
      const li = el("li", { class: k === result.verdict ? "on" : null });
      li.innerHTML = `<svg viewBox="0 0 48 48">${path}</svg>`; // 코드에 적어 둔 그림만 들어간다
      li.append(label);
      return li;
    })),
    el("h2", {}, p.title), el("p", { class: "why" }, p.why), reasonLine(kind.reasons[result.item?.state === "pill" ? "pill" : result.verdict]) ?? "",
    el("ol", { class: "steps" }, ...p.steps.map((s) => el("li", {}, s))),
    el("div", { class: "buttons" }, ...p.buttons.filter(Boolean)), ...holdNotes());
  for (const a of document.querySelectorAll("[data-q]")) a.hidden = !p.evidence.includes(a.dataset.q);
  $("ev-title").textContent = { wash: "세탁을 맡긴다면", rent: "정장을 빌린다면", buy: "산다면", ask: "AI에게 물으면 나오는 이름" }[result.verdict] ?? "그래도 산다면";
  $("peek").textContent = p.title;
}

$("form").onsubmit = (e) => e.preventDefault();
$("more").onclick = () => { items().push({ name: "", state: "" }); renderItems(true); touch(); };
new IntersectionObserver(([e]) => { $("peek").hidden = e.isIntersecting || e.boundingClientRect.top < 0; }, { threshold: 0.25 }).observe($("result"));
renderForm();
renderResult();

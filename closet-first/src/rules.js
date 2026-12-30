// 판정 규칙. 화면과 떨어뜨려 따로 시험한다.
export const STATES = {
  ok: "멀쩡해요",
  idle: "멀쩡한데 1년 넘게 안 입었어요",
  pill: "보풀이 많아요",
  dirty: "얼룩이나 냄새가 있어요",
  fix: "단추, 지퍼가 고장났거나 조금 터졌어요",
  fit: "몸에 안 맞아요",
  dead: "크게 찢어졌거나 색이 많이 변했어요",
  tried: "세탁이나 손질을 해도 못 입겠어요",
};
// 손이 덜 가는 순서. 여러 벌이면 가장 먼저 걸리는 옷으로 판정한다.
const ORDER = [["ok", "wear"], ["idle", "wear"], ["pill", "fix"], ["dirty", "wash"], ["fix", "fix"]];

// 사는 이유. 한두 번 입을 옷은 번갈아 입을 일이 없으므로 spare 를 묻지 않는다.
export const WHYS = { want: "새로 입고 싶어서", spare: "번갈아 입으려고", other: "쓰임이 달라서" };

export function judge(kind, items, why = "want") {
  const none = { verdict: kind.once ? "rent" : "buy", item: null };
  if (why === "other") return none; // 지금 옷으로 대신할 수 없다고 한 경우
  const usable = ORDER.flatMap(([state, verdict]) => items.filter((i) => i.state === state).map((item) => ({ verdict, item })));
  const ready = usable.filter((u) => u.verdict === "wear");
  const need = why === "spare" && !kind.once ? 2 : 1;
  if (ready.length >= need) return ready[need - 1];
  const repair = usable.find((u) => u.verdict !== "wear");
  if (repair) return repair;
  // 상태를 안 고른 옷이 있으면 사라고 하지 않고 먼저 묻는다
  if (items.some((i) => !i.state)) return { verdict: "ask", item: null };
  return none;
}

export function addDays(date, n) {
  const d = new Date(date.getFullYear(), date.getMonth(), date.getDate() + n);
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")].join("-");
}

export function calendar(day, title, now = new Date()) {
  const plain = (s) => s.replace(/[\\;,]/g, "\\$&").replace(/\r?\n/g, " ");
  const next = addDays(new Date(day + "T00:00"), 1).replaceAll("-", "");
  const stamp = now.toISOString().replace(/[-:]|\.\d+/g, "");
  return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//closet-first//KO", "BEGIN:VEVENT",
    `UID:${stamp}-${day}@closet-first`, `DTSTAMP:${stamp}`, `DTSTART;VALUE=DATE:${day.replaceAll("-", "")}`,
    `DTEND;VALUE=DATE:${next}`, `SUMMARY:${plain(title)}`, "END:VEVENT", "END:VCALENDAR", ""].join("\r\n");
}

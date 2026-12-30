"""패션·세탁 질문의 AI 답변을 GenRank.com API에서 받아 저장하고, 어떤 말이 몇 번 나오는지 센다.

    python data_check.py plan     호출 건수만 계산 (질문 목록을 읽는 데 12건 사용)
    python data_check.py fetch    답변을 받아 data/<측정 주>/raw 에 저장 (받은 것은 건너뜀)
    python data_check.py count    저장한 답변을 세어 보고서와 확인용 CSV를 만듦 (API 호출 없음)

키는 환경변수 GENRANK_API_KEY 에서만 읽는다. 표준 라이브러리만 쓴다.
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
DATA = Path(__file__).parent / "data"
BATCH = 10  # /questions/results 는 묶어 불러도 질문 수만큼 한도에서 빠진다. 중간 저장용 크기

FASHION = {
    "products-fashion-outerwear": "아우터 및 재킷",
    "products-fashion-knitwear": "니트와 가디건",
    "products-fashion-shirts": "셔츠와 티셔츠",
    "products-fashion-denim": "청바지 및 데님",
    "products-fashion-casual": "캐주얼 의류",
    "products-fashion-dresses": "원피스",
    "products-fashion-suits": "정장 및 와이셔츠",
    "products-fashion-shoes": "신발 및 스니커즈",
    "products-fashion-dress-shoes": "구두와 로퍼",
    "products-fashion-boots": "부츠",
}
LAUNDRY = {"services-home-laundry": "세탁 서비스"}
CATEGORIES = FASHION | LAUNDRY

GARMENT = r"(?:옷|의류|코트|패딩|재킷|자켓|아우터|니트|가디건|스웨터|셔츠|티셔츠|바지|청바지|데님|원피스|정장|수트|신발|운동화|구두|부츠|제품)"
# 넓게 잡는 후보 규칙이다. 확정 숫자는 candidates.csv 에서 사람이 O/X 를 적은 뒤에 나온다.
SIGNALS = {
    "가진 옷": [
        r"옷장",
        r"이미\s*[^.\n]{0,12}(?:가지고|갖고|가진|갖춘|보유)",
        r"(?<![가-힣])집에\s*[^.\n]{0,12}있",
        rf"(?:가지고|갖고)\s*(?:있는|있던|계신|계시)[^.\n]{{0,12}}{GARMENT}",
        rf"(?:가진|보유한|보유하신|기존에?\s*(?:입던|신던|있던))\s*[^.\n]{{0,8}}{GARMENT}",
    ],
    "사지 않기": [
        r"(?:안\s*사도|사지\s*않아도|구매하지\s*않아도|살\s*필요가?\s*없|구매할\s*필요가?\s*없|새로\s*(?:사기|구매하기|구입하기)\s*전)",
    ],
    "수선·수리": [r"수선", r"수리", r"리페어", r"밑창\s*(?:교체|갈이)", r"(?<![A-Za-z])A/?S(?![A-Za-z])"],
    "세탁·관리": [r"세탁", r"드라이\s*클리닝", r"케어\s*라벨", r"보풀", r"관리(?:법|하기|가)", r"물빨래"],
    "중고·대여": [r"중고", r"당근(?:마켓)?", r"번개장터", r"대여", r"렌탈"],
}
PATTERNS = {name: re.compile("|".join(p)) for name, p in SIGNALS.items()}


class Stop(Exception):
    """사용자에게 이유를 알리고 끝낼 때."""


class Api:
    def __init__(self, key, base=BASE, sleep=time.sleep):
        self.key, self.base, self.sleep, self.left = key, base, sleep, None

    def get(self, path, **params):
        url = f"{self.base}{path}?" + urllib.parse.urlencode({"language": "ko"} | params)
        for attempt in range(4):
            req = urllib.request.Request(url, headers={
                "Authorization": f"Bearer {self.key}", "Accept": "application/json",
                "User-Agent": "closet-data-check/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    body, head = json.load(r), r.headers
            except urllib.error.HTTPError as e:
                self._failed(e, attempt)
                continue
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == 3:
                    raise Stop(f"연결하지 못했습니다: {e}")
                self.sleep(3)
                continue
            self.left = head.get("X-Quota-Remaining")
            if head.get("X-RateLimit-Remaining") == "0":
                reset = float(head.get("X-RateLimit-Reset") or time.time() + 60)
                self.sleep(min(max(reset - time.time(), 0) + 1, 61))
            return body
        raise Stop("여러 번 시도했지만 응답을 받지 못했습니다. 잠시 뒤 다시 실행하세요.")

    def _failed(self, e, attempt):
        try:
            body = json.loads(e.read())
        except ValueError:
            body = {}
        code = body.get("code", "")
        if code == "QUOTA_EXCEEDED":
            raise Stop("하루 또는 한 달 한도를 다 썼습니다. 받은 답변은 저장돼 있으니 "
                       f"한도가 풀린 뒤 fetch 를 다시 실행하세요. ({body.get('error', '')})")
        if e.code == 401:
            raise Stop("API 키가 맞지 않습니다. GENRANK_API_KEY 값을 확인하세요.")
        if e.code in (429, 503) and attempt < 3:
            self.sleep(min(float(e.headers.get("Retry-After") or 5), 120) + 1)
            return
        raise Stop(f"API 오류 {e.code} {code}: {body.get('error', '')}")


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def latest(api):
    """측정이 끝난 최신 주의 폴더."""
    runs = api.get("/runs", scope="national")["runs"]
    weeks = [r["week_start"] for r in runs if r["status"] == "completed" and r["scope"] == "national"]
    if not weeks:
        raise Stop("측정이 끝난 주가 없습니다.")
    return DATA / max(weeks)


def prepare(api):
    """최신 주와 질문 목록. 그 주에 이미 읽었으면 저장본을 쓴다."""
    folder = latest(api)
    path = folder / "questions.json"
    questions = read_json(path) if path.exists() else {}
    for key in CATEGORIES:
        if any(key in q["categories"] for q in questions.values()):
            continue
        for q in api.get(f"/categories/{key}/questions", limit=200)["questions"]:
            if q["status"] == "active" and not q.get("region_id"):
                questions.setdefault(q["slug"], {"text": q["text"], "categories": []})["categories"].append(key)
        write_json(path, questions)
    return folder, questions


def todo(folder, questions):
    return [s for s in questions if not (folder / "raw" / f"{s}.json").exists()]


def fetch(api, only=None):
    """only 를 주면 질문 목록은 읽지 않고 그 질문만 받는다. (화면에 쓰는 질문만 갱신할 때)"""
    folder, questions = (latest(api), only) if only else prepare(api)
    slugs = todo(folder, questions)
    print(f"측정 주 {folder.name}: 질문 {len(questions)}개 중 {len(slugs)}개를 받습니다.")
    for i in range(0, len(slugs), BATCH):
        part = slugs[i:i + BATCH]
        data = api.get("/questions/results", slugs=",".join(part))
        for r in data["results"]:
            write_json(folder / "raw" / f"{r['question']['slug']}.json", r)
        if data.get("missing"):
            print("  결과 없음:", ", ".join(data["missing"]))
        print(f"  {min(i + BATCH, len(slugs))}/{len(slugs)}  오늘 남은 한도 {api.left or '알 수 없음'}")
    return folder


def plain(text):
    """링크 주소와 출처 제목에 든 낱말은 AI가 한 말로 세지 않는다."""
    text = re.sub(r"\[([^\]]*)\]\(https?://[^)\s]*[^)]*\)", " ", text)
    return re.sub(r"https?://\S+", " ", text)


def load(folder):
    """세어도 되는 답변만 고르고, 뺀 답변은 이유별로 센다."""
    questions, answers, skipped = read_json(folder / "questions.json"), [], Counter()
    for path in sorted((folder / "raw").glob("*.json")):
        r = read_json(path)
        slug = r["question"]["slug"]
        if slug not in questions:
            continue
        names = {m["model_id"]: m["name"] for m in r["models"]}
        for a in r["responses"]:
            if a["week_start"] != folder.name:
                skipped["다른 주의 답변"] += 1
            elif a["status"] != "ok" or not (a.get("response_text") or "").strip():
                skipped["빈 답변·실패"] += 1
            else:
                cats = questions[slug]["categories"]
                answers.append({
                    "id": f"{slug}|{a['model_id']}|{a['measured_at']}", "slug": slug,
                    "question": questions[slug]["text"], "category": cats[0],
                    "group": "세탁" if cats[0] in LAUNDRY else "패션",
                    "model": names.get(a["model_id"], a["model_id"]), "text": plain(a["response_text"])})
    return questions, answers, skipped


def snippet(text, m, width=60):
    return "…" + " ".join(text[max(0, m.start() - width):m.end() + width].split()) + "…"


def write_csv(path, header, rows):
    try:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([header, *rows])
    except PermissionError:
        raise Stop(f"{path.name} 이 엑셀에서 열려 있습니다. 닫고 다시 실행하세요.")


def read_marks(path):
    """사람이 candidates.csv 의 '맞음' 칸에 적은 O/X 를 읽는다."""
    if not path.exists():
        return {}
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # 엑셀이 한글 윈도우 인코딩으로 저장한 경우
        text = raw.decode("cp949")
    marks = {}
    for r in csv.DictReader(text.splitlines()):
        v = (r.get("맞음") or "").strip().upper()
        if v in ("O", "0", "ㅇ", "Y"):
            marks[r["answer_id"], r["신호"]] = "O"
        elif v in ("X", "N"):
            marks[r["answer_id"], r["신호"]] = "X"
    return marks


def count(folder):
    questions, answers, skipped = load(folder)
    if not answers:
        raise Stop("셀 답변이 없습니다. 먼저 fetch 를 실행하세요.")
    cand = folder / "candidates.csv"
    marks = read_marks(cand)
    hits, rows = defaultdict(set), []
    for a in answers:
        for name, pattern in PATTERNS.items():
            m = pattern.search(a["text"])
            if m:
                hits[name].add(a["id"])
                found = list(pattern.finditer(a["text"]))[:3]
                rows.append([marks.get((a["id"], name), ""), name, a["group"], CATEGORIES[a["category"]], a["question"],
                             a["model"], " / ".join(snippet(a["text"], x) for x in found), a["id"]])
    rows.sort(key=lambda r: (list(SIGNALS).index(r[1]), r[2], r[3], r[7]))
    write_csv(cand, ["맞음", "신호", "구분", "카테고리", "질문", "AI", "답변 발췌", "answer_id"], rows)

    # 규칙이 놓친 표현이 있는지 보려고, '가진 옷'에 안 걸린 패션 답변을 무작위로 뽑는다
    missed = [a for a in answers if a["group"] == "패션" and a["id"] not in hits["가진 옷"]]
    sample = random.Random(0).sample(missed, min(30, len(missed)))
    write_csv(folder / "unmatched_sample.csv", ["질문", "AI", "답변 전체"],
              [[a["question"], a["model"], "…" + a["text"]] for a in sample])

    lines = [f"# 패션·세탁 AI 답변 집계 ({folder.name} 주)", "",
             f"- 질문 {len(questions)}개 중 {len({a['slug'] for a in answers})}개, 답변 {len(answers)}편",
             f"- 뺀 답변: {', '.join(f'{k} {v}편' for k, v in skipped.items()) or '없음'}",
             "- '후보'는 낱말 규칙에 걸린 답변이고, '확인'은 사람이 candidates.csv 에 O 를 적은 답변입니다. 발표에는 확인 숫자만 쓰세요.", ""]

    def table(title, groups):
        lines.extend([f"## {title}", "", "| 구분 | 답변 | " + " | ".join(SIGNALS) + " |", "|---|---|" + "---|" * len(SIGNALS)])
        for label, ids in groups:
            lines.append(f"| {label} | {len(ids)} | " + " | ".join(str(len(hits[s] & ids)) for s in SIGNALS) + " |")
        lines.append("")

    def by(field, pool, label=lambda x: x):
        g = defaultdict(set)
        for a in pool:
            g[a[field]].add(a["id"])
        return [(label(k), v) for k, v in g.items()]

    fashion = [a for a in answers if a["group"] == "패션"]
    table("전체 (후보)", by("group", answers))
    table("카테고리별 (후보)", by("category", answers, CATEGORIES.get))
    table("AI별, 패션만 (후보)", by("model", fashion))
    lines += ["## 사람이 확인한 결과", "", "| 신호 | 구분 | 답변 | 후보 | 확인 O | X | 아직 |", "|---|---|---|---|---|---|---|"]
    for s in SIGNALS:
        for g, ids in by("group", answers):
            c = Counter(marks.get((i, s), "") for i in hits[s] & ids)
            lines.append(f"| {s} | {g} | {len(ids)} | {sum(c.values())} | {c['O']} | {c['X']} | {c['']} |")
    lines += ["", f"출처: GenRank.com, {folder.name} 주 측정"]
    report = "\n".join(lines) + "\n"
    (folder / "report.md").write_text(report, encoding="utf-8")
    return report


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="패션·세탁 질문의 AI 답변을 받아 센다")
    p.add_argument("command", choices=["plan", "fetch", "count"])
    p.add_argument("--slugs", default="", help="fetch 에서 이 질문만 받는다 (쉼표로 구분)")
    args = p.parse_args(argv)
    cmd, only = args.command, [s for s in args.slugs.split(",") if s]
    try:
        if cmd == "count":
            folders = sorted(f for f in DATA.glob("????-??-??") if (f / "raw").exists() and (f / "questions.json").exists())
            if not folders:
                raise Stop("저장한 답변이 없습니다. 먼저 fetch 를 실행하세요.")
            print(count(folders[-1]))
            print("저장한 곳:", folders[-1])
            return 0
        key = os.environ.get("GENRANK_API_KEY", "").strip()
        if not key:
            raise Stop("환경변수 GENRANK_API_KEY 가 없습니다. https://www.genrank.com/api-key 에서 받은 키를 넣으세요.")
        api = Api(key)
        if cmd == "plan":
            folder, questions = prepare(api)
            print(f"측정 주 {folder.name}: 질문 {len(questions)}개, 앞으로 받을 답변 {len(todo(folder, questions))}건. "
                  f"오늘 남은 한도 {api.left or '알 수 없음'}")
        else:
            print("저장한 곳:", fetch(api, only))
            if not only:
                print("다음: python data_check.py count")
        return 0
    except Stop as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())

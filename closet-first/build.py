"""근거 데이터와 화면을 만든다. 표준 라이브러리만 쓴다.

    python build.py --refresh   ../closet-data-check 에 받아 둔 최신 답변에서 data/evidence.json 을 다시 만든 뒤 빌드
    python build.py             저장된 data/evidence.json 으로 docs/ 만 다시 빌드 (API 키 필요 없음)
"""
import html
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlsplit

import content as c

ROOT = Path(__file__).parent
EVIDENCE = ROOT / "data" / "evidence.json"
RAW = ROOT.parent / "closet-data-check" / "data"
OUT = ROOT / "docs"
GENRANK = "https://www.genrank.com/ko-kr"
esc = html.escape


def used_questions():
    slugs = [s for k in c.KINDS.values() for s in k["questions"]] + c.WASH_QUESTIONS + c.RENT_QUESTIONS
    return list(dict.fromkeys(slugs))


def summarize(raw, checks, facts=None):
    """답변 원문은 옮기지 않고, 이름이 나온 AI 수와 낱말이 나온 답변 수만 남긴다. 쓸 답변이 없으면 None."""
    sys.path.insert(0, str(RAW.parent))
    from data_check import plain  # 링크 주소에 든 낱말은 AI가 한 말로 세지 않는다
    week = raw["week_start"]
    answers = [r for r in raw["responses"] if r["status"] == "ok" and r["week_start"] == week and r["response_text"]]
    texts = [plain(a["response_text"]) for a in answers]
    seen = {}
    for a in answers:
        for e in a["entities"]:
            s = seen.setdefault(e["slug"], {"name": re.sub(r"\s*\([^)]*\)$", "", e["name"]), "ais": set(), "ranks": []})
            s["ais"].add(a["model_id"])
            s["ranks"].append(e["rank"])
    if not seen:
        return None
    order = sorted(seen.items(), key=lambda x: (-len(x[1]["ais"]), sum(x[1]["ranks"]) / len(x[1]["ranks"]), x[0]))
    top, rest = order[:5], order[5:]
    last = len(top[-1][1]["ais"])
    ties = [x for x in rest if len(x[1]["ais"]) == last]
    # 다섯째와 같은 수인데 잘린 이름이 있으면 함께 적는다. 한 곳만 말한 이름은 고를 근거가 없으니 모두 뺀다
    if ties and last == 1 and len(order[0][1]["ais"]) > 1:
        top, ties = [x for x in top if len(x[1]["ais"]) > 1], []

    def hits(pattern):
        return sum(bool(re.search(pattern, t)) for t in texts)
    return {
        "text": raw["question"]["text"], "week": week, "answers": len(answers),
        "asked": len(raw["models"]), "ais": len({a["model_id"] for a in answers}),
        "names": len(seen), "single": sum(len(v["ais"]) == 1 for v in seen.values()),
        "brands": [{"slug": s, "name": v["name"], "ais": len(v["ais"])} for s, v in top],
        "ties": [{"slug": s, "name": v["name"]} for s, v in ties] if last > 1 else [],
        "checks": [{"label": label, "n": hits(p)} for label, p in checks],
        "facts": {k: hits(p) for k, p in (facts or {}).items()}}


def refresh():
    folders = sorted(f for f in RAW.glob("????-??-??") if (f / "raw").exists())
    if not folders:
        sys.exit("받아 둔 답변이 없습니다. closet-data-check 에서 data_check.py fetch 를 먼저 실행하세요.")
    folder = folders[-1]
    old = json.loads(EVIDENCE.read_text(encoding="utf-8")) if EVIDENCE.exists() else {}
    checks = {s: k["checks"] for k in c.KINDS.values() for s in k["questions"]}
    out, kept, lost = {}, [], []
    for slug in used_questions():
        path = folder / "raw" / f"{slug}.json"
        new = summarize(json.loads(path.read_text(encoding="utf-8")), checks.get(slug, []), c.FACTS.get(slug)) if path.exists() else None
        why = "쓸 답변이 없음" if path.exists() else "받은 파일이 없음"
        if new:
            out[slug] = new
            if new["ais"] < new["asked"]:
                print(f"알림: {slug} 은 AI {new['asked']}곳 중 {new['ais']}곳만 답했습니다. 화면에도 그렇게 표시합니다.")
        elif slug in old:
            out[slug] = old[slug]
            kept.append(slug)
            print(f"알림: {slug} 은 {why}. {old[slug]['week']} 주의 결과를 그대로 둡니다.")
        else:
            lost.append(f"{slug} ({why})")
    if lost or len(kept) == len(out):
        sys.exit(f"{folder.name} 주 답변으로 바꾸지 못했습니다. 저장된 결과는 그대로입니다. fetch 를 다시 실행하세요. " + ", ".join(lost))
    EVIDENCE.parent.mkdir(exist_ok=True)
    tmp = EVIDENCE.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(EVIDENCE)
    print(f"{folder.name} 주: 질문 {len(out)}개 중 {len(out) - len(kept)}개를 새로 바꿨습니다.")


def reasons(kind, ev):
    """판정마다 덧붙일 GenRank 데이터. 말할 만한 숫자가 없으면 그 판정은 비워 둔다."""
    def of(slug, text):
        q = ev[slug]
        return {"text": text, "url": f"{GENRANK}/q/{quote(slug)}", "week": week_text(q["week"])}

    main = kind["questions"][0]
    q, out = ev[main], {}
    split = "무엇을 살지는 AI끼리도 갈립니다. " if q["single"] * 2 >= q["names"] else ""
    default = of(main, f'{split}AI {q["ais"]}곳이 말한 이름 {q["names"]}개 중 {q["single"]}개는 한 곳에서만 나왔습니다.')
    out["wear"] = out["fix"] = out["pill"] = default

    slug = c.WASH_QUESTIONS[0]
    w = ev[slug]
    best = w["brands"][0]["ais"]
    names = ", ".join(b["name"] for b in w["brands"] if b["ais"] == best)
    out["wash"] = of(slug, f'집 앞까지 수거해 가는 세탁을 물었을 때 AI {w["ais"]}곳 중 {best}곳이 말한 이름: {names}')
    if n := w["facts"].get("repair"):
        out["fix"] = of(slug, f'수거 세탁을 물은 답변 {w["answers"]}편 중 {n}편에 수선 이야기도 나왔습니다. 세탁을 맡길 때 수선도 되는지 물어보세요.')
    p = ev[c.PILL_QUESTION]
    if kind["garment"] == "knit" and (n := p["facts"].get("pill")):
        out["pill"] = of(c.PILL_QUESTION, f'새 니트도 마찬가지입니다. 보풀 적은 니트를 물은 답변 {p["answers"]}편 중 {n}편이 보풀을 아예 피할 수는 없다고 했습니다.')
    if n := q["facts"].get("rent"):
        out["rent"] = of(main, f'면접 정장 브랜드를 추천해 달라고 했는데도 답변 {q["answers"]}편 중 {n}편이 대여를 함께 알려 줬습니다.')
    if n := max((k["n"] for k in q["checks"]), default=0):
        labels = ", ".join(k["label"] for k in q["checks"] if k["n"] == n)
        out["buy"] = of(main, f'답변 {q["answers"]}편 중 {n}편에 나온 살펴볼 점: {labels}. 브랜드를 고르기 전에 이것부터 견줍니다.')
    return out


def week_text(week):
    d = date.fromisoformat(week)
    return f"{d.year}년 {d.month}월 {d.day}일 주 측정"


def article(slug, q, visible):
    url = f"{GENRANK}/q/{quote(slug)}"
    rows = "".join(
        f'<li><a href="{GENRANK}/e/{quote(b["slug"])}">{esc(b["name"])}</a>'
        f'<span class="dots" aria-hidden="true">{"<i class=on></i>" * b["ais"]}{"<i></i>" * (q["ais"] - b["ais"])}</span>'
        f'<span class="n">AI {b["ais"]}곳</span></li>' for b in q["brands"])
    if q["ties"]:
        links = " ".join(f'<a href="{GENRANK}/e/{quote(b["slug"])}">{esc(b["name"])}</a>' for b in q["ties"])
        rows += f'<li class="more">똑같이 AI {q["brands"][-1]["ais"]}곳이 말한 이름<br>{links}</li>'
    elif q["single"] and q["brands"][-1]["ais"] > 1 and len(q["brands"]) < 5:
        rows += f'<li class="more">AI 한 곳만 말한 이름 {q["single"]}개는 뺐습니다.</li>'
    checks = "".join(f'<li>{esc(k["label"])} <span class="n">{q["answers"]}편 중 {k["n"]}편</span></li>'
                     for k in q["checks"] if k["n"])
    if checks:
        checks = f'<div><h4>살펴볼 점과 그 이야기가 나온 답변 수</h4><ul class="checks">{checks}</ul></div>'
    who = f'AI {q["ais"]}곳에 이렇게 물었을 때' if q["ais"] == q["asked"] else f'AI {q["asked"]}곳 중 답을 받은 {q["ais"]}곳의'
    return (f'<article data-q="{slug}"{"" if visible else " hidden"}><h3><a href="{url}">“{esc(q["text"])}”</a></h3>'
            f'<p class="sub">{who} 답변에 나온 이름</p><div class="cols"><ol class="brands">{rows}</ol>{checks}</div>'
            f'<p class="src">출처: GenRank.com · {week_text(q["week"])} · <a href="{url}">답변 원문 보기</a></p></article>')


def site(path=""):
    return c.SITE_URL.rstrip("/") + "/" + path


def is_local():
    return urlsplit(c.SITE_URL).hostname in ("localhost", "127.0.0.1")


def page(key, evidence, home=False):
    kind, up = c.KINDS[key], "" if home else "../"
    if home:
        title = "옷장부터: 내 옷 먼저 보고, AI가 꼽은 브랜드는 그다음"
        desc = "패딩, 코트, 니트, 정장을 사기 전에 집에 있는 옷을 넣어 보세요. 입을지, 세탁할지, 손질할지, 빌릴지, 살지 알려 주고, AI 답변에 나온 브랜드와 세탁·대여 서비스도 보여 줍니다."
        h1 = "사기 전에, 집에 있는 옷부터"
    else:
        title = f'{kind["label"]}, 새로 사야 할까? | 옷장부터'
        names = ", ".join(b["name"] for b in evidence[kind["questions"][0]]["brands"][:3])
        desc = f'{kind["label"]} 사기 전에 집에 있는 옷 상태로 먼저 판단하세요. AI 답변에 자주 나온 이름({names})과 확인할 점도 봅니다.'
        h1 = f'{kind["label"]} 사기 전에, 집에 있는 옷부터'
    arts = "".join(article(s, evidence[s], s in kind["questions"]) for s in used_questions())
    nav = "".join(f'<li><a href="{up}{k}/">{esc(v["label"])}</a></li>' for k, v in c.KINDS.items())
    f = c.FINDING
    data = {"start": key, "example": home, "garments": c.GARMENTS, "wash": c.WASH,
            "washQ": c.WASH_QUESTIONS, "rentQ": c.RENT_QUESTIONS,
            "kinds": {k: {n: v.get(n) for n in ("garment", "label", "pick", "once", "questions", "sample")} | {"reasons": reasons(v, evidence)}
                      for k, v in c.KINDS.items()}}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    values = {
        "url": esc(site("" if home else f"{key}/")), "image": esc(site(f"og/{'home' if home else key}.png")),
        "title": esc(title), "desc": esc(desc), "h1": esc(h1), "up": up, "fabric": kind["garment"], "articles": arts,
        "nav": nav, "data": blob,
        "finding": f'패션 추천 답변 {f["answers"]}편 중에 집에 있는 옷부터 보라고 한 답은 찾지 못했습니다.',
        "finding_note": (f'질문이 “추천해 줘”였으니 AI가 틀린 것은 아닙니다. 그래서 그 확인을 여기서 합니다. 다만 면접 정장은 '
                         f'{f["rent_answers"]}편 중 {f["rent"]}편이 빌리는 방법도 알려 줬습니다.'),
        "finding_src": f'출처: GenRank.com · {week_text(f["week"])} · 질문 {f["questions"]}개 · 낱말로 찾고 걸린 문장을 읽어 확인'}
    template = (ROOT / "src" / "page.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)


def build(out=OUT):
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    (out / "assets").mkdir(parents=True, exist_ok=True)
    for name in ("style.css", "rules.js", "store.js", "app.js"):
        shutil.copyfile(ROOT / "src" / name, out / "assets" / name)
    shutil.copyfile(ROOT / "src" / "icon.svg", out / "assets" / "icon.svg")
    shutil.copytree(ROOT / "src" / "font", out / "assets" / "font", dirs_exist_ok=True)
    # 404 는 어느 깊이의 주소에서도 뜨므로 사이트 맨 위부터 적은 주소를 쓴다
    base = urlsplit(site()).path
    nav = "".join(f'<li><a href="{base}{k}/">{esc(v["label"])}</a></li>' for k, v in c.KINDS.items())
    lost = (ROOT / "src" / "404.html").read_text(encoding="utf-8")
    (out / "404.html").write_text(lost.replace("{{base}}", base).replace("{{nav}}", nav), encoding="utf-8")
    (out / "index.html").write_text(page("padding-heavy", evidence, home=True), encoding="utf-8")
    for key in c.KINDS:
        (out / key).mkdir(exist_ok=True)
        (out / key / "index.html").write_text(page(key, evidence), encoding="utf-8")
    (out / "og").mkdir(exist_ok=True)
    for key in ("home", *c.KINDS):
        shutil.copyfile(ROOT / "src" / "og" / f"{key}.png", out / "og" / f"{key}.png")
    urls = "".join(f"  <url><loc>{esc(site(p))}</loc></url>\n" for p in ("", *(f"{k}/" for k in c.KINDS)))
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {site('sitemap.xml')}\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--slugs" in sys.argv:  # 자동 갱신에서 받을 질문 목록
        sys.exit(print(",".join(used_questions())))
    if "--refresh" in sys.argv:
        refresh()
    build()
    print(f"만들었습니다: {OUT} (페이지 {len(c.KINDS) + 1}개)")
    if is_local():
        print("주의: 공개 주소가 아직 내 PC(localhost)입니다. 올리기 전에 content.py 의 SITE_URL 을 고치고 다시 실행하세요.")

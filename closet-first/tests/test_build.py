import json
import re
import sys
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import build
import content


class Build(unittest.TestCase):
    def test_pages(self):
        with tempfile.TemporaryDirectory() as d:
            build.build(Path(d))
            pages = {p.parent.name if p.parent != Path(d) else "": p.read_text(encoding="utf-8") for p in Path(d).rglob("index.html")}
        self.assertEqual(set(pages), {"", *content.KINDS})
        self.assertEqual(len({re.search("<title>(.*?)</title>", p)[1] for p in pages.values()}), len(pages))
        for key, p in pages.items():
            self.assertNotIn("{{", p)
            self.assertNotIn("grk_", p)
            shown = re.findall(r'<article data-q="([^"]+)">', p)
            self.assertEqual(shown, content.KINDS[key or "padding-heavy"]["questions"])
            for a in re.findall(r"<article.*?</article>", p):
                self.assertIn("출처: GenRank.com", a)
                self.assertIn("주 측정", a)
                self.assertIn("https://www.genrank.com/ko-kr/q/", a)

    def test_share_tags_and_sitemap(self):
        base = "https://example.com/closet"  # 하위 폴더 주소에서도 맞아야 한다
        with tempfile.TemporaryDirectory() as d, mock.patch.object(content, "SITE_URL", base + "/"):
            out = Path(d)
            build.build(out)
            locs = [e.text for e in ElementTree.parse(out / "sitemap.xml").iter() if e.tag.endswith("loc")]
            self.assertEqual(locs, [base + "/", *(f"{base}/{k}/" for k in content.KINDS)])
            self.assertIn(f"Sitemap: {base}/sitemap.xml", (out / "robots.txt").read_text(encoding="utf-8"))
            lost = (out / "404.html").read_text(encoding="utf-8")
            self.assertIn('href="/closet/assets/style.css"', lost)
            self.assertIn('href="/closet/coat/"', lost)
            self.assertTrue((out / "assets/font/LICENSE.txt").exists() and (out / "assets/icon.svg").exists())
            images = set()
            for loc in locs:
                p = (out / loc[len(base) + 1:] / "index.html").read_text(encoding="utf-8")
                self.assertNotIn("noindex", p)
                self.assertNotIn("localhost", p)
                self.assertNotIn("jsdelivr", p)
                self.assertIn(f'<link rel="canonical" href="{loc}">', p)
                self.assertIn(f'<meta property="og:url" content="{loc}">', p)
                image = re.search('og:image" content="(.*?)"', p)[1]
                images.add(image)
                png = (out / image[len(base) + 1:]).read_bytes()
                self.assertEqual((png[:4], png[16:24]), (b"\x89PNG", (1200).to_bytes(4) + (630).to_bytes(4)))
            self.assertEqual(len(images), len(locs))

    def test_evidence_has_counts_only(self):
        ev = json.loads(build.EVIDENCE.read_text(encoding="utf-8"))
        self.assertEqual(set(ev), set(build.used_questions()))
        for q in ev.values():
            self.assertEqual(set(q), {"text", "week", "answers", "asked", "ais", "names", "single", "brands", "ties", "checks", "facts"})
            self.assertTrue(q["brands"] and all(1 <= b["ais"] <= q["ais"] for b in q["brands"]))

    def test_same_ai_counts_once(self):
        r = build.summarize(raw([("1", "울"), ("2", "면")], repeat=2), [("울", "울")])
        self.assertEqual(r["brands"], [{"slug": "x", "name": "엑스", "ais": 2}])
        self.assertEqual(r["checks"], [{"label": "울", "n": 1}])

    def test_words_inside_other_words_and_links_do_not_count(self):
        texts = ["잘 어울립니다. 링서울 추천", "겨울에 [울 니트](https://a.b/울) 하나", "울 100% 소재", "면과 울이나 캐시미어"]
        r = build.summarize(raw([(str(i), t) for i, t in enumerate(texts)]), [content.WOOL])
        self.assertEqual(r["checks"][0]["n"], 2)

    def test_missing_ai_is_shown(self):
        r = build.summarize(raw([("1", "가"), ("2", "나"), ("3", None)]), [])
        self.assertEqual((r["asked"], r["ais"], r["answers"]), (3, 2, 2))
        page = build.article("s", r, True)
        self.assertIn("AI 3곳 중 답을 받은 2곳의 답변", page)
        self.assertEqual(page.count("<i class=on></i>") + page.count("<i></i>"), 2)
        self.assertIsNone(build.summarize(raw([("1", None)]), []))

    def test_ties_are_not_cut_silently(self):
        def r(groups):  # {이름: 말한 AI 수}
            d = raw([(str(m), "가") for m in range(4)])
            for m, a in enumerate(d["responses"]):
                a["entities"] = [{"slug": n, "name": n, "rank": i} for i, (n, k) in enumerate(groups.items()) if m < k]
            return build.summarize(d, [])
        two = r({"a": 4, "b": 3, "c": 2, "d": 2, "e": 2, "f": 2, "g": 1})
        self.assertEqual([t["slug"] for t in two["ties"]], ["f"])
        self.assertIn("똑같이 AI 2곳이 말한 이름", build.article("s", two, True))
        one = r({"a": 4, "b": 2, "c": 1, "d": 1, "e": 1, "f": 1})
        self.assertEqual(([b["slug"] for b in one["brands"]], one["ties"]), (["a", "b"], []))
        self.assertIn("한 곳만 말한 이름 4개는 뺐습니다", build.article("s", one, True))

    def test_every_verdict_has_a_reason_with_source(self):
        ev = json.loads(build.EVIDENCE.read_text(encoding="utf-8"))
        ev["fashion-suits-best-general-5"]["facts"] = {"rent": 4}  # 새 주 숫자가 들어와도 시험은 그대로
        for key, kind in content.KINDS.items():
            r = build.reasons(kind, ev)
            self.assertLessEqual({"wear", "wash", "fix", "pill", "rent" if kind.get("once") else "buy"}, set(r), key)
            self.assertTrue(all("/q/" in x["url"] and "주 측정" in x["week"] for x in r.values()))
        once = content.KINDS["suit-once"]
        ev[once["questions"][0]]["facts"] = {"rent": 0}
        self.assertNotIn("rent", build.reasons(once, ev))  # 0편이면 이유로 쓰지 않는다


class Refresh(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.raw, self.ev = Path(d.name) / "data", Path(d.name) / "evidence.json"
        self.ev.write_text(build.EVIDENCE.read_text(encoding="utf-8"), encoding="utf-8")
        (self.raw / "2027-01-03" / "raw").mkdir(parents=True)
        # summarize 는 진짜 data_check 를 쓰므로 먼저 불러 둔다
        sys.path.insert(0, str(build.RAW.parent))
        import data_check  # noqa: F401
        for m in (mock.patch.object(build, "RAW", self.raw), mock.patch.object(build, "EVIDENCE", self.ev), mock.patch("builtins.print")):
            m.start()
            self.addCleanup(m.stop)

    def put(self, slug):
        r = raw([("1", "가")], week="2027-01-03")
        (self.raw / "2027-01-03" / "raw" / f"{slug}.json").write_text(json.dumps(r), encoding="utf-8")

    def test_missing_question_keeps_last_week(self):
        *some, gone = build.used_questions()
        for s in some:
            self.put(s)
        before = json.loads(self.ev.read_text(encoding="utf-8"))[gone]["week"]
        build.refresh()
        ev = json.loads(self.ev.read_text(encoding="utf-8"))
        self.assertEqual((ev[some[0]]["week"], ev[gone]["week"]), ("2027-01-03", before))

    def test_nothing_new_changes_nothing(self):
        before = self.ev.read_bytes()
        with self.assertRaises(SystemExit):
            build.refresh()
        self.assertEqual(self.ev.read_bytes(), before)


def raw(answers, week="2026-12-27", repeat=1):
    return {"week_start": week, "question": {"text": "q"}, "models": [{"model_id": m} for m, _ in answers],
            "responses": [{"model_id": m, "status": "ok" if t else "error", "week_start": week, "response_text": t,
                           "entities": [{"slug": "x", "name": "엑스 (브랜드)", "rank": 1}] * repeat} for m, t in answers]}


if __name__ == "__main__":
    unittest.main()

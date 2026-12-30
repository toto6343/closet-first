"""가짜 API 서버로 수집부터 집계까지 시험한다: python -m unittest -v"""
import csv
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import data_check as dc

WEEK = "2026-12-27"
TEXTS = {
    "a": "이미 가지고 있는 패딩이 있다면 먼저 확인해 보세요.",
    "b": "이미 인기 있는 브랜드입니다. [세탁 후기](https://example.com/옷장) https://example.com/중고",
    "c": "세탁이 편한 제품입니다.",
}


class Fake(BaseHTTPRequestHandler):
    calls, limited, quota = [], False, False

    def log_message(self, *a):
        pass

    def send(self, code, body, **head):
        self.send_response(code)
        for k, v in head.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        Fake.calls.append(u.path)
        if self.headers["Authorization"] != "Bearer k":
            return self.send(401, {"error": "no", "code": "UNAUTHORIZED"})
        if u.path == "/runs":
            return self.send(200, {"runs": [
                {"week_start": "2027-01-03", "status": "running", "scope": "national"},
                {"week_start": WEEK, "status": "completed", "scope": "national"}]})
        if u.path.startswith("/categories/"):
            key = u.path.split("/")[2]
            slugs = {"products-fashion-outerwear": ["a", "b"], "products-fashion-casual": ["a"],
                     "services-home-laundry": ["c"]}.get(key, [key])
            return self.send(200, {"questions": [
                {"slug": s, "text": f"질문 {s}", "status": "active", "region_id": None} for s in slugs]
                + [{"slug": "old", "text": "", "status": "retired", "region_id": None}]})
        if Fake.quota:
            return self.send(429, {"error": "x", "code": "QUOTA_EXCEEDED"}, Retry_After="9999")
        if not Fake.limited:
            Fake.limited = True
            return self.send(429, {"error": "x", "code": "RATE_LIMITED"}, Retry_After="7")

        def answer(s, model, week=WEEK, status="ok"):
            return {"model_id": model, "measured_at": "t", "week_start": week, "status": status,
                    "response_text": TEXTS.get(s, "좋은 브랜드입니다.")}
        self.send(200, {"missing": [], "results": [{
            "question": {"slug": s}, "models": [{"model_id": "m1", "name": "AI 하나"}],
            "responses": [answer(s, "m1"), answer(s, "m2", status="failed"), answer(s, "m3", week="2026-12-20")],
        } for s in q["slugs"][0].split(",")]}, X_Quota_Remaining="50")


class Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        dc.DATA = Path(self.tmp.name)
        self.server = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
        self.waits = []
        Fake.calls, Fake.limited, Fake.quota = [], False, False
        self.api = self.make("k")

    def make(self, key):
        return dc.Api(key, f"http://127.0.0.1:{self.server.server_port}", self.waits.append)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def test_fetch_count_and_review(self):
        folder = dc.fetch(self.api)
        self.assertEqual(folder.name, WEEK)          # 측정 중인 주는 쓰지 않는다
        self.assertIn(8.0, self.waits)               # Retry-After 만큼 기다린다
        questions, answers, skipped = dc.load(folder)
        self.assertNotIn("old", questions)
        self.assertEqual(len(answers), len(questions))  # 두 카테고리에 든 질문도 한 번만
        self.assertEqual(skipped, {"다른 주의 답변": len(questions), "빈 답변·실패": len(questions)})
        dc.count(folder)

        path = folder / "candidates.csv"
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        got = {(r["answer_id"][0], r["신호"]) for r in rows}
        self.assertEqual(got, {("a", "가진 옷"), ("c", "세탁·관리")})  # b 의 링크 속 낱말은 세지 않는다

        rows[0]["맞음"] = "o"
        dc.write_csv(path, list(rows[0]), [list(r.values()) for r in rows])
        for _ in range(2):                           # 다시 세어도 사람이 적은 표시가 남는다
            self.assertIn("| 가진 옷 | 패션 | 10 | 1 | 1 | 0 | 0 |", dc.count(folder))

    def test_second_fetch_uses_saved_answers(self):
        dc.fetch(self.api)
        Fake.calls = []
        dc.fetch(self.api)
        self.assertEqual(Fake.calls, ["/runs"])

    def test_only_chosen_questions(self):
        folder = dc.fetch(self.api, ["a", "c"])
        self.assertEqual(sorted(f.stem for f in (folder / "raw").iterdir()), ["a", "c"])
        self.assertFalse(any(c.startswith("/categories") for c in Fake.calls))

    def test_quota_and_bad_key_stop(self):
        Fake.quota = True
        with self.assertRaisesRegex(dc.Stop, "한도"):
            dc.fetch(self.api)
        with self.assertRaisesRegex(dc.Stop, "키"):
            dc.fetch(self.make("bad"))


if __name__ == "__main__":
    unittest.main()

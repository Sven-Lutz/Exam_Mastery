"""Written/handwritten solution submissions (em-submission-v1): separate layers that are never merged, deterministic
number checks only for learner-typed input, rubric and model solution only after submission, files only in the private
Mastery home (content-checked type, size, page count), CD-7 briefs, rule-based next activity, server guards. The
ledger never takes a submission layer as state input. Synthetic files only; no model calls."""
import base64
import http.client
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from exam_mastery.mastery import MasteryError, ledger as L, submissions as S
from exam_mastery.learning.experience_adaptation import track_for_unit
from exam_mastery.learning.experience_evidence import assessment_revision

REPO = Path(__file__).resolve().parents[1]
UNIT = json.loads((REPO / "fixtures" / "experience_attention_reference.json").read_text(encoding="utf-8"))
TASK = {a["id"]: a for a in UNIT["assessments"]}


def pdf_bytes(pages=3, password=None):
    import pymupdf
    doc = pymupdf.open()
    for n in range(pages):
        page = doc.new_page(width=420, height=595)
        page.insert_text((48, 72), f"Eigene Loesung, Seite {n + 1}", fontsize=16)
        page.draw_line((48, 100), (360, 140 + 20 * n))
    if password:
        return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password + "o")
    return doc.tobytes()


def png_bytes(w=60, h=80, shade=210):
    import pymupdf
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w, h), False)
    pix.clear_with(shade)
    return pix.tobytes("png")


HEIC = b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 64


def b64(data):
    return base64.b64encode(data).decode()


def make_home(tmp):
    """A minimal built library: library.json for the public attention unit (no products needed for the API)."""
    home = Path(tmp).resolve() / "Mastery"
    home.mkdir()
    entry = {"slug": "attention", "title": UNIT["title"], "unit_id": UNIT["unit_id"], "private": False,
             "products": {"interactive": "units/attention/Interaktiv/index.html"},
             "practice_store": {"key": "em-practice-v1", "unit_id": UNIT["unit_id"], "assessment_revision": assessment_revision(UNIT)},
             "competencies": [{"id": c["id"], "label": c.get("description", c["id"])} for c in UNIT["competencies"]],
             "assessments": [{"id": a["id"], "role": a.get("role", "core"), "competency_ids": a["competency_ids"],
                              "anchor": "exercise-x", "title": a["id"]} for a in UNIT["assessments"]],
             "adaptive_track": track_for_unit(UNIT), "tracks": []}
    (home / "library.json").write_text(json.dumps({"schema": "mastery-library-v1", "units": [entry]}), encoding="utf-8")
    return home


class Submissions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mastery-submit-")
        self.home = make_home(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, task="task/backprop-numeric"):
        return S.start(self.home, {"unit": "attention", "task": task})

    def test_task_view_and_open_attempt_hide_rubric_and_solution(self):
        view = S.task_view(self.home, "attention", "task/backprop-numeric")
        self.assertEqual(view["prompt"], TASK["task/backprop-numeric"]["prompt"])
        self.assertTrue(view["numeric_check"])
        rec = self.start()
        self.assertEqual((rec["status"], rec["submitted_at"], rec["revealed_at"]), ("started", None, None))
        d = S.detail(self.home, rec["id"])
        dump = json.dumps(d, ensure_ascii=False)
        self.assertNotIn("reveal", d)
        self.assertNotIn(TASK["task/backprop-numeric"]["solution"][:60], dump)
        for r in TASK["task/backprop-numeric"]["rubric"]:
            self.assertNotIn(r["criterion"], dump)
        self.assertNotIn("brief", d)
        with self.assertRaises(MasteryError):
            S.self_assess(self.home, rec["id"], {"criteria": ["met"] * 3, "confidence": "high"})
        with self.assertRaises(MasteryError):
            S.model_review(self.home, rec["id"], {"text": "gut"})
        with self.assertRaises(MasteryError):
            S.submit(self.home, rec["id"], {})            # nothing handed in
        for bad in ({"unit": "attention", "task": "task/none"}, {"unit": "../x", "task": "task/dimensions"},
                    {"unit": "attention", "task": "task/dimensions", "extra": 1}):
            with self.assertRaises(MasteryError):
                S.start(self.home, bad)

    def test_files_type_size_pages_and_storage(self):
        rec = self.start()
        sid = rec["id"]
        pdf3 = pdf_bytes(3)
        rec = S.add_file(self.home, sid, {"filename": "Goodnotes Export.pdf", "mime": "application/pdf", "data_base64": b64(pdf3)})
        f = rec["files"][0]
        self.assertEqual((f["ext"], f["mime"], f["pages"], f["thumbnail"], f["name"]), ("pdf", "application/pdf", 3, True, "Goodnotes Export.pdf"))
        folder = self.home / "submissions" / "attention" / sid
        stored = folder / (f["sha256"] + ".pdf")
        self.assertTrue(stored.is_file() and (folder / (f["sha256"] + ".p1.png")).read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(S.file_path(self.home, sid, f["sha256"] + ".pdf"), (stored, "application/pdf"))
        rec = S.add_file(self.home, sid, {"filename": "C:\\Users\\x\\foto.png", "mime": "image/png", "data_base64": b64(png_bytes())})
        self.assertEqual((rec["files"][1]["name"], rec["files"][1]["pages"], rec["files"][1]["thumbnail"]), ("foto.png", 1, False))
        rec = S.add_file(self.home, sid, {"filename": "IMG_0001.HEIC", "mime": "", "data_base64": b64(HEIC)})
        self.assertEqual(rec["files"][2]["mime"], "image/heic")
        jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 32
        rec = S.add_file(self.home, sid, {"filename": "scan.jpg", "mime": "image/jpeg", "data_base64": b64(jpeg)})
        self.assertEqual(rec["files"][3]["ext"], "jpg")
        bad = [({"filename": "x.txt", "mime": "text/plain", "data_base64": b64(b"hello")}, "Nur PDF"),
               ({"filename": "x.pdf", "mime": "application/pdf", "data_base64": b64(png_bytes(shade=1))}, "passt nicht"),
               ({"filename": "x.svg", "mime": "image/svg+xml", "data_base64": b64(png_bytes(shade=2))}, "passt nicht"),
               ({"filename": "x.pdf", "mime": "application/pdf", "data_base64": b64(b"%PDF-1.7 kaputt")}, "PDF"),
               ({"filename": "x.pdf", "mime": "application/pdf", "data_base64": b64(pdf_bytes(1, password="geheim"))}, "passwort"),
               ({"filename": "x.pdf", "mime": "application/pdf", "data_base64": b64(pdf3)}, "schon"),
               ({"filename": "x.png", "mime": "image/png", "data_base64": "###"}, "base64"),
               ({"filename": "x.png", "data_base64": b64(png_bytes(shade=3)), "path": "/etc"}, "Erwartet")]
        for body, msg in bad:
            with self.assertRaises(MasteryError) as ctx:
                S.add_file(self.home, sid, body)
            self.assertIn(msg.lower(), str(ctx.exception).lower(), body.get("filename"))
        with mock.patch.object(S, "MAX_FILE_BYTES", 100):
            with self.assertRaises(MasteryError) as ctx:
                S.add_file(self.home, sid, {"filename": "big.png", "mime": "image/png", "data_base64": b64(png_bytes(shade=4))})
            self.assertIn("zu groß", str(ctx.exception))
        with mock.patch.object(S, "MAX_PDF_PAGES", 2), self.assertRaises(MasteryError):
            S.add_file(self.home, sid, {"filename": "long.pdf", "mime": "application/pdf", "data_base64": b64(pdf_bytes(4))})
        with mock.patch.object(S, "MAX_FILES", 4), self.assertRaises(MasteryError):
            S.add_file(self.home, sid, {"filename": "more.png", "mime": "image/png", "data_base64": b64(png_bytes(shade=5))})
        rec = S.remove_file(self.home, sid, {"sha256": rec["files"][3]["sha256"]})
        self.assertEqual(len(rec["files"]), 3)
        self.assertEqual(sorted(p.name for p in folder.iterdir() if not p.name.startswith(".")),
                         sorted([f["sha256"] + "." + f["ext"] for f in rec["files"]] + [rec["files"][0]["sha256"] + ".p1.png", "record.json"]))

    def test_paths_are_confined_to_the_home(self):
        sid = self.start()["id"]
        S.add_file(self.home, sid, {"filename": "a.png", "mime": "image/png", "data_base64": b64(png_bytes())})
        for name in ("../record.json", "record.json", "0" * 64 + ".png", "a" * 64 + ".exe", "/etc/passwd"):
            with self.assertRaises(MasteryError):
                S.file_path(self.home, sid, name)
        for sid_bad in ("../../x", "s20261130t000000-zzzzzzzz", "", None):
            with self.assertRaises(MasteryError):
                S.detail(self.home, sid_bad)
        rec = json.loads((self.home / "submissions" / "attention" / sid / "record.json").read_text(encoding="utf-8"))
        self.assertNotIn(str(self.home), json.dumps(rec))           # no local paths in the record
        evil = self.home / "submissions" / "attention" / "s20261130t000000-00000000"
        evil.parent.mkdir(parents=True, exist_ok=True)
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        (outside / "record.json").write_text(json.dumps({**rec, "id": evil.name}), encoding="utf-8")
        evil.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(MasteryError):
            S.detail(self.home, evil.name)
        self.assertNotIn(evil.name, S.store(self.home)["submissions"])

    def test_layers_stay_separate_and_number_check_is_deterministic(self):
        sid = self.start()["id"]
        S.add_file(self.home, sid, {"filename": "a.pdf", "mime": "application/pdf", "data_base64": b64(pdf_bytes(2))})
        rec = S.submit(self.home, sid, {"final_result": "0,280058", "steps": "a = 2*3 = 6\nb = 2*3 = 7"})
        self.assertEqual(set(rec["layers"]), set(S.LAYERS))
        self.assertEqual((rec["status"], rec["revealed_at"]), ("submitted", rec["submitted_at"]))
        tr, mc = rec["layers"]["transcription"], rec["layers"]["math_check"]
        self.assertEqual((tr["source"], tr["final_result"], tr["uncertainty"]), ("learner_typed", "0,280058", "learner_typed_not_compared_with_files"))
        self.assertEqual((mc["source"], mc["status"], mc["final_result"]["verdict"], mc["final_result"]["error_category"]),
                         ("deterministic", "FAIL", "FAIL", "attention/softmax-normaliser-ignored"))
        self.assertEqual([s["verdict"] for s in mc["steps"]], ["PASS", "FAIL"])
        self.assertIsNone(rec["layers"]["self_assessment"])
        self.assertIsNone(rec["layers"]["model_review"])
        self.assertIsNone(rec["layers"]["human_review"])
        with self.assertRaises(MasteryError):       # files are immutable after the submission
            S.add_file(self.home, sid, {"filename": "b.png", "mime": "image/png", "data_base64": b64(png_bytes())})
        with self.assertRaises(MasteryError):
            S.submit(self.home, sid, {"final_result": "0,161307"})
        d = S.detail(self.home, sid)
        self.assertEqual(d["reveal"]["solution"], TASK["task/backprop-numeric"]["solution"])
        self.assertEqual(d["next"]["rule"], "RS1")                   # known error pattern of the typed number
        self.assertTrue(d["feedback"]["misconceptions"][0]["matched"])
        self.assertIn("teaching-teach-backprop", d["feedback"]["misconceptions"][0]["worked_example"]["href"])
        before = json.loads(json.dumps(d["record"]["layers"]))
        S.self_assess(self.home, sid, {"criteria": ["met", "met", "met"], "confidence": "high"})
        S.model_review(self.home, sid, {"text": "Alles richtig, sehr gut."})
        after = S.detail(self.home, sid)["record"]["layers"]
        self.assertEqual({k: after[k] for k in ("transcription", "math_check")}, {k: before[k] for k in ("transcription", "math_check")})
        self.assertEqual(after["math_check"]["status"], "FAIL")      # neither self-assessment nor model praise changes it
        self.assertEqual((after["model_review"]["label"], after["model_review"]["source"]), ("FEEDBACK_UNVERIFIED", "agent_judgement"))
        self.assertEqual(after["self_assessment"]["source"], "self_report")
        # pass, rounding and untestable inputs
        self.assertEqual(S.math_check(TASK["task/backprop-numeric"], "0,161307", [])["status"], "PASS")
        self.assertEqual(S.math_check(TASK["task/backprop-numeric"], "0,1615", [])["final_result"]["verdict"], "FAIL")
        self.assertEqual(S.math_check(TASK["task/backprop-numeric"], "keine Ahnung", [])["final_result"]["verdict"], "NOT_TESTED")
        none = S.math_check(TASK["task/dimensions"], "5x7", [])
        self.assertEqual((none["status"], none["final_result"]["verdict"]), ("NOT_TESTED", "NOT_TESTED"))
        self.assertEqual(S.math_check(TASK["task/dimensions"], "", [])["status"], "NOT_TESTED")

    def test_next_activity_never_claims_mastery_from_self_assessment(self):
        def run(task, ratings, final=""):
            sid = S.start(self.home, {"unit": "attention", "task": task})["id"]
            S.add_file(self.home, sid, {"filename": "a.png", "mime": "image/png", "data_base64": b64(png_bytes())})
            S.submit(self.home, sid, {"final_result": final})
            self.assertEqual(S.detail(self.home, sid)["next"]["rule"], "RS0")
            S.self_assess(self.home, sid, {"criteria": ratings, "confidence": "medium"})
            return S.detail(self.home, sid)["next"]
        size = lambda t: len(TASK[t]["rubric"])
        n = run("task/variance", ["met"] * size("task/variance"))
        self.assertEqual(n["rule"], "RS4")
        self.assertIn("kein Kompetenznachweis", n["why"])
        self.assertIn("Selbsteinschätzung (nicht geprüft)", n["basis"])
        self.assertEqual((n["steps"][0]["kind"], n["steps"][0]["task"]), ("task", "task/correlated-transfer"))
        n = run("task/mask-debug", ["not_met"] + ["met"] * (size("task/mask-debug") - 1))
        self.assertEqual(n["rule"], "RS2")
        self.assertEqual(n["steps"][0]["kind"], "section")
        self.assertEqual(n["steps"][-1]["kind"], "task")
        n = run("task/dimensions", ["partial"] + ["met"] * (size("task/dimensions") - 1))
        self.assertEqual(n["rule"], "RS3")
        n = run("task/backprop-numeric", ["met", "met", "met"], final="0,161307")
        self.assertEqual(n["rule"], "RS4")
        self.assertIn("Kontrollzahl regelbasiert richtig", n["basis"])
        for bad in ({"criteria": ["met"], "confidence": "high"}, {"criteria": ["met", "met", "good"], "confidence": "high"},
                    {"criteria": ["met", "met", "met"], "confidence": "sehr"}):
            with self.assertRaises(MasteryError):
                S.self_assess(self.home, S.store(self.home)["submissions"].popitem()[0], bad)

    def test_review_brief_respects_cd7(self):
        for task, withheld in (("task/correlated-transfer", True), ("task/dimensions", False)):
            sid = S.start(self.home, {"unit": "attention", "task": task})["id"]
            S.submit(self.home, sid, {"final_result": "42", "steps": ""})
            brief = S.detail(self.home, sid)["brief"]
            self.assertIn(TASK[task]["prompt"][:50], brief)
            self.assertIn(TASK[task]["rubric"][0]["criterion"], brief)
            self.assertIn("Daten", brief)
            self.assertIn("Mastery sendet nichts", brief)
            self.assertEqual(TASK[task]["solution"][:80] in brief, not withheld, task)
            self.assertEqual("Keine Musterlösung (Nachweisaufgabe)" in brief, withheld, task)

    def test_ledger_never_takes_a_submission_as_state_input(self):
        sid = self.start()["id"]
        S.add_file(self.home, sid, {"filename": "a.pdf", "mime": "application/pdf", "data_base64": b64(pdf_bytes(1))})
        S.submit(self.home, sid, {"final_result": "0,161307"})
        S.self_assess(self.home, sid, {"criteria": ["met", "met", "met"], "confidence": "high"})
        S.model_review(self.home, sid, {"text": "Beherrscht."})
        cat = json.loads((self.home / "library.json").read_text(encoding="utf-8"))
        storage = {"em-submission-v1": S.store(self.home)}
        led = L.build_ledger(storage, cat)
        subs = [e for e in led["events"] if e["store"] == "em-submission-v1"]
        self.assertEqual([e["type"] for e in subs], ["submission_start", "submission", "solution_reveal", "math_check", "self_assessment", "model_review"])
        self.assertFalse(any(e["state_input"] for e in subs))
        self.assertEqual(next(e for e in subs if e["type"] == "submission")["assist"], "unassisted")
        self.assertEqual(L.summarize(led, cat)["competencies"], L.summarize(L.build_ledger({}, cat), cat)["competencies"])
        # a second attempt on the same task after the revealed model solution is assisted
        from datetime import datetime, timedelta, timezone
        later = (datetime.now(timezone.utc) + timedelta(seconds=3)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        with mock.patch.object(S, "now", return_value=later):
            sid2 = self.start()["id"]
            S.submit(self.home, sid2, {"final_result": "0,161307"})
        led = L.build_ledger({"em-submission-v1": S.store(self.home)}, cat)
        self.assertEqual(next(e for e in led["events"] if e["id"] == f"em-submission-v1#{sid2}#layers#1")["assist"], "assisted")


def _req(base, path, method="GET", body=None, headers=None):
    host, port = base.split("//")[1].rstrip("/").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=20)
    conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    hdrs = {"Host": f"{host}:{port}", **({"Content-Type": "application/json", "Content-Length": str(len(data))} if data is not None else {}),
            **(headers or {})}
    for k, v in hdrs.items():
        conn.putheader(k, v)
    conn.endheaders(data)
    r = conn.getresponse()
    out = r.status, dict(r.getheaders()), r.read()
    conn.close()
    return out


class SubmissionServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from exam_mastery.mastery.server import start_in_thread
        cls.tmp = tempfile.TemporaryDirectory(prefix="mastery-submit-http-")
        cls.home = make_home(cls.tmp.name)
        cls.server, cls.base = start_in_thread(cls.home)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def test_flow_and_guards(self):
        base, origin = self.base, self.base.rstrip("/")
        st, _, data = _req(base, "/api/submissions/task?unit=attention&task=task%2Fdimensions")
        self.assertEqual(st, 200)
        self.assertNotIn("rubric", json.loads(data))
        st, _, data = _req(base, "/api/submissions", "POST", {"unit": "attention", "task": "task/dimensions"}, {"Origin": origin})
        self.assertEqual(st, 200, data)
        sid = json.loads(data)["id"]
        # guards: other origin, other host, non-JSON, oversize, unknown action
        start = {"unit": "attention", "task": "task/dimensions"}
        self.assertEqual(_req(base, "/api/submissions", "POST", start, {"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(_req(base, "/api/submissions", "POST", start, {"Host": "evil.example:80"})[0], 403)
        self.assertEqual(_req(base, "/api/submissions", "GET", None, {"Host": "evil.example:80"})[0], 403)
        self.assertEqual(_req(base, "/api/submissions", "POST", b"unit=x", {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(_req(base, f"/api/submissions/{sid}/submit", "POST", b"{}", {"Content-Length": "999999"})[0], 413)
        self.assertEqual(_req(base, f"/api/submissions/{sid}/files", "POST", b"{}", {"Content-Length": str(S.MAX_UPLOAD_BODY + 1)})[0], 413)
        self.assertEqual(_req(base, f"/api/submissions/{sid}/delete", "POST", {})[0], 404)
        st, _, data = _req(base, f"/api/submissions/{sid}/files", "POST", {"filename": "x.html", "mime": "text/html", "data_base64": b64(b"<script>")}, {"Origin": origin})
        self.assertEqual(st, 400)
        self.assertIn("Nur PDF", json.loads(data)["error"])
        pdf = pdf_bytes(2)
        st, _, data = _req(base, f"/api/submissions/{sid}/files", "POST", {"filename": "a.pdf", "mime": "application/pdf", "data_base64": b64(pdf)}, {"Origin": origin})
        self.assertEqual(st, 200, data)
        d = json.loads(data)
        self.assertNotIn("reveal", d)
        sha = d["record"]["files"][0]["sha256"]
        st, hdrs, body = _req(base, f"/api/submissions/{sid}/files/{sha}.pdf")
        self.assertEqual((st, hdrs["Content-Type"], body), (200, "application/pdf", pdf))
        self.assertIn("sandbox", hdrs["Content-Security-Policy"])
        st, hdrs, body = _req(base, f"/api/submissions/{sid}/files/{sha}.p1.png")
        self.assertEqual((st, hdrs["Content-Type"], body[:4]), (200, "image/png", b"\x89PNG"))
        for path in (f"/api/submissions/{sid}/files/{sha}.png", f"/api/submissions/{sid}/files/..%2Frecord.json",
                     f"/api/submissions/{sid}/record.json", "/api/submissions/s20261130t000000-00000000",
                     "/submissions/attention/" + sid + "/record.json", "/api/submissions/task?unit=attention&task=..%2F..%2Fx"):
            self.assertEqual(_req(base, path)[0], 404, path)
        st, _, data = _req(base, f"/api/submissions/{sid}/submit", "POST", {"final_result": "", "steps": ""}, {"Origin": origin})
        d = json.loads(data)
        self.assertEqual((st, d["record"]["status"]), (200, "submitted"))
        self.assertEqual(d["reveal"]["rubric"], TASK["task/dimensions"]["rubric"])
        st, _, data = _req(base, f"/api/submissions/{sid}/self-assessment", "POST", {"criteria": ["met", "partial", "met"], "confidence": "low"}, {"Origin": origin})
        self.assertEqual((st, json.loads(data)["next"]["rule"]), (200, "RS3"))
        st, _, data = _req(base, f"/api/submissions/{sid}/model-review", "POST", {"text": "Kriterium 2 fehlt."}, {"Origin": origin})
        self.assertEqual(json.loads(data)["record"]["layers"]["model_review"]["label"], "FEEDBACK_UNVERIFIED")
        st, _, data = _req(base, "/api/submissions")
        self.assertEqual(list(json.loads(data)["submissions"]), [sid])
        self.assertFalse((REPO / "submissions").exists())


if __name__ == "__main__":
    unittest.main()

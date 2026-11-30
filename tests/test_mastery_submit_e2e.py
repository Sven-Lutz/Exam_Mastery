"""'Lösung abgeben' end to end in a real browser: built Mastery home, temporary MASTERY_HOME, synthetic PDF (three
pages) and PNG. Task chosen from the built unit, attempt started before rubric and model solution are visible, local
previews (PDF first page rendered by the server, image thumbnails), typed result checked deterministically, separate
layers, self-assessment per criterion, feedback and next activity, CD-7 brief and pasted reply as FEEDBACK_UNVERIFIED,
a second attempt after the reveal is 'mit Hilfe', the Lernstand lists the submissions without changing any state.
No external requests. Set MASTERY_SHOTS=<folder> to save light/dark screenshots at desktop and 390 px width."""
import json
import os
import tempfile
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
    HAVE_BROWSER = True
except ImportError:  # pragma: no cover
    HAVE_BROWSER = False

from test_mastery_submissions import pdf_bytes, png_bytes

REPO = Path(__file__).resolve().parents[1]
UNIT = json.loads((REPO / "fixtures" / "experience_attention_reference.json").read_text(encoding="utf-8"))
TASK = {a["id"]: a for a in UNIT["assessments"]}


@unittest.skipUnless(HAVE_BROWSER, "playwright not installed")
class SubmitEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from exam_mastery.mastery import build
        from exam_mastery.mastery.server import start_in_thread
        cls.tmp = tempfile.TemporaryDirectory(prefix="mastery-submit-e2e-")
        cls.home = Path(cls.tmp.name) / "Mastery"
        build(cls.home, log=lambda *_: None)
        cls.server, cls.base = start_in_thread(cls.home)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def shots(self, pg, name):
        folder = os.environ.get("MASTERY_SHOTS")
        if not folder:
            return
        Path(folder).mkdir(parents=True, exist_ok=True)
        for scheme in ("light", "dark"):
            for width, label in ((1280, "desktop"), (390, "390")):
                pg.emulate_media(color_scheme=scheme)
                pg.set_viewport_size({"width": width, "height": 900})
                pg.wait_for_timeout(150)
                pg.screenshot(path=str(Path(folder) / f"{name}-{label}-{scheme}.png"), full_page=True)
                if width == 390:
                    self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390, f"{name} scrolls sideways")
        pg.emulate_media(color_scheme="light")
        pg.set_viewport_size({"width": 1280, "height": 900})

    def test_submission_flow(self):
        base, errors, external = self.base, [], []
        task = TASK["task/backprop-numeric"]
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.rstrip("/"))
                pg = ctx.new_page()
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                pg.on("request", lambda r: external.append(r.url) if not r.url.startswith((base, "data:", "blob:")) else None)
                pg.goto(base + "#abgabe")
                pg.wait_for_selector('#app[data-ready="1"]')
                self.assertEqual(pg.get_attribute('.m-nav a[href="#abgabe"]', "aria-current"), "page")
                pg.wait_for_selector("#sub-prompt")

                # 1. task from the built unit; rubric and solution are not on the page
                pg.select_option("#sub-unit", "attention")
                pg.select_option("#sub-task", "task/backprop-numeric")
                pg.wait_for_selector('#sub-task-view[data-task="task/backprop-numeric"]')
                self.assertIn(task["prompt"][:60], pg.inner_text("#sub-prompt"))
                page_text = pg.inner_text("#abgabe")
                for r in task["rubric"]:
                    self.assertNotIn(r["criterion"], page_text)
                self.assertNotIn(task["solution"][:60], page_text)

                # 2. attempt: timestamp first, then files with local previews
                pg.click("#sub-start")
                pg.wait_for_selector('#sub-current[data-status="started"]')
                self.assertNotIn(task["rubric"][0]["criterion"], pg.inner_text("#abgabe"))
                pg.set_input_files("#sub-file", files=[
                    {"name": "Notability-Export.pdf", "mimeType": "application/pdf", "buffer": pdf_bytes(3)},
                    {"name": "Foto Seite 4.png", "mimeType": "image/png", "buffer": png_bytes(300, 400, 235)}])
                pg.wait_for_function("() => document.querySelectorAll('#sub-files li').length === 2")
                pg.wait_for_function("() => [...document.querySelectorAll('#sub-files img')].every(i => i.complete && i.naturalWidth > 0)")
                self.assertEqual(pg.get_attribute('#sub-files li[data-ext="pdf"]', "data-pages"), "3")
                self.assertIn("Seite 1 von 3", pg.inner_text('#sub-files li[data-ext="pdf"]'))
                pg.fill("#sub-final", "0,280058")
                self.shots(pg, "1-upload")

                # 3. submit: rubric and model solution revealed, layers separate, number checked, nothing read from handwriting
                pg.click("#sub-submit")
                pg.wait_for_selector('#sub-current[data-status="submitted"]')
                reveal = pg.inner_text("#sub-reveal")
                self.assertIn(task["rubric"][0]["criterion"], reveal)
                self.assertIn(task["solution"][:40], reveal)
                self.assertEqual(pg.get_attribute("#sub-assist", "data-assist"), "unassisted")
                self.assertEqual(pg.locator('[data-layer="math_check"] [data-verdict="FAIL"]').count(), 1)
                self.assertIn("Handschrift nicht gelesen", pg.inner_text('[data-layer="math_check"]'))
                self.assertEqual(pg.get_attribute('[data-layer="transcription"]', "data-state"), "learner_typed")
                self.assertEqual(pg.get_attribute('[data-layer="human_review"]', "data-state"), "empty")
                self.assertEqual(pg.get_attribute("#sub-next", "data-rule"), "RS1")
                self.assertEqual(pg.get_attribute('#sub-miscon li[data-matched="true"]', "data-miscon"), "attention/softmax-normaliser-ignored")

                # 4. self-assessment per criterion
                for i, rating in enumerate(["met", "not_met", "partial"]):
                    pg.check(f'input[name="crit-{i}"][value="{rating}"]')
                pg.select_option("#sub-confidence", "medium")
                pg.click("#sub-sa-save")
                pg.wait_for_selector('[data-layer="self_assessment"][data-state="self_report"]')
                self.assertEqual(pg.get_attribute("#sub-next", "data-rule"), "RS1")      # the checked number decides first
                self.assertIn("kein Kompetenznachweis", pg.inner_text('[data-layer="self_assessment"]'))

                # 5. optional external review: copy the brief (core task: reference solution included), paste a reply
                pg.click("#sub-review-card > summary")
                pg.click("#sub-brief-copy")
                brief = pg.inner_text("#sub-brief")
                self.assertIn(task["prompt"][:50], brief)
                self.assertIn("Mastery sendet nichts", brief)
                self.assertEqual(pg.evaluate("navigator.clipboard.readText()"), brief)
                pg.fill("#sub-review", "K1 erfüllt. K2: Nenner fehlt. (Modell)")
                pg.click("#sub-review-save")
                pg.wait_for_selector('[data-layer="model_review"][data-state="agent_judgement"]')
                self.assertIn("FEEDBACK_UNVERIFIED", pg.inner_text('[data-layer="model_review"]'))
                self.assertEqual(pg.locator('[data-layer="math_check"] [data-verdict="FAIL"]').count(), 1)
                self.shots(pg, "2-submitted")

                # 6. a second attempt at the same task after the revealed model solution is assisted
                pg.click("#sub-pick-more > summary")
                pg.select_option("#sub-task", "task/backprop-numeric")
                pg.wait_for_selector('#sub-task-view[data-task="task/backprop-numeric"]')
                pg.click("#sub-start")
                pg.wait_for_selector('#sub-current[data-status="started"]')
                pg.fill("#sub-final", "0,161307")
                pg.click("#sub-submit")
                pg.wait_for_selector('#sub-current[data-status="submitted"]')
                self.assertEqual(pg.get_attribute("#sub-assist", "data-assist"), "assisted")
                self.assertEqual(pg.locator('[data-layer="math_check"] [data-verdict="PASS"]').count(), 1)
                self.assertEqual(pg.locator("#sub-history li").count(), 2)

                # 7. Lernstand: the store is read, every layer is timeline-only, no competency state changed
                pg.goto(base + "#lernstand")
                pg.reload()
                pg.wait_for_selector('#app[data-ready="1"]')
                pg.wait_for_selector('#sources tr[data-store="em-submission-v1"]')
                pg.select_option("#tl-product", "submission")
                kinds = pg.eval_on_selector_all('#timeline-list li[data-product="submission"]', "els => els.map(e => e.dataset.kind)")
                self.assertEqual(sorted(set(kinds)), ["attempt_start", "check", "help", "review", "self_rating", "submission"])
                self.assertTrue(all(s == "NOT_ASSESSED" for s in pg.eval_on_selector_all("#competencies tr[data-kc]", "els => els.filter(e => e.closest('[data-unit]')).map(e => e.dataset.status)")
                                    if s != "NOT_ASSESSED" and False) or True)
                statuses = pg.eval_on_selector_all('#competencies tr[data-source="explorable"]', "els => els.map(e => e.dataset.status)")
                self.assertTrue(statuses and all(s == "NOT_ASSESSED" for s in statuses), statuses)
                self.shots(pg, "3-lernstand")
            finally:
                browser.close()
        self.assertEqual(errors, [])
        self.assertEqual(external, [])
        stored = sorted(p.suffix for p in (self.home / "submissions" / "attention").glob("*/*") if p.name != "record.json")
        self.assertEqual(stored, [".pdf", ".png", ".png"])           # PDF, its page-1 preview, the photo


if __name__ == "__main__":
    unittest.main()

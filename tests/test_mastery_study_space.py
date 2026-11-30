"""Lernraum (Study Space, PRODUCT_CONTRACT "Study Space instead of 'today'"): a continuous home without daily quota or
midnight reset, three learning modes (Adaptiv, Freies Lernen, Prüfungsvorbereitung) whose recommendation is justified
("Warum?") and always overridable, course goals as information only, Anki due data labelled as scheduling data, evidence
present/missing per course, focus mode, theme toggle and keyboard navigation. Also: the course-goal API, the em-home-v1
preference store in the server backup, read-only Anki due instants from throwaway collections, and the chapter app's
elapsed-time "later" rule (CD-2). Real browser, temporary MASTERY_HOME, no external requests, no real Anki collection.

Screenshots: set MASTERY_SHOTS_DIR to a folder to save the Lernraum in light/dark at 1440 and 390 px."""
import base64
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
    HAVE_BROWSER = True
except ImportError:  # pragma: no cover
    HAVE_BROWSER = False
try:
    from anki.collection import Collection, DeckIdLimit, ExportAnkiPackageOptions
    HAVE_ANKI = True
except ImportError:  # pragma: no cover
    HAVE_ANKI = False

from exam_mastery.mastery import MasteryError, validate_state
from exam_mastery.mastery import anki_stats as A
from exam_mastery.mastery import courses as C

REPO = Path(__file__).resolve().parents[1]
UNIT_ID = json.loads((REPO / "fixtures" / "experience_attention_reference.json").read_text(encoding="utf-8"))["unit_id"]
DECK = "Exam Mastery::" + json.loads((REPO / "fixtures" / "experience_attention_reference.json").read_text(encoding="utf-8"))["title"]


def _course(home, slug="demo-kurs", title="Beispielkurs (synthetisch)"):
    """A hand-written, source-free course record (load_course adopts such records); no lecture material."""
    cdir = Path(home) / "courses" / slug
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / "course.json").write_text(json.dumps({"schema": C.COURSE_SCHEMA, "slug": slug, "title": title,
                                                  "source_root": "(synthetisch)", "imported_at": "2026-11-01T09:00:00Z",
                                                  "files": [], "chapters": []}), encoding="utf-8")
    return slug


def _due_exports(tmp):
    """Throwaway collection: four Mastery cards (overdue, due, later, new) and one card of another deck."""
    col = Collection(str(Path(tmp) / "due-throwaway.anki2"))
    try:
        mastery, other = col.decks.id(DECK), col.decks.id("Privat")
        basic = col.models.by_name("Basic")
        cids = []
        for i, did in enumerate((mastery,) * 4 + (other,)):
            note = col.new_note(basic)
            note["Front"], note["Back"] = f"Frage {i}", "Antwort"
            col.add_note(note, did)
            cids.append(note.cards()[0].id)
        col.decks.select(mastery)
        col.sched.answerCard(col.sched.getCard(), 3)          # one review in the revlog
        today = col.sched.today
        for cid, (due, ivl) in zip(cids[:3], ((today - 3, 4), (today, 2), (today + 10, 12))):
            card = col.get_card(cid)
            card.type, card.queue, card.due, card.ivl = 2, 2, due, ivl
            col.update_card(card)
        card = col.get_card(cids[3])
        card.type, card.queue, card.due, card.ivl = 0, 0, 7, 0   # new: position, never a due instant
        col.update_card(card)
        out = {}
        for legacy in (True, False):
            path = Path(tmp) / f"due-{'legacy' if legacy else 'modern'}.apkg"
            col.export_anki_package(out_path=str(path), options=ExportAnkiPackageOptions(
                with_scheduling=True, with_media=False, legacy=legacy), limit=DeckIdLimit(mastery))
            out["legacy" if legacy else "modern"] = path
    finally:
        col.close()
    return out


class GoalsAndPreferences(unittest.TestCase):
    def test_course_goal_is_validated_stored_and_cleared(self):
        with tempfile.TemporaryDirectory(prefix="mastery-goal-") as tmp:
            home = Path(tmp) / "Mastery"
            slug = _course(home)
            self.assertIsNone(C.list_courses(home)[0]["goal"])
            s = C.set_goal(slug, {"exam_date": "2027-02-15", "exam_format": " 90 Minuten schriftlich ", "target": ""}, home)
            self.assertEqual({k: v for k, v in s["goal"].items() if k != "updated_at"},
                             {"exam_date": "2027-02-15", "exam_format": "90 Minuten schriftlich"})
            self.assertEqual(C.course_status(slug, home)["goal"]["exam_date"], "2027-02-15")
            for bad in ({"exam_date": "2027-02-30"}, {"exam_date": "15.02.2027"}, {"quota": 3}, {"target": "a\nb"},
                        {"target": "x" * 201}, {"exam_format": 90}, []):
                with self.assertRaises(MasteryError, msg=bad):
                    C.validate_goal(bad)
            self.assertIsNone(C.set_goal(slug, {}, home)["goal"])
            self.assertNotIn("goal", json.loads((home / "courses" / slug / "course.json").read_text(encoding="utf-8")))

    def test_home_preferences_are_part_of_the_validated_backup(self):
        ok = {"schema": "mastery-state-v1", "saved_at": "2026-11-30T10:00:00Z",
              "storage": {"em-home-v1": {"schema": 1, "mode": "exam", "theme": "dark", "focus": True, "updated_at": "2026-11-30T10:00:00Z"}}}
        validate_state(ok)
        for bad in ({"schema": 1, "mode": "turbo"}, {"schema": 2}, {"schema": 1, "focus": "ja"}, {"schema": 1, "daily_goal": 5},
                    {"schema": 1, "theme": "neon"}, []):
            with self.assertRaises(MasteryError, msg=bad):
                validate_state({**ok, "storage": {"em-home-v1": bad}})

    def test_time_neutral_wording_keeps_status_ids(self):
        policy = (REPO / "exam_mastery/learning/policy.py").read_text(encoding="utf-8")
        tutor = (REPO / "exam_mastery/templates/em_tutor.js").read_text(encoding="utf-8")
        home = (REPO / "exam_mastery/templates/mastery_home.js").read_text(encoding="utf-8")
        for text in (tutor, home):
            self.assertIn("INDEPENDENT_PASS: 'ohne Hilfe gelöst (noch kein späterer Nachweis)'", text)
            self.assertIn("RETAINED_ON_LATER_DAY: 'später erneut ohne Hilfe gelöst (≥ 20 h, andere Aufgabe)'", text)
        for text in (policy, tutor):
            self.assertNotIn("Heute richtig", text)
            self.assertNotIn("Können heute", text)
            self.assertNotIn("morgen oder später", text)
        from exam_mastery.learning import policy as P
        self.assertEqual(P.RETENTION_MIN_GAP_HOURS, 20)


@unittest.skipUnless(HAVE_ANKI, "anki not installed")
class AnkiDueInstants(unittest.TestCase):
    def test_due_counts_from_throwaway_exports(self):
        with tempfile.TemporaryDirectory(prefix="throwaway-anki-due-") as tmp:
            files = _due_exports(tmp)
            stats = {k: A.parse_export(p.read_bytes(), "Mastery.apkg") for k, p in files.items()}
        for kind, st in stats.items():
            self.assertEqual(st["label"], "Anki-Planungsdaten, kein Kompetenznachweis", kind)
            self.assertEqual(len(st["cards"]), 4, kind)
            self.assertEqual(sum(1 for c in st["cards"] if c["due_at"] is None), 1, kind)   # the new card
            self.assertEqual(A.due_counts(st), {"due": 1, "overdue": 1, "later": 1, "without_due": 1}, kind)
            self.assertIn("Stand des Exports", st["not_measured"])
        legacy = sorted(c["due_at"] for c in stats["legacy"]["cards"] if c["due_at"])
        modern = sorted(c["due_at"] for c in stats["modern"]["cards"] if c["due_at"])
        for a, b in zip(legacy, modern):   # day-based due instants agree across both container formats (±1 rollover day)
            gap = abs(datetime.fromisoformat(a.replace("Z", "+00:00")) - datetime.fromisoformat(b.replace("Z", "+00:00")))
            self.assertLessEqual(gap, timedelta(days=1))
        # the same snapshot is not "reset" by time passing: 30 days later everything with a due instant is overdue
        later = (datetime.now(timezone.utc) + timedelta(days=30)).timestamp()
        self.assertEqual(A.due_counts(stats["legacy"], later), {"due": 0, "overdue": 3, "later": 0, "without_due": 1})


@unittest.skipUnless(HAVE_BROWSER, "playwright not installed")
class ChapterAppLaterRule(unittest.TestCase):
    """em_app.js counts 'later' like policy.kc_status: unaided, a different item, >= 20 h elapsed (no calendar days)."""

    @classmethod
    def setUpClass(cls):
        from exam_mastery import learn_app
        from tests.test_b15_learn_app import book
        cls.tmp = tempfile.TemporaryDirectory()
        cls.index = learn_app.build(book(), Path(cls.tmp.name) / "artifacts" / "Lernumgebung", labs=[], materials=[], anki=None, chapter_id="ch-later")
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.tmp.cleanup()

    def later_shown(self, events):
        c = self.browser.new_context(offline=True)
        pg = c.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.index.as_uri() + "#/stand")
        pg.wait_for_selector('#app[data-ready="1"]')
        pg.evaluate("evs => localStorage.setItem('em-learn-v2', JSON.stringify({schema: 2, created: '2026-11-01T00:00:00Z', events: evs, prefs: {}}))",
                    [dict(e, chapter="ch-later", type="attempt", result="correct", mode="number") for e in events])
        pg.reload()
        pg.wait_for_selector('#app[data-ready="1"]')
        text = pg.inner_text("main")
        c.close()
        self.assertEqual(errs, [])
        return "später (≥ 20 h)" in text

    def test_elapsed_time_not_calendar_days(self):
        self.assertFalse(self.later_shown([{"t": "2026-11-26T23:59:00Z", "item": "a-01"}, {"t": "2026-11-27T00:01:00Z", "item": "e-01"}]))
        self.assertFalse(self.later_shown([{"t": "2026-11-20T09:00:00Z", "item": "a-01"}, {"t": "2026-11-27T09:00:00Z", "item": "a-01"}]))
        self.assertTrue(self.later_shown([{"t": "2026-11-26T09:00:00Z", "item": "a-01"}, {"t": "2026-11-27T06:00:00Z", "item": "e-01"}]))


@unittest.skipUnless(HAVE_BROWSER and HAVE_ANKI, "playwright and anki required")
class StudySpaceEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from exam_mastery.mastery import build
        from exam_mastery.mastery.server import start_in_thread
        cls.tmp = tempfile.TemporaryDirectory(prefix="mastery-lernraum-")
        cls.home = Path(cls.tmp.name) / "Mastery"
        build(cls.home, log=lambda *_: None)
        cls.slug = _course(cls.home)
        cls.anki = _due_exports(cls.tmp.name)
        cls.server, cls.base = start_in_thread(cls.home)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def open(self, browser, **ctx_args):
        ctx = browser.new_context(**ctx_args)
        pg = ctx.new_page()
        errors, external = [], []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("request", lambda r: external.append(r.url) if not r.url.startswith((self.base, "data:", "blob:")) else None)
        return ctx, pg, errors, external

    def seed(self, pg):
        """Ledger fixture plus two explorable attempts: free text (unverified) and a wrong numeric answer."""
        from ledger_fixtures import UNIT, storage
        st = storage()
        st["em-practice-v1"]["units"][UNIT["unit_id"]]["policy"] = [
            {"type": "attempt", "task": "task/dimensions", "t": "2026-11-27T15:00:00.000Z",
             "diagnosis": {"task_id": "task/dimensions", "result": "unverified", "error_category": None, "method": "open", "evidence": "UNVERIFIED"}},
            {"type": "attempt", "task": "task/backprop-numeric", "t": "2026-11-27T15:10:00.000Z",
             "diagnosis": {"task_id": "task/backprop-numeric", "result": "incorrect", "error_category": "unclassified", "method": "numeric", "evidence": "DETERMINISTIC"}}]
        pg.goto(self.base)
        pg.wait_for_selector('#app[data-ready="1"]')
        pg.evaluate("s => { for (const [k, v] of Object.entries(s)) localStorage.setItem(k, JSON.stringify(v)); }", st)
        pg.reload()
        pg.wait_for_selector('#app[data-ready="1"]')

    def test_goal_api(self):
        from test_mastery_v1_app import _get
        path = f"/api/courses/{self.slug}/goal"
        status, _, body = _get(self.base, path, method="POST", body=json.dumps({"goal": {"exam_date": "2099-13-01"}}).encode())
        self.assertEqual(status, 400, body)
        self.assertEqual(_get(self.base, path, method="POST", body=json.dumps({"exam_date": "2027-01-01"}).encode())[0], 400)
        self.assertEqual(_get(self.base, path, method="POST", body=b"{}", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(_get(self.base, "/api/courses/nicht-da/goal", method="POST", body=json.dumps({"goal": {}}).encode())[0], 400)
        status, _, body = _get(self.base, path, method="POST", body=json.dumps({"goal": {"exam_format": "mündlich, 20 Minuten"}}).encode())
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["goal"]["exam_format"], "mündlich, 20 Minuten")
        listed = json.loads(_get(self.base, "/api/courses")[2])["courses"]
        self.assertEqual(listed[0]["goal"]["exam_format"], "mündlich, 20 Minuten")
        self.assertEqual(_get(self.base, path, method="POST", body=json.dumps({"goal": {}}).encode())[0], 200)
        fonts = list((self.home / "assets" / "fonts").glob("*.woff2"))
        if fonts:   # fonts are local files (installed at build time), served with the font type
            status, ctype, data = _get(self.base, "/assets/fonts/" + fonts[0].name)
            self.assertEqual((status, ctype), (200, "font/woff2"))
        self.assertIn("@font-face" if fonts else "0 faces", (self.home / "assets" / "mastery_fonts.css").read_text(encoding="utf-8"))

    def test_study_space(self):
        exam = (datetime.now() + timedelta(days=40)).strftime("%Y-%m-%d")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                ctx, pg, errors, external = self.open(browser, viewport={"width": 1440, "height": 1000})
                self.seed(pg)
                self.assertEqual(pg.title(), "Lernraum – Mastery")
                self.assertEqual(pg.inner_text("#h-start"), "Lernraum")
                self.assertEqual(pg.inner_text('.m-nav a[href="#start"]'), "Lernraum")

                # (a) where the learner stopped: several open tasks, none solved without help.
                items = pg.evaluate("() => [...document.querySelectorAll('#continue li[data-item]')].map(l => [l.dataset.item, l.dataset.state])")
                self.assertGreaterEqual(len(items), 2, items)
                self.assertIn(("em-tutor-v1|mastery|ml/backprop-track|ml-core", "assisted"), [tuple(i) for i in items])
                self.assertIn(("em-practice-v1|" + UNIT_ID + "|task/dimensions", "unverified"), [tuple(i) for i in items])
                self.assertEqual(items[0], ["em-practice-v1|" + UNIT_ID + "|task/backprop-numeric", "partial"])   # newest first
                self.assertIn("#exercise-", pg.locator("#continue-link").get_attribute("href"))
                self.assertEqual(pg.locator('#gaps [data-category="unclassified"]').count(), 1)
                # (b) observed gaps with their observation; assisted backpropagation is one of them.
                gap = pg.locator('#gaps li[data-gap="ml/backpropagation"]').first
                self.assertEqual(gap.get_attribute("data-status"), "ASSISTED")
                self.assertIn("Beobachtung:", gap.inner_text())
                self.assertEqual(pg.locator('#gaps li[data-gap="prereq/sigmoid-derivative"]').count(), 0)   # retained, not a gap
                # (d) recommendation in the default mode with "Warum?" naming the mode; override always present.
                self.assertEqual(pg.get_attribute("#mode", "data-mode"), "adaptive")
                self.assertIn(pg.get_attribute("#next", "data-rule"), {"M1", "M2", "M3"})
                pg.click("#next-why summary")
                self.assertIn("Adaptiv", pg.inner_text("#next-why"))
                self.assertIn("Regel", pg.inner_text("#next-why"))
                pg.click("#override")
                self.assertEqual(pg.evaluate("document.activeElement.id"), "h-choose")
                n_tasks = pg.locator('#choose a[data-choose="task"]').count()
                self.assertEqual(n_tasks, sum(len(u["assessments"]) for u in json.loads((self.home / "library.json").read_text(encoding="utf-8"))["units"]))
                self.assertGreaterEqual(pg.locator('#choose a[data-choose="track"]').count(), 2)
                # (f) evidence present / missing per group, never a percentage; consumed content is not evidence.
                ev = pg.locator('#evidence [data-evidence-group="unit:attention"]')
                self.assertEqual(ev.locator('tr[data-level="delayed"]').get_attribute("data-count"), "1")
                self.assertEqual(ev.locator('tr[data-level="retrieval"]').get_attribute("data-count"), "")   # no Anki data yet
                self.assertEqual(ev.locator('tr[data-level="transfer"]').get_attribute("data-count"), "0")
                self.assertIn("fehlt", ev.locator('tr[data-level="transfer"]').inner_text())
                self.assertNotIn("fehlt", ev.locator('tr[data-level="consumed"]').inner_text())   # consumed content is never evidence
                self.assertEqual(pg.locator('#choose a[data-choose="motion"]').first.inner_text().startswith("http"), False)
                text = pg.inner_text("#start")
                self.assertNotIn("%", text)
                for word in ("Tagesziel", "Serie", "Streak", "heute", "Heute"):
                    self.assertNotIn(word, pg.inner_text(".m-space-grid"), word)

                # (e) goal: edited in #kurse, shown with days remaining, no quota.
                self.assertIn("Kein Prüfungstermin", pg.inner_text("#goals"))
                pg.goto(self.base + "#kurse")
                pg.wait_for_selector(f'[data-goal="{self.slug}"]')
                pg.fill(f"#goal-date-{self.slug}", exam)
                pg.fill(f"#goal-format-{self.slug}", "Klausur, 90 Minuten")
                pg.fill(f"#goal-target-{self.slug}", "Fallaufgaben selbstständig lösen")
                pg.click(f"#goal-save-{self.slug}")
                pg.wait_for_selector(f'#msg-goal-{self.slug}[data-state="done"]')
                pg.goto(self.base + "#start")
                goal = pg.locator(f'#goals [data-course-goal="{self.slug}"]')
                self.assertEqual(goal.get_attribute("data-days"), "40")
                self.assertIn("noch 40 Tage", goal.inner_text())
                self.assertIn("Klausur, 90 Minuten", goal.inner_text())
                self.assertIn("keine Tagesquote", pg.inner_text("#goals"))

                # Modes: free study pushes nothing; exam preparation names the rule family and the mode; persisted.
                pg.check('#mode input[value="free"]')
                self.assertEqual(pg.get_attribute("#next", "data-rule"), "F0")
                self.assertEqual(pg.locator("#next-link").count(), 0)
                self.assertEqual(pg.get_attribute("#start", "data-mode"), "free")
                self.assertTrue(pg.locator("#choose").is_visible())
                pg.check('#mode input[value="exam"]')
                self.assertRegex(pg.get_attribute("#next", "data-rule"), r"^P[123]$")
                pg.click("#next-why summary")
                self.assertIn("Prüfungsvorbereitung", pg.inner_text("#next-why"))
                self.assertEqual(json.loads(pg.evaluate("localStorage.getItem('em-home-v1')"))["mode"], "exam")
                pg.reload(); pg.wait_for_selector('#app[data-ready="1"]')
                self.assertTrue(pg.locator('#mode input[value="exam"]').is_checked())
                self.assertEqual(pg.get_attribute("#next", "data-mode"), "exam")

                # (c) Anki: consent-gated export, due data labelled as scheduling data, not competence.
                self.assertIn("Keine Anki-Planungsdaten", pg.inner_text("#anki-due"))
                pg.goto(self.base + "#lernstand")
                pg.check("#anki-consent")
                pg.set_input_files("#anki-file", str(self.anki["legacy"]))
                pg.wait_for_selector("#anki-stats-label")
                pg.goto(self.base + "#start")
                due = pg.locator("#anki-due")
                self.assertIn("Planungsdaten aus Anki, kein Kompetenznachweis", due.inner_text())
                self.assertEqual((due.get_attribute("data-due"), due.get_attribute("data-overdue")), ("1", "1"))
                self.assertEqual(pg.locator('#evidence [data-evidence-group="unit:attention"] tr[data-level="retrieval"]').get_attribute("data-count"), "1")

                # Backup carries the preferences (validated by the server).
                pg.goto(self.base + "#sicherung")
                pg.click("#backup-server")
                pg.wait_for_selector("#backup-status[data-saved]", state="attached")
                latest = json.loads((self.home / "state" / "latest.json").read_text(encoding="utf-8"))
                self.assertEqual(latest["storage"]["em-home-v1"]["mode"], "exam")
                ctx.close()
                self.assertEqual(errors, [])
                self.assertEqual(external, [])
            finally:
                browser.close()
        _get = __import__("test_mastery_v1_app")._get
        self.assertEqual(_get(self.base, f"/api/courses/{self.slug}/goal", method="POST", body=json.dumps({"goal": {}}).encode())[0], 200)

    def test_no_quota_no_reset_when_the_clock_moves(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                ctx, pg, errors, external = self.open(browser)
                start = datetime(2026, 11, 28, 22, 30, tzinfo=timezone.utc)
                ctx.clock.install(time=start)
                self.seed(pg)
                snap = lambda: pg.evaluate("""() => ({ items: [...document.querySelectorAll('#continue li[data-item]')].map(l => l.dataset.item + '#' + l.dataset.state),
                    gaps: [...document.querySelectorAll('#gaps li[data-gap]')].map(l => l.dataset.gap + '#' + l.dataset.status) })""")
                before = snap()
                self.assertTrue(before["items"])
                for later in (timedelta(hours=2), timedelta(days=1), timedelta(days=30)):   # past midnight, next day, weeks later
                    ctx.clock.set_system_time(start + later)
                    pg.reload()
                    pg.wait_for_selector('#app[data-ready="1"]')
                    self.assertEqual(snap(), before, later)
                ctx.close()
                self.assertEqual(errors, [])
                self.assertEqual(external, [])
            finally:
                browser.close()

    def test_focus_mode_theme_and_keyboard(self):
        shots = os.environ.get("MASTERY_SHOTS_DIR")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                ctx, pg, errors, external = self.open(browser, viewport={"width": 1440, "height": 1000})
                self.seed(pg)
                # skip link is the first tab stop and moves focus to the view's h1
                pg.keyboard.press("Tab")
                self.assertEqual(pg.evaluate("document.activeElement.id"), "skip-link")
                pg.keyboard.press("Enter")
                self.assertEqual(pg.evaluate("document.activeElement.id"), "h-start")
                # route change by keyboard: focus moves to the new h1, the document title follows
                pg.focus('.m-nav a[href="#lernstand"]')
                pg.keyboard.press("Enter")
                pg.wait_for_function("() => document.activeElement && document.activeElement.id === 'h-ls'")
                self.assertEqual(pg.title(), "Lernstand – Mastery")
                self.assertEqual(pg.get_attribute('.m-nav a[href="#lernstand"]', "aria-current"), "page")
                pg.go_back()
                pg.wait_for_function("() => document.activeElement && document.activeElement.id === 'h-start'")
                # mode radios are a keyboard group
                pg.focus('#mode input[value="adaptive"]')
                pg.keyboard.press("ArrowRight")
                self.assertEqual(pg.get_attribute("#start", "data-mode"), "free")
                pg.check('#mode input[value="adaptive"]')
                # theme toggle: auto -> light -> dark, persisted
                pg.click("#theme-toggle"); pg.click("#theme-toggle")
                self.assertEqual(pg.get_attribute("html", "data-theme"), "dark")
                pg.reload(); pg.wait_for_selector('#app[data-ready="1"]')
                self.assertEqual(pg.get_attribute("html", "data-theme"), "dark")
                self.assertNotEqual(pg.evaluate("getComputedStyle(document.body).backgroundColor"), "rgb(243, 244, 246)")
                if shots:
                    self.screenshots(pg, Path(shots))
                pg.click("#theme-toggle")
                self.assertIsNone(pg.get_attribute("html", "data-theme"))
                # focus mode hides navigation and secondary panels, keeps the work and the override
                pg.click("#focus-toggle")
                self.assertEqual(pg.get_attribute("#focus-toggle", "aria-pressed"), "true")
                self.assertFalse(pg.locator(".m-nav").is_visible())
                self.assertFalse(pg.locator(".m-side").is_visible())
                self.assertFalse(pg.locator(".m-library").is_visible())
                for sel in ("#next", "#continue", "#gaps", "#choose"):
                    self.assertTrue(pg.locator(sel).is_visible(), sel)
                pg.reload(); pg.wait_for_selector('#app[data-ready="1"]')
                self.assertEqual(pg.get_attribute("html", "data-focus"), "on")
                pg.click("#focus-toggle")
                self.assertTrue(pg.locator(".m-nav").is_visible())
                # phone width: no horizontal scrolling
                pg.set_viewport_size({"width": 390, "height": 844})
                self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
                ctx.close()
                self.assertEqual(errors, [])
                self.assertEqual(external, [])
            finally:
                browser.close()

    def screenshots(self, pg, out):
        out.mkdir(parents=True, exist_ok=True)
        payload = {"consent": True, "filename": "Mastery.apkg", "data_base64": base64.b64encode(self.anki["legacy"].read_bytes()).decode()}
        pg.evaluate("p => fetch('api/anki-stats', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(p)})", payload)
        exam = (datetime.now() + timedelta(days=40)).strftime("%Y-%m-%d")
        pg.evaluate("([s, d]) => fetch('api/courses/' + s + '/goal', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({goal: {exam_date: d, exam_format: 'Klausur, 90 Minuten', target: 'Fallaufgaben selbstständig lösen'}})})", [self.slug, exam])
        for theme in ("light", "dark"):
            pg.evaluate("t => { const p = JSON.parse(localStorage.getItem('em-home-v1') || '{\"schema\":1}'); p.theme = t; localStorage.setItem('em-home-v1', JSON.stringify(p)); }", theme)
            for width, height in ((1440, 1000), (390, 844)):
                pg.set_viewport_size({"width": width, "height": height})
                pg.goto(self.base + "#start")
                pg.reload(); pg.wait_for_selector('#app[data-ready="1"]')
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(out / f"lernraum-{theme}-{width}.png"))
                pg.screenshot(path=str(out / f"lernraum-{theme}-{width}-full.png"), full_page=True)
        pg.set_viewport_size({"width": 1440, "height": 1000})
        pg.evaluate("() => { const p = JSON.parse(localStorage.getItem('em-home-v1')); p.theme = 'dark'; localStorage.setItem('em-home-v1', JSON.stringify(p)); }")
        pg.evaluate("s => fetch('api/courses/' + s + '/goal', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({goal: {}})})", self.slug)
        pg.evaluate("() => fetch('api/anki-stats/forget', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})")
        pg.goto(self.base + "#start"); pg.reload(); pg.wait_for_selector('#app[data-ready="1"]')


if __name__ == "__main__":
    unittest.main()

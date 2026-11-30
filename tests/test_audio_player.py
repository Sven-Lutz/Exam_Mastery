"""Audio player in a real browser, served by the Mastery server: retrieval pauses stop playback, the answer stays
hidden until revealed, chapters come from WebVTT, playback position persists in em-audio-v1 (never evidence).
Set EM_AUDIO_SHOTS=<dir> to also write light/dark desktop and 390 px screenshots."""
import json
import os
from pathlib import Path

import pytest

from test_audio_modality import FakeBackend, load, make_course

try:
    from playwright.sync_api import sync_playwright
    HAVE_BROWSER = True
except ImportError:  # pragma: no cover
    HAVE_BROWSER = False

pytestmark = pytest.mark.skipif(not HAVE_BROWSER, reason="playwright not installed")
APP = "#audio-app"


def _player(home, backend):
    from exam_mastery.audio.chapter import chapter_audio
    report = chapter_audio("kurs", "kap-1", home, backend=backend)
    return report["url_path"]


def _guard(pg, base, errors, external):
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: external.append(r.url) if not r.url.startswith((base, "data:", "blob:")) else None)


def _seek_before_first_gate(pg, lead=0.6):
    gate = pg.evaluate("""() => { const ep = window.EM_AUDIO_DATA.episodes.find(e => e.slug === document.querySelector('#audio-app').dataset.loaded);
        const g = ep.segments.find(s => s.kind === 'pause' && s.stop); return {id: g.id, start: g.start, end: g.end}; }""")
    pg.eval_on_selector(".au-pos", "(e, t) => { e.value = String(t); e.dispatchEvent(new Event('input')); }",
                        max(0.0, gate["start"] - lead))
    return gate


def test_audio_player_pause_reveal_chapters_and_position(tmp_path):
    from exam_mastery.mastery import build, validate_state
    from exam_mastery.mastery.server import start_in_thread
    home = tmp_path / "Mastery"
    build(home, only="-no-unit-", log=lambda *_: None)
    unit = load()
    make_course(home, unit)
    path = _player(home, FakeBackend())
    server, base = start_in_thread(home)
    errors, external = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
            pg = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
            _guard(pg, base, errors, external)
            pg.goto(base + path)
            pg.wait_for_selector(APP + '[data-ready="1"]')
            pg.click('[role=tab][data-slug="recap"]')
            pg.wait_for_selector(APP + '[data-loaded="recap"]')
            # chapter list is read from the WebVTT track
            pg.wait_for_selector('.au-chapters[data-source="vtt"]')
            assert pg.locator(".au-chapters button").count() >= 2
            card = unit["cards"][0]
            answer_li = pg.locator('.au-seg[data-kind="answer"]').first
            assert answer_li.get_attribute("data-hidden") == "1"
            assert card["answer"] not in pg.inner_text(".au-transcript")       # never revealed before the pause

            gate = _seek_before_first_gate(pg)
            pg.click("[data-action=play]")
            pg.wait_for_selector(APP + "[data-gate]", timeout=15000)
            assert pg.get_attribute(APP, "data-gate") == gate["id"]
            assert pg.evaluate("document.querySelector('audio').paused") is True
            t0 = pg.evaluate("document.querySelector('audio').currentTime")
            pg.wait_for_timeout(1200)
            assert pg.evaluate("document.querySelector('audio').currentTime") == t0      # playback really stopped
            assert abs(t0 - gate["start"]) < 0.05
            assert pg.is_visible(".au-gate")
            assert card["front"] in pg.inner_text(".au-gate-q")
            assert card["answer"] not in pg.inner_text("body")
            assert pg.evaluate("document.activeElement.dataset.action") == "reveal"

            pg.click("[data-action=reveal]")
            assert answer_li.get_attribute("data-hidden") is None
            assert card["answer"] in answer_li.inner_text()
            pg.wait_for_function("() => !document.querySelector('audio').paused && "
                                 f"document.querySelector('audio').currentTime >= {gate['end'] - 0.05}")
            assert pg.is_hidden(".au-gate")

            # keyboard: space pauses (focus on the page, not on a button), J/L jump 10 s, N next chapter
            pg.focus(".au-h1")
            pg.keyboard.press("Space")
            pg.wait_for_function("() => document.querySelector('audio').paused")
            t1 = pg.evaluate("document.querySelector('audio').currentTime")
            duration = pg.evaluate("document.querySelector('audio').duration")
            pg.keyboard.press("j")
            assert pg.evaluate("document.querySelector('audio').currentTime") == pytest.approx(max(0, t1 - 10), abs=0.3)
            pg.keyboard.press("l")
            assert pg.evaluate("document.querySelector('audio').currentTime") == pytest.approx(
                min(duration, max(0, t1 - 10) + 10), abs=0.3)
            starts = [float(b) for b in pg.eval_on_selector_all(".au-ch", "bs => bs.map(b => b.dataset.start)")]
            pg.eval_on_selector(".au-pos", "e => { e.value = '0'; e.dispatchEvent(new Event('input')); }")
            pg.focus(".au-h1")
            pg.keyboard.press("n")
            now = pg.evaluate("document.querySelector('audio').currentTime")
            assert now == pytest.approx(starts[1], abs=0.3) and starts[1] > 0.5

            # position persists per episode, bound to the content hash; reload resumes there
            store = json.loads(pg.evaluate("localStorage.getItem('em-audio-v1')"))
            rec = store["episodes"][unit["unit_id"] + "/recap"]
            assert rec["position"] == pytest.approx(now, abs=0.2)
            assert rec["hash"] == json.loads((Path(home) / "courses/kurs/chapters/kap-1/build/Audio/recap.json")
                                             .read_text(encoding="utf-8"))["content_hash"]
            assert store["last"][unit["unit_id"]] == "recap"
            validate_state({"schema": "mastery-state-v1", "saved_at": "2026-11-30T10:00:00Z",
                            "storage": {"em-audio-v1": store}})
            pg.reload()
            pg.wait_for_selector(APP + '[data-loaded="recap"]')
            pg.wait_for_function(f"() => Math.abs(document.querySelector('audio').currentTime - {rec['position']}) < 0.3")
            assert "Fortgesetzt bei" in pg.inner_text(".au-status")
            # nothing learner-facing was written as evidence
            keys = pg.evaluate("Object.keys(localStorage)")
            assert keys == ["em-audio-v1"]
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    assert errors == [] and external == []


def test_audio_player_without_synthesis_uses_the_silent_clock_and_still_gates(tmp_path):
    from exam_mastery.mastery.server import start_in_thread
    home = tmp_path / "Mastery"
    unit = load()
    make_course(home, unit)
    path = _player(home, "none")
    server, base = start_in_thread(home)
    errors, external = [], []
    shots = os.environ.get("EM_AUDIO_SHOTS")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            for scheme in ("light", "dark"):
                for width, height in ((1280, 900), (390, 844)):
                    ctx = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme)
                    pg = ctx.new_page()
                    _guard(pg, base, errors, external)
                    pg.goto(base + path)
                    pg.wait_for_selector(APP + '[data-loaded="preview"]')
                    assert pg.locator("audio").count() == 0 and "ohne Audio" in pg.inner_text(".au-meta")
                    assert pg.evaluate("document.documentElement.scrollWidth") <= width
                    pg.click('[role=tab][data-slug="recap"]')
                    pg.wait_for_selector(APP + '[data-loaded="recap"]')
                    gate = _seek_before_first_gate(pg, lead=0.4)
                    pg.click("[data-action=play]")
                    pg.wait_for_selector(APP + "[data-gate]", timeout=8000)
                    assert pg.get_attribute(APP, "data-paused") == "1"
                    assert float(pg.get_attribute(APP, "data-time")) == pytest.approx(gate["start"], abs=0.05)
                    assert unit["cards"][0]["answer"] not in pg.inner_text("body")
                    assert pg.evaluate("document.documentElement.scrollWidth") <= width
                    if shots:
                        Path(shots).mkdir(parents=True, exist_ok=True)
                        pg.screenshot(path=str(Path(shots) / f"audio-{scheme}-{width}-gate.png"), full_page=False)
                        pg.click("[data-action=reveal]")
                        pg.wait_for_timeout(300)
                        pg.locator(".au-cols").scroll_into_view_if_needed()
                        pg.screenshot(path=str(Path(shots) / f"audio-{scheme}-{width}-full.png"), full_page=True)
                    ctx.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    assert errors == [] and external == []


def test_server_answers_byte_ranges_for_audio_only(tmp_path):
    import urllib.error
    import urllib.request
    from exam_mastery.mastery.server import start_in_thread
    home = tmp_path / "Mastery"
    make_course(home, load())
    _player(home, FakeBackend())
    data = (Path(home) / "courses/kurs/chapters/kap-1/build/Audio/recap.wav").read_bytes()
    server, base = start_in_thread(home)
    url = base + "courses/kurs/chapters/kap-1/build/Audio/"

    def fetch(name, rng=None):
        req = urllib.request.Request(url + name, headers={"Range": rng} if rng else {})
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, dict(r.headers), r.read()
    try:
        status, headers, body = fetch("recap.wav", "bytes=10-19")
        assert status == 206 and body == data[10:20] and headers["Content-Range"] == f"bytes 10-19/{len(data)}"
        status, headers, body = fetch("recap.wav", "bytes=-4")
        assert status == 206 and body == data[-4:]
        status, headers, body = fetch("recap.wav")
        assert status == 200 and body == data and headers["Accept-Ranges"] == "bytes"
        with pytest.raises(urllib.error.HTTPError) as err:
            fetch("recap.wav", f"bytes={len(data)}-")
        assert err.value.code == 416
        status, headers, body = fetch("recap.json", "bytes=0-3")       # non-media: whole file, as before
        assert status == 200 and "Accept-Ranges" not in headers
        with pytest.raises(urllib.error.HTTPError):
            fetch(".segment-cache/x.wav")
        with urllib.request.urlopen(base + "api/audio", timeout=5) as r:     # the home lists existing players only
            assert json.loads(r.read())["players"] == ["courses/kurs/chapters/kap-1/build/Audio/index.html"]
    finally:
        server.shutdown()
        server.server_close()

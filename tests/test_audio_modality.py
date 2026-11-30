"""Audio modality (docs/AUDIO.md): deterministic episodes, speakable math, cached synthesis, authored section, CLI."""
import copy
import json
import math
import struct
import sys
import wave
from pathlib import Path

import pytest

from exam_mastery.audio import (AudioError, TTSUnavailable, build_episodes, check_order, check_refs, publish,
                                speak_latex, speakable, Unspeakable)
from exam_mastery.audio import tts
from exam_mastery.learning.experience import validate

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ["experience_reference", "experience_misconception_reference", "experience_binomial_reference",
            "experience_finance_reference", "experience_attention_reference"]


def load(name="experience_misconception_reference"):
    return json.loads((ROOT / "fixtures" / (name + ".json")).read_text(encoding="utf-8"))


class FakeBackend(tts.Backend):
    """Writes a short 8 kHz sine WAV per segment; counts calls (no real speech, no network)."""
    name = "fake"
    produces_audio = True

    def __init__(self, voice="test", rate=None):
        super().__init__(voice=voice, rate=rate)
        self.calls = []

    def synthesize(self, text, out_wav):
        self.calls.append(text)
        n = int(8000 * min(2.0, 0.3 + 0.04 * len(text.split())))
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"".join(struct.pack("<h", int(4000 * math.sin(i * 0.3))) for i in range(n)))


# ------------------------------------------------------------------ builder

@pytest.mark.parametrize("name", FIXTURES)
def test_episodes_are_deterministic_and_never_answer_before_the_pause(name):
    unit = load(name)
    first, skipped = build_episodes(unit)
    again, _ = build_episodes(json.loads(json.dumps(unit)))
    assert [e["content_hash"] for e in first] == [e["content_hash"] for e in again]
    assert first == again
    assert {e["format"] for e in first} >= {"preview", "recap", "oral_exam"}
    assert "authored" in skipped
    for ep in first:
        assert check_order(ep) == [], ep["format"]
        assert check_refs(ep, unit) == [], ep["format"]
        assert ep["generator"]["model_calls"] == 0 and ep["evidence"]["competence_evidence"] is False
        ids = [s["id"] for s in ep["segments"]]
        assert len(ids) == len(set(ids)) and {c["first_segment"] for c in ep["chapters"]} <= set(ids)
        for i, seg in enumerate(ep["segments"]):
            assert seg["kind"] in ("narration", "question", "pause", "answer", "explanation", "exam_question", "rubric")
            assert seg["duration_hint"] > 0
            if seg["kind"] == "pause":
                assert seg["text"] == ""
            else:
                assert seg["text"] and not any(c in seg["text"] for c in "\\{}^_"), seg["text"]
            if seg["kind"] == "answer":
                previous = [s["kind"] for s in ep["segments"][:i]]
                last_q = max(j for j, k in enumerate(previous) if k in ("question", "exam_question"))
                assert "pause" in previous[last_q:], "answer revealed before the retrieval pause"
                assert ep["segments"][i - 1]["kind"] == "pause" and ep["segments"][i - 1]["stop"] is True


def test_recap_question_never_contains_its_answer_and_cards_are_referenced():
    unit = load("experience_attention_reference")
    (recap,), _ = build_episodes(unit, ["recap"])
    keys = {c["key"] for c in unit["cards"]}
    asked = [s for s in recap["segments"] if s["kind"] == "question"]
    assert {k for s in asked for k in s["refs"]["cards"]} == keys          # every card is asked exactly once
    assert len(asked) == len(keys)
    for seg in asked:
        card = next(c for c in unit["cards"] if c["key"] == seg["refs"]["cards"][0])
        assert card["answer"] not in seg["display_text"]
        assert seg["refs"]["sources"] and seg["refs"]["claims"] == sorted(card["claim_ids"])


def test_only_changed_content_changes_the_episode_hash():
    unit = load()
    before = {e["format"]: e["content_hash"] for e in build_episodes(unit)[0]}
    changed = copy.deepcopy(unit)
    changed["misconceptions"][0]["explanation"] += " Zusätzlich gilt die Invariante nach jedem Schritt."
    after = {e["format"]: e["content_hash"] for e in build_episodes(changed)[0]}
    assert after["misconceptions"] != before["misconceptions"]
    assert after["preview"] == before["preview"] and after["oral_exam"] == before["oral_exam"]


def test_design_basis_names_existing_principles_and_marks_audio_transfer_as_hypothesis():
    principles = json.loads((ROOT / "exam_mastery/knowledge/principles.json").read_text(encoding="utf-8"))
    known = {p["id"] for p in principles["principles"]}
    claims = {c["id"] for p in principles["principles"] for c in p.get("claims", [])}
    for ep in build_episodes(load())[0]:
        basis = ep["evidence"]["design_basis"]
        assert set(basis["principles"]) <= known and set(basis["claims"]) <= claims
        assert basis["audio_transfer"] == "DESIGN_HYPOTHESIS"


def test_formats_without_content_are_skipped_with_a_reason_and_unknown_formats_fail():
    episodes, skipped = build_episodes(load("experience_reference"), ["misconceptions", "authored"])
    assert episodes == [] and set(skipped) == {"misconceptions", "authored"}
    with pytest.raises(AudioError):
        build_episodes(load(), ["podcast"])
    broken = load()
    broken["claims"] = []
    with pytest.raises(AudioError):
        build_episodes(broken)


def test_oral_exam_uses_rubric_and_states_that_self_check_is_no_evidence():
    unit = load()
    (oral,), _ = build_episodes(unit, ["oral_exam"])
    rubric = [s for s in oral["segments"] if s["kind"] == "rubric"]
    assert len(rubric) == sum(len(t["rubric"]) for t in unit["assessments"] if t.get("role", "core") != "retest")
    pauses = [s for s in oral["segments"] if s["kind"] == "pause"]
    assert all(30 <= p["duration_hint"] <= 180 for p in pauses)
    assert "kein Kompetenznachweis" in oral["segments"][-1]["text"]


# ------------------------------------------------------------------ speakable math

@pytest.mark.parametrize("tex, spoken", [
    (r"\frac{a}{b}", "a durch b"),
    (r"x^2 + y^3", "x Quadrat plus y hoch 3"),
    (r"x^{n+1}", "x hoch Klammer auf n plus 1 Klammer zu"),
    (r"x_i", "x i"),
    (r"r_{t+1}", "r Index t plus 1"),
    (r"\alpha + \Sigma", "Alpha plus groß Sigma"),
    (r"\sum_{i=1}^{n} x_i", "die Summe für i von 1 bis n von x i"),
    (r"\prod_{i=1}^{n} p_i", "das Produkt für i von 1 bis n von p i"),
    (r"a \le b", "a kleiner oder gleich b"),
    (r"a \geq b", "a größer oder gleich b"),
    (r"a \neq b", "a ungleich b"),
    (r"p = 0.05", "p gleich 0,05"),
    (r"10\,\%", "10 Prozent"),
    (r"1000\,\text{€}", "1000 Euro"),
    (r"\sqrt{x}", "Wurzel aus x"),
    (r"\frac{\partial L}{\partial w}", "die partielle Ableitung von L nach w"),
    (r"QK^{\mathsf{T}}", "Q K transponiert"),
    (r"\lim_{n\to\infty} a_n", "der Limes für n gegen unendlich von a n"),
    (r"\log(x) + 1", "Logarithmus von x plus 1"),
    (r"\hat{\beta}", "Beta Dach"),
    (r"\frac{x+1}{2}", "Bruch mit Zähler x plus 1 und Nenner 2, Ende des Bruchs"),
])
def test_common_constructs_are_spoken_in_german(tex, spoken):
    assert speak_latex(tex) == spoken


@pytest.mark.parametrize("tex", [
    r"\int_0^1 f(x)\,dx", r"\begin{pmatrix}1 & 0\\ 0 & 1\end{pmatrix}", r"\mathfrak{g}", r"a \overset{!}{=} b",
    r"\frac{a}{", r"x^{", "x^2^3", r"\begin{cases}1\end{cases}", "a & b",
])
def test_unreliable_constructs_are_refused_not_mangled(tex):
    with pytest.raises(Unspeakable):
        speak_latex(tex)


def test_speakable_falls_back_to_the_textbook_section_and_uses_the_authors_alt_text():
    out = speakable(r"Es gilt \(\int_0^1 x\,dx = \tfrac12\)! Und \(x^2\).", section="2.3 Integrale")
    assert out.text == "Es gilt (Formel im Lehrbuch, Abschnitt 2.3 Integrale)! Und x Quadrat."
    assert len(out.fallbacks) == 1
    unit = {"mathematics": [{"id": "m.int", "tex": r"\int_0^1 x\,dx", "display": False,
                             "alt": "Integral von x über das Einheitsintervall"}]}
    out = speakable("Siehe [[math:m.int]].", unit=unit, section="2.3")
    assert out.text == "Siehe (Formel im Lehrbuch, Abschnitt 2.3: Integral von x über das Einheitsintervall)."
    assert speakable(r"\(\int x\)").text == "(Formel im Lehrbuch)"


def test_speakable_plain_text_markdown_unicode_and_currency():
    out = speakable("**Wichtig**: Kosten 5 € bei 10 % Zins; α₃ ≤ 1 und QKᵀ hat m×n Einträge. Siehe [Link](x.html).\n"
                    "```python\nprint(1)\n```", section="1.2")
    assert out.text == ("Wichtig: Kosten 5 Euro bei 10 Prozent Zins; Alpha 3 kleiner oder gleich 1 und QK transponiert "
                        "hat m mal n Einträge. Siehe Link. (Code im Lehrbuch, Abschnitt 1.2)")
    assert speakable("$5 Gebühr und 7 $ Rabatt").text == "5 Dollar Gebühr und 7 Dollar Rabatt"
    assert speakable(r"Die Formel $x_i^2$ gilt.").text == "Die Formel x i Quadrat gilt."


# ------------------------------------------------------------------ synthesis and incremental publishing

def test_cached_synthesis_second_run_synthesises_nothing_and_pauses_are_real_silence(tmp_path):
    unit = load()
    out = tmp_path / "build" / "Audio"
    fake = FakeBackend()
    first = publish(unit, out, backend=fake, cache_dir=tmp_path / "cache")
    texts = {s["text"] for e in build_episodes(unit)[0] for s in e["segments"] if s["text"]}
    assert first["synthesized_segments"] == len(fake.calls) == len(texts) > 0
    assert first["model_calls"] == 0 and first["competence_evidence"] is False
    second = publish(unit, out, backend=FakeBackend(), cache_dir=tmp_path / "cache")
    assert second["synthesized_segments"] == 0
    assert {e["status"] for e in second["episodes"]} == {"UNCHANGED", "SKIPPED"}
    # a changed card answer re-synthesises exactly that new text; the rest comes from the cache
    changed = copy.deepcopy(unit)
    changed["cards"][0]["answer"] = "Alle Indizes vor lo haben Werte kleiner als das Ziel; ab hi mindestens das Ziel."
    third_fake = FakeBackend()
    third = publish(changed, out, backend=third_fake, cache_dir=tmp_path / "cache")
    status = {e["format"]: e["status"] for e in third["episodes"]}
    assert status["recap"] == "BUILT" and status["misconceptions"] == "UNCHANGED"
    assert len(third_fake.calls) == 1 and third["reused_segments"] > 0
    # timeline matches the WAV and the retrieval pause is digital silence of the stated length
    rec = json.loads((out / "recap.json").read_text(encoding="utf-8"))
    with wave.open(str(out / rec["render"]["audio"]), "rb") as w:
        frames = w.readframes(w.getnframes())
        assert abs(w.getnframes() / w.getframerate() - rec["duration"]) < 0.01
    pause = next(s for s in rec["segments"] if s["kind"] == "pause")
    assert abs(pause["end"] - pause["start"] - pause["duration_hint"]) < 0.01
    a, b = int(pause["start"] * 8000) * 2, int(pause["end"] * 8000) * 2
    assert set(frames[a + 8:b - 8]) == {0}
    assert rec["render"]["timing"] == "measured"


def test_backend_none_writes_scripts_transcripts_vtt_and_player_without_audio(tmp_path):
    unit = load()
    out = tmp_path / "Audio"
    report = publish(unit, out)
    assert report["synthesized_segments"] == 0 and report["backend"] == "none"
    names = {p.name for p in out.iterdir()}
    assert {"index.html", "episodes.js", "em_audio.js", "em_audio.css", "em_tokens.css", "manifest.json",
            "recap.json", "recap.md", "recap.vtt"} <= names
    assert not any(n.endswith((".wav", ".m4a")) for n in names)
    vtt = (out / "recap.vtt").read_text(encoding="utf-8")
    assert vtt.startswith("WEBVTT\n") and "-->" in vtt
    md = (out / "misconceptions.md").read_text(encoding="utf-8")
    assert "Quellen" in md and "synthetic/reference" in md and "kein Kompetenznachweis" in md
    page = (out / "index.html").read_text(encoding="utf-8")
    assert "script-src 'self'" in page and "http" not in page.replace("http-equiv", "")
    data = (out / "episodes.js").read_text(encoding="utf-8")
    assert data.startswith("window.EM_AUDIO_DATA = ") and "</" not in data
    player = json.loads(data[len("window.EM_AUDIO_DATA = "):-2])
    assert player["storage_key"] == "em-audio-v1"
    assert [e["slug"] for e in player["episodes"]] == ["preview", "recap", "misconceptions", "oral_exam"]
    assert all(e["audio"] is None and e["timing"] == "estimated" for e in player["episodes"])
    # same input -> byte-identical outputs
    snapshot = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
    publish(unit, out)
    assert snapshot == {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}


def test_unavailable_backends_are_reported_and_nothing_is_faked(tmp_path, monkeypatch):
    monkeypatch.setattr(tts.shutil, "which", lambda name: None)
    monkeypatch.delenv("MASTERY_PIPER_BIN", raising=False)
    monkeypatch.delenv("MASTERY_PIPER_MODEL", raising=False)
    monkeypatch.delenv("MASTERY_TTS_COMMAND", raising=False)
    for name, options, needle in (("macos_say", None, "say"), ("piper", None, "piper"),
                                  ("command", None, "kein Programm"),
                                  ("command", {"command": "tts {text_file}"}, "{output}")):
        with pytest.raises(TTSUnavailable, match=needle):
            publish(load(), tmp_path / name / "Audio", backend=name, options=options)
        assert not (tmp_path / name).exists()
    with pytest.raises(AudioError):
        tts.get_backend("cloud")


def test_macos_say_and_afconvert_commands(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(tts.shutil, "which", lambda name: "/usr/bin/" + name)

    def run(cmd, stdin=None):
        calls.append(cmd)
        if cmd[0] == "say":
            out = Path(cmd[cmd.index("-o") + 1])
            assert Path(cmd[cmd.index("-f") + 1]).read_text(encoding="utf-8")
            FakeBackend().synthesize("x", out)
        else:
            Path(cmd[-1]).write_bytes(b"m4a")
    monkeypatch.setattr(tts, "_run", run)
    report = publish(load(), tmp_path / "Audio", formats=["misconceptions"], backend="macos_say", voice="Anna",
                     rate="170", cache_dir=tmp_path / "cache")
    say = [c for c in calls if c[0] == "say"]
    assert say and say[0][:5] == ["say", "-v", "Anna", "-r", "170"]
    assert "--file-format=WAVE" in say[0] and "--data-format=LEI16@22050" in say[0]
    conv = [c for c in calls if c[0] == "afconvert"]
    assert conv and conv[0][1:5] == ["-f", "m4af", "-d", "aac"]
    (ep,) = [e for e in report["episodes"] if e["status"] == "BUILT"]
    assert ep["audio"] == "misconceptions.m4a" and not (tmp_path / "Audio" / "misconceptions.wav").exists()


def test_generic_command_backend_runs_a_local_program(tmp_path):
    script = tmp_path / "tts_stub.py"
    script.write_text(
        "import sys, wave\n"
        "text = open(sys.argv[1], encoding='utf-8').read()\n"
        "with wave.open(sys.argv[2], 'wb') as w:\n"
        "    w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)\n"
        "    w.writeframes(b'\\x01\\x00' * (800 + 10 * len(text)))\n", encoding="utf-8")
    command = f'"{sys.executable}" "{script}" {{text_file}} {{output}}'
    report = publish(load(), tmp_path / "Audio", formats=["misconceptions"], backend="command",
                     options={"command": command}, cache_dir=tmp_path / "cache")
    (ep,) = [e for e in report["episodes"] if e["status"] == "BUILT"]
    assert ep["audio"] == "misconceptions.wav" and ep["synthesized"] == report["synthesized_segments"] > 0


# ------------------------------------------------------------------ authored section (schema extension)

def authored_unit():
    unit = load()
    unit["audio"] = {"episodes": [{
        "id": "audio/debate-boundary", "format": "debate", "title": "Streit um die linke Grenze",
        "speakers": [{"id": "a", "label": "Pro"}, {"id": "b", "label": "Contra"}],
        "segments": [
            {"kind": "narration", "speaker": "a", "text": "Jeder Treffer genügt.",
             "refs": {"claims": ["synthetic/search-correctness"]}},
            {"kind": "question", "speaker": "b", "text": "Welcher Index ist bei Duplikaten richtig?",
             "refs": {"claims": ["synthetic/search-correctness"], "assessments": ["task/prove"]}},
            {"kind": "pause", "seconds": 6, "prompt": "Ihre Entscheidung?"},
            {"kind": "answer", "speaker": "b", "text": "Der erste Index mit a[i] >= x.", "chapter": "Auflösung",
             "refs": {"claims": ["synthetic/search-correctness"], "teaching": ["teach/proof"]}}]}]}
    return unit


def test_authored_audio_section_is_validated_and_played_as_written():
    unit = authored_unit()
    assert validate(unit)["valid"], validate(unit)["errors"]
    episodes, skipped = build_episodes(unit, ["authored"])
    (ep,) = episodes
    assert "authored" not in skipped and ep["origin"] == "authored" and ep["format"] == "debate"
    assert ep["slug"] == "authored-audio-debate-boundary" and ep["episode_id"].endswith("/audio/debate-boundary")
    assert [s["kind"] for s in ep["segments"]] == ["narration", "question", "pause", "answer"]
    assert ep["segments"][0]["display_text"] == "Pro: Jeder Treffer genügt."
    assert [c["title"] for c in ep["chapters"]] == ["Streit um die linke Grenze", "Auflösung"]
    assert check_order(ep) == [] and check_refs(ep, unit) == []
    assert validate(load())["valid"]          # backward compatible: no audio section, nothing changes


@pytest.mark.parametrize("mutate, message", [
    (lambda e: e.update(format="podcast"), "format must be"),
    (lambda e: e["segments"].pop(2), "must follow a pause"),
    (lambda e: e["segments"][0]["refs"].update(claims=["nope"]), "unknown reference"),
    (lambda e: e["segments"][0].update(speaker="z"), "unknown speaker"),
    (lambda e: e["segments"][2].update(seconds=0), "pause needs seconds"),
    (lambda e: e["segments"][0].update(text=""), "text required"),
    (lambda e: e["segments"][0].update(kind="dialogue"), "kind must be"),
])
def test_invalid_authored_audio_is_rejected(mutate, message):
    unit = authored_unit()
    mutate(unit["audio"]["episodes"][0])
    errors = validate(unit)["errors"]
    assert any(message in e for e in errors), errors


# ------------------------------------------------------------------ storage, server, CLI

def test_em_audio_v1_is_backed_up_but_never_a_ledger_store():
    from exam_mastery.mastery import STORAGE_KEYS, MasteryError, validate_state
    from exam_mastery.mastery.ledger import STORES
    assert "em-audio-v1" in STORAGE_KEYS and "em-audio-v1" not in STORES
    ok = {"schema": "mastery-state-v1", "saved_at": "2026-11-30T10:00:00Z", "storage": {"em-audio-v1": {
        "schema": 1, "episodes": {"u/recap": {"hash": "ab" * 32, "position": 12.5, "updated": "2026-11-30T10:00:00Z"}},
        "last": {"u": "recap"}}}}
    assert validate_state(ok) is ok
    for bad in ({"schema": 2, "episodes": {}}, {"schema": 1, "episodes": {"x": {"hash": "a", "position": -1}}},
                {"schema": 1, "episodes": {"x": {"hash": "a", "position": 1, "events": []}}},
                {"schema": 1, "episodes": {}, "events": []}):
        with pytest.raises(MasteryError):
            validate_state({**ok, "storage": {"em-audio-v1": bad}})


def test_server_allows_only_the_audio_player_files():
    from exam_mastery.mastery.server import ALLOWED
    base = "/courses/kurs/chapters/kap-1/build/Audio/"
    for name in ("index.html", "episodes.js", "em_audio.js", "em_tokens.css", "recap.vtt", "recap.md", "recap.wav",
                 "oral_exam.m4a", "authored-audio-debate.json"):
        assert ALLOWED.fullmatch(base + name), name
    for name in (".segment-cache/ab/x.wav", "../unit.json", "x.py", "sub/index.html", ".hidden.js"):
        assert not ALLOWED.fullmatch(base + name), name


def make_course(home, unit):
    from exam_mastery.mastery.courses import COURSE_SCHEMA
    cdir = Path(home) / "courses" / "kurs"
    chdir = cdir / "chapters" / "kap-1"
    chdir.mkdir(parents=True)
    (cdir / "course.json").write_text(json.dumps({"schema": COURSE_SCHEMA, "slug": "kurs", "title": "Kurs",
                                                  "chapters": [{"id": "kap-1", "order": 1, "title": "Kapitel 1",
                                                                "unit_id": unit["unit_id"]}]}), encoding="utf-8")
    (chdir / "unit.json").write_text(json.dumps(unit, ensure_ascii=False), encoding="utf-8")
    return chdir


def test_cli_audio_writes_into_the_chapter_build_and_is_incremental(tmp_path, capsys, monkeypatch):
    from exam_mastery.mastery.__main__ import main
    home = tmp_path / "Mastery"
    chdir = make_course(home, load())
    assert main(["--home", str(home), "audio", "kurs", "kap-1"]) == 0
    out = capsys.readouterr().out
    assert "Player: http://127.0.0.1:8765/courses/kurs/chapters/kap-1/build/Audio/index.html" in out
    assert "kein Kompetenznachweis" in out and "Modellaufrufe 0" in out
    audio = chdir / "build" / "Audio"
    assert (audio / "index.html").is_file() and (audio / "recap.json").is_file()
    assert 'href="../../../../../../index.html"' in (audio / "index.html").read_text(encoding="utf-8")
    assert main(["--home", str(home), "audio", "kurs", "kap-1", "--format", "recap"]) == 0
    out = capsys.readouterr().out
    assert "recap: unverändert" in out and "preview" not in out
    monkeypatch.setattr(tts.shutil, "which", lambda name: None)
    assert main(["--home", str(home), "audio", "kurs", "kap-1", "--backend", "macos_say"]) == 2
    assert "Sprachausgabe nicht verfügbar" in capsys.readouterr().err
    assert main(["--home", str(home), "audio", "kurs", "fehlt"]) == 1

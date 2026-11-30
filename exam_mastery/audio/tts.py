"""Speech synthesis behind one small interface. No in-house synthesis, no network, no model calls.

Backends: `none` (script/transcript only, default), `macos_say` (offline macOS voices via `say`, optional AAC via
`afconvert`), `piper` (only with a configured local binary and voice model; check the voice model's licence before
distributing audio made with it), `command` (a generic local program). A backend that is not available on this machine
raises `TTSUnavailable` with the reason; nothing is ever faked.

Each spoken segment is synthesised once into a WAV file in a content-addressed cache keyed by
hash(text, voice, backend, rate); the episode file is the concatenation with real silence for pauses.
"""
from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from .episodes import AudioError

CACHE_VERSION = 1
GAP_SECONDS = 0.35          # breath between two spoken segments
TIMEOUT = 300


class TTSUnavailable(AudioError):
    pass


def _run(cmd, *, stdin=None):
    try:
        done = subprocess.run(cmd, input=stdin, capture_output=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AudioError(f"Sprachausgabe fehlgeschlagen ({Path(cmd[0]).name}): {exc}") from exc
    if done.returncode != 0:
        detail = (done.stderr or b"").decode("utf-8", "replace").strip()[:300]
        raise AudioError(f"Sprachausgabe fehlgeschlagen ({Path(cmd[0]).name}, Code {done.returncode}): {detail}")
    return done


class Backend:
    name = "none"
    produces_audio = False

    def __init__(self, voice=None, rate=None, options=None):
        self.voice, self.rate, self.options = voice, rate, dict(options or {})

    def check(self):
        """Raise TTSUnavailable when this backend cannot run here."""

    def identity(self):
        return self.name

    def synthesize(self, text, out_wav):   # pragma: no cover - interface
        raise TTSUnavailable("Backend 'none' erzeugt kein Audio (nur Skript und Transkript).")


class NoneBackend(Backend):
    pass


class MacSayBackend(Backend):
    """`say -v <voice> -r <words/min> --file-format=WAVE --data-format=LEI16@22050 -o out.wav -f text.txt`."""
    name = "macos_say"
    produces_audio = True

    def check(self):
        if not shutil.which("say"):
            raise TTSUnavailable("macos_say: Programm 'say' nicht gefunden (nur unter macOS verfügbar).")

    def identity(self):
        return "macos_say:LEI16@22050"

    def synthesize(self, text, out_wav):
        with tempfile.TemporaryDirectory(prefix="em-say-") as tmp:
            src = Path(tmp) / "text.txt"
            src.write_text(text, encoding="utf-8")
            cmd = ["say", *(["-v", str(self.voice)] if self.voice else []),
                   *(["-r", str(self.rate)] if self.rate else []),
                   "--file-format=WAVE", "--data-format=LEI16@22050", "-o", str(out_wav), "-f", str(src)]
            _run(cmd)


class PiperBackend(Backend):
    """Local piper: `piper --model <voice.onnx> --output_file out.wav [--length_scale <rate>]`, text on stdin."""
    name = "piper"
    produces_audio = True

    def _binary(self):
        return self.options.get("piper_binary") or os.environ.get("MASTERY_PIPER_BIN") or shutil.which("piper")

    def _model(self):
        return self.voice or self.options.get("piper_model") or os.environ.get("MASTERY_PIPER_MODEL")

    def check(self):
        binary, model = self._binary(), self._model()
        if not binary or not (Path(binary).is_file() or shutil.which(binary)):
            raise TTSUnavailable("piper: kein lokales piper-Programm konfiguriert (--piper-binary oder "
                                 "MASTERY_PIPER_BIN).")
        if not model or not Path(model).is_file():
            raise TTSUnavailable("piper: kein Stimmenmodell gefunden (--voice <modell.onnx> oder MASTERY_PIPER_MODEL). "
                                 "Lizenz des Stimmenmodells vor der Weitergabe von Audio prüfen.")

    def identity(self):
        model = Path(self._model() or "")
        digest = hashlib.sha256(model.read_bytes()).hexdigest()[:16] if model.is_file() else "missing"
        return f"piper:{model.name}:{digest}"

    def synthesize(self, text, out_wav):
        cmd = [self._binary(), "--model", str(self._model()), "--output_file", str(out_wav),
               *(["--length_scale", str(self.rate)] if self.rate else [])]
        _run(cmd, stdin=text.encode("utf-8"))


class CommandBackend(Backend):
    """Generic local program. Template placeholders: {text_file} (UTF-8 text), {output} (WAV to write), {voice}, {rate}.
    Example: --tts-command "espeak-ng -v de -w {output} -f {text_file}". Runs without a shell."""
    name = "command"
    produces_audio = True

    def _argv(self):
        template = self.options.get("command") or os.environ.get("MASTERY_TTS_COMMAND")
        if not template:
            raise TTSUnavailable("command: kein Programm angegeben (--tts-command oder MASTERY_TTS_COMMAND).")
        argv = shlex.split(template)
        if "{output}" not in template or "{text_file}" not in template:
            raise TTSUnavailable("command: Vorlage braucht {text_file} und {output}.")
        return argv

    def check(self):
        argv = self._argv()
        if not (shutil.which(argv[0]) or Path(argv[0]).is_file()):
            raise TTSUnavailable(f"command: Programm '{argv[0]}' nicht gefunden.")

    def identity(self):
        return "command:" + " ".join(self._argv())

    def synthesize(self, text, out_wav):
        with tempfile.TemporaryDirectory(prefix="em-tts-") as tmp:
            src = Path(tmp) / "text.txt"
            src.write_text(text, encoding="utf-8")
            values = {"text_file": str(src), "output": str(out_wav), "voice": str(self.voice or ""),
                      "rate": str(self.rate or "")}
            _run([part.format(**values) for part in self._argv()])


BACKENDS = {"none": NoneBackend, "macos_say": MacSayBackend, "piper": PiperBackend, "command": CommandBackend}


def get_backend(name="none", voice=None, rate=None, options=None):
    if isinstance(name, Backend):
        return name
    if name not in BACKENDS:
        raise AudioError("Unbekanntes Sprachausgabe-Backend: " + str(name) + " (" + ", ".join(BACKENDS) + ")")
    return BACKENDS[name](voice=voice, rate=rate, options=options)


def cache_key(backend, text):
    return hashlib.sha256(json.dumps([CACHE_VERSION, backend.identity(), backend.voice, backend.rate, text],
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def _wav_params(path):
    try:
        with wave.open(str(path), "rb") as w:
            return (w.getnchannels(), w.getsampwidth(), w.getframerate()), w.getnframes()
    except (wave.Error, EOFError, OSError) as exc:
        raise AudioError(f"Sprachausgabe lieferte kein lesbares WAV ({Path(path).name}): {exc}") from exc


def synthesize_segments(backend, texts, cache_dir):
    """{text: cached wav path}; returns (paths, synthesized_count, reused_count)."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    paths, made, reused = {}, 0, 0
    for text in texts:
        if text in paths:
            continue
        key = cache_key(backend, text)
        target = cache / key[:2] / (key + ".wav")
        if target.is_file():
            _wav_params(target)
            paths[text] = target
            reused += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".seg-", suffix=".wav", dir=target.parent)
        os.close(fd)
        try:
            backend.synthesize(text, Path(tmp))
            _wav_params(tmp)
            os.replace(tmp, target)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        paths[text] = target
        made += 1
    return paths, made, reused


def assemble(episode, paths, out_wav):
    """Concatenate segment WAVs with real silence for pauses and short gaps. Returns per-segment (start, end)."""
    params = None
    timeline = []
    fd, tmp = tempfile.mkstemp(prefix=".episode-", suffix=".wav", dir=Path(out_wav).parent)
    os.close(fd)
    try:
        with wave.open(tmp, "wb") as out:
            frames_done = 0

            def silence(seconds):
                nonlocal frames_done
                n = int(round(seconds * params[2]))
                fill = (b"\x80" if params[1] == 1 else b"\x00") * params[1] * params[0]
                out.writeframes(fill * n)
                frames_done += n

            spoken = [p for s in episode["segments"] if s["text"] for p in [paths[s["text"]]]]
            if not spoken:
                raise AudioError("Episode ohne gesprochenen Text")
            params, _ = _wav_params(spoken[0])
            out.setnchannels(params[0])
            out.setsampwidth(params[1])
            out.setframerate(params[2])
            for seg in episode["segments"]:
                start = frames_done / params[2]
                if seg["kind"] == "pause" or not seg["text"]:
                    silence(seg["duration_hint"])
                else:
                    with wave.open(str(paths[seg["text"]]), "rb") as w:
                        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != params:
                            raise AudioError("Segmente mit unterschiedlichem Audioformat; Stimme/Backend einheitlich "
                                             "wählen.")
                        data = w.readframes(w.getnframes())
                        out.writeframes(data)
                        frames_done += w.getnframes()
                    silence(GAP_SECONDS)
                timeline.append((round(start, 3), round(frames_done / params[2], 3)))
        os.replace(tmp, out_wav)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return timeline


def to_m4a(wav, m4a):
    """AAC in an MPEG-4 container via macOS `afconvert`, when present. Returns True when written."""
    if not shutil.which("afconvert"):
        return False
    fd, tmp = tempfile.mkstemp(prefix=".episode-", suffix=".m4a", dir=Path(m4a).parent)
    os.close(fd)
    try:
        _run(["afconvert", "-f", "m4af", "-d", "aac", str(wav), tmp])
        os.replace(tmp, m4a)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return True

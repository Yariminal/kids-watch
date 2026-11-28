"""Speech-to-text for the reading game.

Omarchy's default dictation app is Superwhisper. Use that when it is the
configured dictation backend. Whisper remains a fallback where it is installed.
"""

import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

_BUSY_PHASES = {"recording", "transcribing", "warming"}


def omarchy_dictation() -> str:
    """The dictation backend chosen in Omarchy, or empty when none is set."""
    try:
        result = subprocess.run(
            ["omarchy-default-dictation"],
            timeout=3, check=False, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    return (result.stdout or "").strip()


def find_transcriber() -> dict:
    """Return {name, command} for the dictation app to use, or an empty name."""
    backend = omarchy_dictation()
    superwhisper = shutil.which("superwhisper")
    if superwhisper and backend == "superwhisper":
        return {"name": "superwhisper", "command": superwhisper}

    whisper = shutil.which("whisper")
    if whisper:
        return {"name": "whisper", "command": whisper}
    for name in ("whisper-cli", "whisper-cpp"):
        path = shutil.which(name)
        if path:
            return {"name": name, "command": path}
    try:
        import importlib.util
        if importlib.util.find_spec("whisper") is not None:
            return {"name": "whisper-module", "command": "python3"}
    except (ImportError, ValueError):
        pass
    if superwhisper:
        return {"name": "superwhisper", "command": superwhisper}
    return {"name": "", "command": ""}


def record_audio(dest: Path, seconds: float = 10.0) -> Path:
    """Record from the default mic into a 16 kHz mono wav. Raises OSError on failure."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    seconds = max(2.0, min(30.0, float(seconds)))
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise OSError("ffmpeg is not installed")

    attempts = [
        [ffmpeg, "-y", "-f", "pulse", "-i", "default",
         "-t", str(seconds), "-ac", "1", "-ar", "16000", str(dest)],
        [ffmpeg, "-y", "-f", "alsa", "-i", "default",
         "-t", str(seconds), "-ac", "1", "-ar", "16000", str(dest)],
    ]
    pw = shutil.which("pw-record")
    if pw:
        attempts.insert(0, [pw, "--rate", "16000", "--channels", "1",
                            f"--duration={int(seconds)}", str(dest)])

    errors = []
    for cmd in attempts:
        try:
            result = subprocess.run(
                cmd, timeout=seconds + 15, check=False,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
            continue
        if result.returncode == 0 and dest.is_file() and dest.stat().st_size > 44:
            return dest
        errors.append((result.stderr or "")[-200:])
    raise OSError("Could not record from the microphone")


def transcribe_file(wav_path: Path, work_dir: Path | None = None) -> str:
    """Transcribe a wav. Empty string when no words were heard."""
    info = find_transcriber()
    if not info["name"]:
        raise OSError(
            "Superwhisper is not available. It is the dictation app Omarchy uses."
        )
    wav_path = Path(wav_path)
    if not wav_path.is_file():
        raise OSError("Recording missing")
    if info["name"] == "superwhisper":
        return _transcribe_superwhisper(info["command"], wav_path)

    out_dir = Path(work_dir or tempfile.mkdtemp(prefix="kids-watch-stt-"))
    out_dir.mkdir(parents=True, exist_ok=True)

    if info["name"] == "whisper":
        cmd = [
            info["command"], str(wav_path),
            "--model", "base.en", "--language", "en",
            "--output_format", "txt", "--output_dir", str(out_dir),
            "--fp16", "False",
        ]
        subprocess.run(cmd, timeout=180, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        txt = out_dir / (wav_path.stem + ".txt")
        if txt.is_file():
            return txt.read_text(errors="replace").strip()
        return ""

    if info["name"] == "whisper-module":
        script = (
            "import whisper, sys\n"
            "model = whisper.load_model('base.en')\n"
            "print(model.transcribe(sys.argv[1], language='en', fp16=False)['text'])\n"
        )
        result = subprocess.run(
            [info["command"], "-c", script, str(wav_path)],
            timeout=180, check=False, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        return (result.stdout or "").strip()

    cmd = [info["command"], "-m", _guess_whisper_cpp_model(), "-f", str(wav_path),
           "-l", "en", "-otxt", "-of", str(out_dir / "out")]
    result = subprocess.run(
        cmd, timeout=180, check=False, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    txt = out_dir / "out.txt"
    if txt.is_file():
        return txt.read_text(errors="replace").strip()
    return (result.stdout or "").strip()


def transcript_from_superwhisper(started: dict, status: dict):
    """The text for this file, None while Superwhisper is still working.

    A missing session or a still-busy phase is None. Silence is an empty
    string. A warning other than no-speech raises OSError.
    """
    if not isinstance(started, dict) or not started.get("ok"):
        message = ""
        if isinstance(started, dict):
            message = str(started.get("error") or started.get("message") or "")
        raise OSError(message or "Superwhisper could not start")
    if isinstance(started.get("text"), str) and started.get("text").strip():
        return started["text"].strip()
    session_id = started.get("session_id")
    phase = str((status or {}).get("phase") or "")
    last = (status or {}).get("last")
    if not isinstance(last, dict):
        last = status if isinstance(status, dict) and "text" in status else {}
    if session_id is not None and last.get("session_id") not in (None, session_id):
        return None
    if session_id is not None and last.get("session_id") != session_id:
        return None
    text = str(last.get("text") or "").strip()
    warning = str(last.get("warning") or "").strip()
    if text:
        return text
    if phase in _BUSY_PHASES or not last:
        return None
    if warning and "no speech" not in warning.lower():
        raise OSError(warning)
    return ""


def _transcribe_superwhisper(command: str, wav_path: Path) -> str:
    """Send a wav to Superwhisper and wait for that session's text.

    --insert is left off so the result is not pasted into the focused window.
    """
    result = subprocess.run(
        [command, "transcribe", str(wav_path)],
        timeout=30, check=False, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise OSError(detail or "Superwhisper could not transcribe that recording")
    started = _json_object(result.stdout)
    deadline = time.monotonic() + 90
    while True:
        status = _superwhisper_status(command)
        text = transcript_from_superwhisper(started, status)
        if text is not None:
            return text
        if time.monotonic() >= deadline:
            raise OSError("Superwhisper took too long")
        time.sleep(0.4)


def _superwhisper_status(command: str) -> dict:
    result = subprocess.run(
        [command, "status"],
        timeout=10, check=False, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    if result.returncode != 0:
        return {}
    try:
        return _json_object(result.stdout)
    except OSError:
        return {}


def _json_object(text: str) -> dict:
    for line in reversed(str(text or "").splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise OSError("Superwhisper did not answer")


def _guess_whisper_cpp_model() -> str:
    home = Path.home()
    candidates = [
        home / ".local" / "share" / "kids-watch" / "models" / "ggml-base.en.bin",
        home / ".local" / "share" / "whisper" / "ggml-base.en.bin",
        Path("/usr/share/whisper-cpp/ggml-base.en.bin"),
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return "ggml-base.en.bin"

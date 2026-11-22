"""Speech-to-text helpers. Prefer Whisper when installed; degrade clearly if not."""

import shutil
import subprocess
import tempfile
from pathlib import Path


def find_transcriber() -> dict:
    """Return {name, command} for the best available local STT, or empty name."""
    # OpenAI whisper CLI (pip install openai-whisper)
    whisper = shutil.which("whisper")
    if whisper:
        return {"name": "whisper", "command": whisper}
    # whisper.cpp style binaries
    for name in ("whisper-cli", "whisper-cpp", "main"):
        path = shutil.which(name)
        if path and name != "main":
            return {"name": name, "command": path}
        # only accept "main" if it looks like whisper.cpp (rare on PATH)
    # Python module available even without a console script
    try:
        import importlib.util
        if importlib.util.find_spec("whisper") is not None:
            return {"name": "whisper-module", "command": "python3"}
    except (ImportError, ValueError):
        pass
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
    """Transcribe a wav with the best available Whisper. Empty string if none."""
    info = find_transcriber()
    if not info["name"]:
        raise OSError(
            "No speech-to-text found. Install openai-whisper or whisper.cpp "
            "(whisper / whisper-cli on PATH)."
        )
    wav_path = Path(wav_path)
    if not wav_path.is_file():
        raise OSError("Recording missing")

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

    # whisper.cpp family: print text to stdout or write adjacent txt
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

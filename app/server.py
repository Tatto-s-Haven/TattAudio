"""FastAPI orchestrator for Hybrid TTS Studio (CPU + GPU Split)."""

from __future__ import annotations

import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.audio_utils import save_wav, stitch_segments
from app.config import DOCS_DIR, KOKORO_MODEL_PATH, KOKORO_VOICES_PATH, OUTPUTS_DIR, get_system_stats
from app.engines.kokoro_cpu import kokoro_engine
from app.engines.llm_brain import check_ollama_available, generate_hybrid_script
from app.engines.qwen_gpu import qwen_gpu_engine
from app.engines.whisper_cpu import whisper_engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Pre-load Kokoro into RAM at startup if already downloaded so first request is instant.
    if KOKORO_MODEL_PATH.exists() and KOKORO_VOICES_PATH.exists():
        kokoro_engine.load()
    yield


app = FastAPI(title="Hybrid TTS Studio", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")


class FastTtsRequest(BaseModel):
    text: str
    voice: str = "af_sarah"
    speed: float = 1.0
    lang: str = "en-us"


class ScriptRequest(BaseModel):
    topic: str
    model: str | None = None


def _parse_hybrid_lines(script: str) -> list[tuple[str, str]]:
    """Parse [NARRATOR] and [CLONE] tagged lines; untagged lines default to NARRATOR."""
    parsed: list[tuple[str, str]] = []
    for raw in script.splitlines():
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if upper.startswith("[CLONE]"):
            content = line[len("[CLONE]") :].strip()
            if content:
                parsed.append(("CLONE", content))
        elif upper.startswith("[NARRATOR]"):
            content = line[len("[NARRATOR]") :].strip()
            if content:
                parsed.append(("NARRATOR", content))
        else:
            parsed.append(("NARRATOR", line))
    return parsed


@app.get("/")
def index() -> FileResponse:
    return FileResponse(str(DOCS_DIR / "index.html"))


@app.get("/api/status")
async def status() -> JSONResponse:
    stats = get_system_stats()
    ollama_up = await check_ollama_available()
    return JSONResponse(
        {
            "hardware": stats,
            "engines": {
                "kokoro_cpu": {"loaded": kokoro_engine.is_loaded, "device": "CPU"},
                "whisper_cpu": {"loaded": whisper_engine.is_loaded, "device": "CPU (int8)"},
                "qwen_gpu": {
                    "installed": qwen_gpu_engine.is_installed(),
                    "loaded": qwen_gpu_engine.is_loaded,
                    "device": "RTX 3070 Ti GPU",
                },
                "ollama_llm": {"reachable": ollama_up},
            },
        }
    )


@app.get("/api/voices")
def list_voices() -> JSONResponse:
    try:
        voices = kokoro_engine.get_voices()
        return JSONResponse({"voices": voices})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/tts/fast")
def tts_fast(req: FastTtsRequest) -> JSONResponse:
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty.")
    t0 = time.perf_counter()
    samples, sr = kokoro_engine.synthesize(
        text=req.text,
        voice=req.voice,
        speed=req.speed,
        lang=req.lang,
    )
    out_path = save_wav(samples, sr, prefix="kokoro_cpu")
    elapsed = round(time.perf_counter() - t0, 2)
    duration = round(len(samples) / sr, 2)
    return JSONResponse(
        {
            "audio_url": f"/outputs/{out_path.name}",
            "engine": "Kokoro-82M (CPU)",
            "elapsed_sec": elapsed,
            "audio_duration_sec": duration,
        }
    )


@app.post("/api/tts/clone")
async def tts_clone(
    text: str = Form(...),
    language: str = Form("English"),
    ref_text: str = Form(""),
    unload_after: bool = Form(False),
    ref_audio: UploadFile = File(...),
) -> JSONResponse:
    if not text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty.")
    if not qwen_gpu_engine.is_installed():
        raise HTTPException(
            status_code=400,
            detail="GPU engine (qwen-tts + CUDA PyTorch) is not installed. Run setup.ps1 -WithGpu.",
        )

    suffix = Path(ref_audio.filename or "ref.wav").suffix or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await ref_audio.read())
        tmp_path = tmp.name

    try:
        t0 = time.perf_counter()
        transcript = ref_text.strip()
        if not transcript:
            transcript = whisper_engine.transcribe(tmp_path)
            if not transcript:
                raise HTTPException(
                    status_code=400,
                    detail="Could not auto-transcribe reference audio. Please provide Reference Transcript.",
                )

        samples, sr = qwen_gpu_engine.clone_synthesize(
            text=text,
            ref_audio_path=tmp_path,
            ref_text=transcript,
            language=language,
        )
        out_path = save_wav(samples, sr, prefix="qwen_gpu")
        elapsed = round(time.perf_counter() - t0, 2)
        duration = round(len(samples) / sr, 2)
        return JSONResponse(
            {
                "audio_url": f"/outputs/{out_path.name}",
                "engine": "Qwen3-TTS (GPU) + Whisper (CPU)",
                "detected_ref_text": transcript,
                "elapsed_sec": elapsed,
                "audio_duration_sec": duration,
            }
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)
        if unload_after:
            qwen_gpu_engine.unload()


@app.post("/api/tts/hybrid")
async def tts_hybrid(
    script: str = Form(...),
    narrator_voice: str = Form("af_sarah"),
    narrator_speed: float = Form(1.0),
    pause_sec: float = Form(0.35),
    language: str = Form("English"),
    ref_text: str = Form(""),
    unload_gpu_after: bool = Form(True),
    ref_audio: UploadFile | None = File(None),
) -> JSONResponse:
    lines = _parse_hybrid_lines(script)
    if not lines:
        raise HTTPException(status_code=400, detail="Script is empty.")

    needs_clone = any(tag == "CLONE" for tag, _ in lines)
    if needs_clone and not qwen_gpu_engine.is_installed():
        raise HTTPException(
            status_code=400,
            detail="Script contains [CLONE] lines, but Qwen3-TTS GPU is not installed. Run setup.ps1 -WithGpu.",
        )
    if needs_clone and ref_audio is None:
        raise HTTPException(
            status_code=400,
            detail="Script contains [CLONE] lines, so a reference audio file is required.",
        )

    tmp_path: str | None = None
    try:
        t0 = time.perf_counter()
        transcript = ref_text.strip()
        if needs_clone and ref_audio is not None:
            suffix = Path(ref_audio.filename or "ref.wav").suffix or ".wav"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(await ref_audio.read())
                tmp_path = tmp.name
            if not transcript:
                transcript = whisper_engine.transcribe(tmp_path)

        segments = []
        breakdown = []
        for tag, content in lines:
            line_t0 = time.perf_counter()
            if tag == "NARRATOR":
                audio, sr = kokoro_engine.synthesize(
                    content, voice=narrator_voice, speed=narrator_speed
                )
                engine_label = "Kokoro-82M (CPU)"
            else:
                assert tmp_path is not None
                audio, sr = qwen_gpu_engine.clone_synthesize(
                    text=content,
                    ref_audio_path=tmp_path,
                    ref_text=transcript,
                    language=language,
                )
                engine_label = "Qwen3-TTS (GPU)"
            segments.append((audio, sr))
            breakdown.append(
                {
                    "tag": tag,
                    "engine": engine_label,
                    "text": content,
                    "sec": round(time.perf_counter() - line_t0, 2),
                }
            )

        stitched, out_sr = stitch_segments(segments, target_sr=24000, pause_sec=pause_sec)
        out_path = save_wav(stitched, out_sr, prefix="hybrid_sync")
        total_elapsed = round(time.perf_counter() - t0, 2)
        duration = round(len(stitched) / out_sr, 2)
        return JSONResponse(
            {
                "audio_url": f"/outputs/{out_path.name}",
                "elapsed_sec": total_elapsed,
                "audio_duration_sec": duration,
                "segments": breakdown,
            }
        )
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)
        if unload_gpu_after:
            qwen_gpu_engine.unload()


@app.post("/api/llm/script")
async def llm_script(req: ScriptRequest) -> JSONResponse:
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="Topic cannot be empty.")
    try:
        script = await generate_hybrid_script(req.topic, model=req.model)
        return JSONResponse({"script": script})
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not reach local Ollama ({exc}). Make sure Ollama is running.",
        ) from exc


@app.post("/api/gpu/unload")
def unload_gpu() -> JSONResponse:
    qwen_gpu_engine.unload()
    return JSONResponse({"status": "unloaded", "hardware": get_system_stats()})

"""Configuration and hardware monitoring helpers for Hybrid TTS Studio."""

from __future__ import annotations

import os
from pathlib import Path

import psutil

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
OUTPUTS_DIR = BASE_DIR / "outputs"
STATIC_DIR = Path(__file__).resolve().parent / "static"

MODELS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

# Kokoro-82M (CPU ONNX) model files
KOKORO_DIR = MODELS_DIR / "kokoro"
KOKORO_MODEL_PATH = KOKORO_DIR / "kokoro-v1.0.onnx"
KOKORO_VOICES_PATH = KOKORO_DIR / "voices-v1.0.bin"
KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.1/kokoro-v1.0.onnx"
)
KOKORO_VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.1/voices-v1.0.bin"
)

# Whisper (CPU) settings
WHISPER_DIR = MODELS_DIR / "whisper"
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "small")
WHISPER_CPU_THREADS = int(os.getenv("WHISPER_CPU_THREADS", str(max(2, (os.cpu_count() or 8) // 2))))

# Qwen3-TTS (GPU) settings
QWEN_DIR = MODELS_DIR / "qwen"
QWEN_TTS_MODEL_ID = os.getenv("QWEN_TTS_MODEL_ID", "Qwen/Qwen3-TTS-12Hz-1.7B-Base")

# Optional local LLM (Ollama / OpenAI-compatible)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")


def get_system_stats() -> dict:
    """Return current system RAM and NVIDIA GPU VRAM usage."""
    vm = psutil.virtual_memory()
    stats: dict = {
        "ram_total_gb": round(vm.total / (1024**3), 2),
        "ram_used_gb": round(vm.used / (1024**3), 2),
        "ram_free_gb": round(vm.available / (1024**3), 2),
        "cpu_percent": psutil.cpu_percent(interval=None),
        "gpu": None,
    }

    try:
        import torch

        if torch.cuda.is_available():
            free_b, total_b = torch.cuda.mem_get_info(0)
            used_b = total_b - free_b
            stats["gpu"] = {
                "name": torch.cuda.get_device_name(0),
                "vram_total_gb": round(total_b / (1024**3), 2),
                "vram_used_gb": round(used_b / (1024**3), 2),
                "vram_free_gb": round(free_b / (1024**3), 2),
            }
    except Exception:
        pass

    return stats

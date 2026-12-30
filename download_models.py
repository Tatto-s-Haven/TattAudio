"""Pre-download all offline models into the local models/ directory."""

from __future__ import annotations

from app.config import MODELS_DIR
from app.engines.kokoro_cpu import kokoro_engine
from app.engines.qwen_gpu import qwen_gpu_engine
from app.engines.whisper_cpu import whisper_engine


def main() -> None:
    print(f"Downloading offline models into: {MODELS_DIR}")

    print("\n[1/3] Downloading Kokoro-82M (CPU)...")
    kokoro_engine.ensure_models()
    print("  -> Saved to models/kokoro/")

    print("\n[2/3] Downloading faster-whisper (CPU)...")
    whisper_engine.load()
    print("  -> Saved to models/whisper/")

    print("\n[3/3] Checking Qwen3-TTS (GPU)...")
    if qwen_gpu_engine.is_installed():
        qwen_gpu_engine.load()
        qwen_gpu_engine.unload()
        print("  -> Saved to models/qwen/")
    else:
        print("  -> Skipped (GPU stack not installed; run '.\\setup.ps1 -WithGpu' if needed)")

    print("\nAll available offline models are ready in:", MODELS_DIR)


if __name__ == "__main__":
    main()

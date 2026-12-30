# Hybrid TTS Studio (CPU + GPU Split)

A fast, local Text-to-Speech & Voice-Cloning studio engineered for **8 GB VRAM + 16 GB RAM** laptops (tested on Acer Nitro 5 with Intel Core i7 + RTX 3070 Ti 8 GB).

## Hybrid Architecture

| Component | Model | Runs On | Memory | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Fast Narrator** | `Kokoro-82M` (`kokoro-onnx`) | **CPU** | ~0.5 GB RAM | Instant, crystal-clear narration & preset voices |
| **Auto-Transcriber / STT** | `faster-whisper` (`small`, `int8`) | **CPU** | ~1.0 GB RAM | Transcribes reference clips for cloning & voice input |
| **Audio Stitcher** | `numpy` + `soundfile` | **CPU** | < 0.1 GB RAM | Resamples, normalizes, and merges clips seamlessly |
| **Expressive / Voice Clone** | `Qwen3-TTS (1.7B)` | **RTX 3070 GPU** | ~5–6 GB VRAM | Zero-shot voice cloning & expressive speech (lazy-loaded) |
| **Script Brain (Optional)** | Local LLM via Ollama (`4B–8B Q4_K_M`) | **GPU / Hybrid** | ~3–5 GB VRAM | Generates `[NARRATOR]` / `[CLONE]` multi-voice scripts |

## Quick Start

1. **Run the setup script** (creates `.venv` and installs the fast CPU stack first):
   ```powershell
   .\setup.ps1
   ```
   To also install the heavy GPU voice-cloning engine (`Qwen3-TTS` + CUDA PyTorch):
   ```powershell
   .\setup.ps1 -WithGpu
   ```

2. **Start the server:**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.server:app --host 127.0.0.1 --port 8000
   ```

3. **Open in browser:**
   Navigate to `http://127.0.0.1:8000`

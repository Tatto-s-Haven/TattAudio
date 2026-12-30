# TattAudio — Hybrid TTS Studio (CPU + GPU Split)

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

1. **Install dependencies:**
   ```powershell
   .\setup.ps1
   ```
   To also install the heavy GPU voice-cloning engine (`Qwen3-TTS` + CUDA PyTorch):
   ```powershell
   .\setup.ps1 -WithGpu
   ```

2. **(Optional) Pre-download all offline models into `models/`:**
   ```powershell
   .\.venv\Scripts\python.exe download_models.py
   ```
   *(Otherwise, models download automatically into `models/` on first use.)*

3. **Start the backend for any device (recommended):**
   Double-click **`Start-TattAudio.bat`**.
   This automatically:
   - Starts the local FastAPI backend (`http://127.0.0.1:8000`)
   - Opens a free HTTPS tunnel via **`localhost.run`** (`https://....app.lhr.life`) using built-in Windows `ssh.exe`
   - Verifies `HTTP 200 OK` on `/api/status`
   - Updates `docs/backend.json` and pushes it to GitHub (and auto-updates if the domain rotates) so **`https://tatto-s-haven.github.io/TattAudio/`** connects automatically from any phone, tablet, or computer.

   *(To run local-only without a public tunnel, run `Start-TattAudio.bat local`.)*

## GitHub Pages Frontend + Local PC Backend

The static frontend lives in `docs/index.html` so it can be hosted directly via **GitHub Pages** (`Settings -> Pages -> Deploy from branch: main /docs`).

- **On the same PC:** GitHub Pages connects to `http://127.0.0.1:8000` automatically once `Start-TattAudio.bat` is running.
- **For public/remote visitors (or a future online server):** Run an HTTPS tunnel such as Cloudflare Tunnel:
  ```powershell
  cloudflared tunnel --url http://127.0.0.1:8000
  ```
  Then paste the generated `https://....trycloudflare.com` URL into the **Backend URL** bar on the website (or share `?backend=https://....trycloudflare.com`).
- If the backend is not running, the website displays a clear **Backend is Offline** banner and disables generation controls.

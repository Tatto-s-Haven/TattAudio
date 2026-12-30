"""CPU Fast Narrator engine powered by Kokoro-82M (kokoro-onnx)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Tuple

import httpx
import numpy as np

from app.config import (
    KOKORO_MODEL_PATH,
    KOKORO_MODEL_URL,
    KOKORO_VOICES_PATH,
    KOKORO_VOICES_URL,
)


def _download_file(url: str, dest: Path) -> None:
    """Stream-download a model artifact to disk."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    with httpx.stream("GET", url, follow_redirects=True, timeout=120.0) as resp:
        resp.raise_for_status()
        with open(tmp_path, "wb") as fh:
            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                fh.write(chunk)
    tmp_path.replace(dest)


class KokoroCpuEngine:
    """Lightweight CPU-only Kokoro-82M TTS engine (~0.5 GB RAM, 0 VRAM)."""

    def __init__(self) -> None:
        self._model = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def ensure_models(self) -> None:
        if not KOKORO_MODEL_PATH.exists():
            _download_file(KOKORO_MODEL_URL, KOKORO_MODEL_PATH)
        if not KOKORO_VOICES_PATH.exists():
            _download_file(KOKORO_VOICES_URL, KOKORO_VOICES_PATH)

    def load(self) -> None:
        if self._model is not None:
            return
        self.ensure_models()
        # Ensure ONNX Runtime stays on CPU so GPU VRAM remains free for heavy models.
        os.environ.setdefault("ONNX_PROVIDER", "CPUExecutionProvider")
        from kokoro_onnx import Kokoro

        self._model = Kokoro(str(KOKORO_MODEL_PATH), str(KOKORO_VOICES_PATH))

    def get_voices(self) -> list[str]:
        self.load()
        return sorted(self._model.get_voices())

    def synthesize(
        self,
        text: str,
        voice: str = "af_sarah",
        speed: float = 1.0,
        lang: str = "en-us",
    ) -> Tuple[np.ndarray, int]:
        """Generate speech audio on CPU and return (float32 samples, sample_rate)."""
        self.load()
        samples, sample_rate = self._model.create(
            text.strip(),
            voice=voice,
            speed=float(speed),
            lang=lang,
        )
        return np.asarray(samples, dtype=np.float32), int(sample_rate)


kokoro_engine = KokoroCpuEngine()

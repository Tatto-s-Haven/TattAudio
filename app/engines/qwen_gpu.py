"""GPU Expressive / Voice-Cloning engine powered by Qwen3-TTS (1.7B)."""

from __future__ import annotations

import gc
from typing import Tuple

import numpy as np

from app.config import QWEN_DIR, QWEN_TTS_MODEL_ID


class QwenGpuEngine:
    """Lazy-loaded Qwen3-TTS engine for RTX 3070 8GB VRAM."""

    def __init__(self) -> None:
        self._model = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def is_installed(self) -> bool:
        try:
            import torch
            import qwen_tts  # noqa: F401

            return torch.cuda.is_available()
        except Exception:
            return False

    def load(self) -> None:
        if self._model is not None:
            return
        import torch
        from qwen_tts import Qwen3TTSModel

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA GPU not available for Qwen3-TTS.")

        QWEN_DIR.mkdir(parents=True, exist_ok=True)
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        self._model = Qwen3TTSModel.from_pretrained(
            QWEN_TTS_MODEL_ID,
            device_map="cuda:0",
            dtype=dtype,
            cache_dir=str(QWEN_DIR),
        )

    def unload(self) -> None:
        """Explicitly release model from GPU VRAM."""
        if self._model is None:
            return
        del self._model
        self._model = None
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    def clone_synthesize(
        self,
        text: str,
        ref_audio_path: str,
        ref_text: str,
        language: str = "English",
    ) -> Tuple[np.ndarray, int]:
        """Generate cloned speech on GPU and return (float32 samples, sample_rate)."""
        self.load()
        wavs, sr = self._model.generate_voice_clone(
            text=text.strip(),
            language=language,
            ref_audio=ref_audio_path,
            ref_text=ref_text.strip(),
        )
        audio = np.asarray(wavs[0], dtype=np.float32)
        return audio, int(sr)


qwen_gpu_engine = QwenGpuEngine()

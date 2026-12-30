"""CPU Speech-to-Text engine powered by faster-whisper (int8)."""

from __future__ import annotations

from app.config import WHISPER_CPU_THREADS, WHISPER_DIR, WHISPER_MODEL_SIZE


class WhisperCpuEngine:
    """Runs faster-whisper on CPU (int8) to save GPU VRAM."""

    def __init__(self) -> None:
        self._model = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self._model is not None:
            return
        from faster_whisper import WhisperModel

        WHISPER_DIR.mkdir(parents=True, exist_ok=True)
        self._model = WhisperModel(
            WHISPER_MODEL_SIZE,
            device="cpu",
            compute_type="int8",
            cpu_threads=WHISPER_CPU_THREADS,
            download_root=str(WHISPER_DIR),
        )

    def transcribe(self, audio_path: str) -> str:
        """Transcribe an audio file on CPU and return plain text."""
        self.load()
        segments, _ = self._model.transcribe(audio_path, beam_size=5)
        return " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()


whisper_engine = WhisperCpuEngine()

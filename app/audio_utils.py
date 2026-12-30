"""CPU audio resampling, normalization, and stitching utilities (no ffmpeg needed)."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Iterable, Tuple

import numpy as np
import soundfile as sf

from app.config import OUTPUTS_DIR


def to_mono(samples: np.ndarray) -> np.ndarray:
    """Convert stereo/multi-channel audio to 1D float32 mono."""
    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim > 1:
        arr = np.mean(arr, axis=-1)
    return arr


def resample_linear(samples: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    """Resample 1D audio on CPU using linear interpolation."""
    arr = to_mono(samples)
    if src_sr == dst_sr or len(arr) == 0:
        return arr
    new_len = max(1, int(round(len(arr) * dst_sr / src_sr)))
    x_old = np.linspace(0.0, 1.0, num=len(arr), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=new_len, endpoint=False)
    return np.interp(x_new, x_old, arr).astype(np.float32)


def normalize_peak(samples: np.ndarray, target_peak: float = 0.92) -> np.ndarray:
    """Peak-normalize audio without clipping."""
    arr = to_mono(samples)
    peak = float(np.max(np.abs(arr))) if len(arr) > 0 else 0.0
    if peak > 1e-6:
        arr = arr * (target_peak / peak)
    return np.clip(arr, -1.0, 1.0).astype(np.float32)


def stitch_segments(
    segments: Iterable[Tuple[np.ndarray, int]],
    target_sr: int = 24000,
    pause_sec: float = 0.35,
) -> Tuple[np.ndarray, int]:
    """Resample, normalize, and concatenate audio segments with natural pauses."""
    pause_samples = np.zeros(max(0, int(round(pause_sec * target_sr))), dtype=np.float32)
    parts: list[np.ndarray] = []

    for idx, (samples, sr) in enumerate(segments):
        resampled = resample_linear(samples, sr, target_sr)
        normed = normalize_peak(resampled)
        if idx > 0 and len(pause_samples) > 0:
            parts.append(pause_samples)
        parts.append(normed)

    if not parts:
        return np.zeros(0, dtype=np.float32), target_sr
    return np.concatenate(parts).astype(np.float32), target_sr


def save_wav(samples: np.ndarray, sr: int, prefix: str = "tts") -> Path:
    """Write float32 WAV file into outputs/ and return its path."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUTS_DIR / f"{prefix}_{uuid.uuid4().hex[:10]}.wav"
    sf.write(str(out_path), to_mono(samples), sr, subtype="PCM_16")
    return out_path

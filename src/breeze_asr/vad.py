import collections
import logging
import time
from collections.abc import Callable

import numpy as np

logger = logging.getLogger("breeze_asr.vad")


class VoiceActivityDetector:
    """Adaptive Energy-based Voice Activity Detector (VAD) with rolling pre-buffer

    and silence timeout detection.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        chunk_size: int = 1024,
        energy_threshold: float = 0.012,
        silence_timeout_s: float = 1.2,
        min_speech_duration_s: float = 0.4,
        preroll_duration_s: float = 0.4,
        on_speech_start: Callable[[], None] | None = None,
        on_speech_end: Callable[[np.ndarray], None] | None = None,
    ):
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size
        self.energy_threshold = energy_threshold
        self.silence_timeout_s = silence_timeout_s
        self.min_speech_duration_s = min_speech_duration_s
        self.preroll_duration_s = preroll_duration_s

        self.on_speech_start = on_speech_start
        self.on_speech_end = on_speech_end

        # Preroll buffer to preserve speech onset
        max_preroll_chunks = max(int((preroll_duration_s * sample_rate) / chunk_size), 3)
        self._preroll_buffer = collections.deque(maxlen=max_preroll_chunks)

        # State tracking
        self.is_speaking = False
        self._speech_frames: list[np.ndarray] = []
        self._speech_start_time: float = 0.0
        self._last_speech_time: float = 0.0
        self._noise_floor: float = 0.005

    def reset(self):
        self.is_speaking = False
        self._speech_frames.clear()
        self._preroll_buffer.clear()
        self._speech_start_time = 0.0
        self._last_speech_time = 0.0

    def process_chunk(self, chunk: np.ndarray) -> np.ndarray | None:
        """Processes an audio chunk (float32, 1D mono).

        Returns completed speech segment as np.ndarray if silence timeout is reached, else None.
        """
        rms = float(np.sqrt(np.mean(chunk**2)))
        now = time.time()

        # Dynamic noise floor estimation (slow moving average of silence)
        if not self.is_speaking and rms < self.energy_threshold:
            self._noise_floor = 0.95 * self._noise_floor + 0.05 * rms

        effective_threshold = max(self.energy_threshold, self._noise_floor * 2.2)
        is_speech_chunk = rms > effective_threshold

        if is_speech_chunk:
            self._last_speech_time = now
            if not self.is_speaking:
                # Speech onset detected!
                self.is_speaking = True
                self._speech_start_time = now
                logger.info(f"VAD: Speech onset detected (RMS: {rms:.4f} > {effective_threshold:.4f})")

                # Move preroll frames into speech frames
                self._speech_frames = list(self._preroll_buffer)
                self._preroll_buffer.clear()

                if self.on_speech_start:
                    try:
                        self.on_speech_start()
                    except Exception as e:
                        logger.error(f"Error in on_speech_start callback: {e}")

            self._speech_frames.append(chunk.copy())

        elif self.is_speaking:
            # Inside speech segment, but current chunk is quiet
            self._speech_frames.append(chunk.copy())
            silence_duration = now - self._last_speech_time

            if silence_duration >= self.silence_timeout_s:
                # Silence timeout reached! Speech ended.
                total_duration = now - self._speech_start_time
                logger.info(
                    f"VAD: Speech ended after {total_duration:.2f}s (Silence: {silence_duration:.2f}s)"
                )
                self.is_speaking = False

                if total_duration >= self.min_speech_duration_s and self._speech_frames:
                    completed_audio = np.concatenate(self._speech_frames, axis=0)
                    self._speech_frames.clear()

                    if self.on_speech_end:
                        try:
                            self.on_speech_end(completed_audio)
                        except Exception as e:
                            logger.error(f"Error in on_speech_end callback: {e}")
                    return completed_audio
                else:
                    logger.info("VAD: Speech segment too short, discarding.")
                    self._speech_frames.clear()

        else:
            # Idle / silence outside speech
            self._preroll_buffer.append(chunk.copy())

        return None

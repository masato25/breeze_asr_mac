import logging
import threading
import time
from collections.abc import Callable

import numpy as np
import sounddevice as sd

logger = logging.getLogger("breeze_asr.recorder")


class AudioRecorder:
    """Records audio from macOS microphone at 16kHz mono with robust device selection."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        device: int | str | None = None,
        level_callback: Callable[[float], None] | None = None,
        chunk_callback: Callable[[np.ndarray], None] | None = None,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.selected_device = device  # int index, str name, or None
        self.level_callback = level_callback
        self.chunk_callback = chunk_callback

        self._stream: sd.InputStream | None = None
        self._frames: list[np.ndarray] = []
        self._is_recording = False
        self._lock = threading.Lock()
        self._start_time: float = 0.0

    @property
    def is_recording(self) -> bool:
        return self._is_recording

    @property
    def duration(self) -> float:
        if not self._is_recording:
            return 0.0
        return time.time() - self._start_time

    @staticmethod
    def get_input_devices() -> list[dict]:
        """List all available audio input devices."""
        try:
            devices = sd.query_devices()
            default_in = sd.default.device[0]
        except Exception as e:
            logger.error(f"Error querying audio devices: {e}")
            return []

        input_devs = []
        for i, dev in enumerate(devices):
            if dev["max_input_channels"] > 0:
                input_devs.append(
                    {
                        "index": i,
                        "name": dev["name"],
                        "hostapi": dev["hostapi"],
                        "channels": dev["max_input_channels"],
                        "default_samplerate": dev["default_samplerate"],
                        "is_default": (i == default_in),
                    }
                )
        return input_devs

    @classmethod
    def resolve_device_index(cls, target: int | str | None) -> int | None:
        """Resolves device index from index, name substring, or returns None for system default."""
        if target is None or target == "" or target == "default":
            return None

        devices = cls.get_input_devices()
        if not devices:
            return None

        # If integer index
        if isinstance(target, int):
            if any(d["index"] == target for d in devices):
                return target
            return None

        # If string (device name or digit string)
        if isinstance(target, str):
            if target.isdigit():
                idx = int(target)
                if any(d["index"] == idx for d in devices):
                    return idx

            # Name exact match first
            for d in devices:
                if d["name"].strip().lower() == target.strip().lower():
                    return d["index"]

            # Name substring match
            for d in devices:
                if target.strip().lower() in d["name"].strip().lower():
                    return d["index"]

        return None

    def set_device(self, device: int | str | None) -> None:
        """Dynamically set the input device (index or name)."""
        with self._lock:
            self.selected_device = device
            if self._is_recording:
                # If currently recording, restart the stream on the new device
                logger.info(f"Switching active recording device to: {device}")
                self._restart_stream()

    def _restart_stream(self):
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

        dev_index = self.resolve_device_index(self.selected_device)
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="float32",
            device=dev_index,
            callback=self._audio_callback,
            blocksize=1024,
        )
        self._stream.start()

    def _audio_callback(self, indata: np.ndarray, frames: int, time_info, status) -> None:
        if status:
            logger.warning(f"Audio input status: {status}")
        with self._lock:
            if self._is_recording:
                self._frames.append(indata.copy())

        chunk = indata.flatten().copy()
        if self.chunk_callback:
            try:
                self.chunk_callback(chunk)
            except Exception as e:
                logger.error(f"Error in chunk_callback: {e}")

        if self.level_callback:
            rms = np.sqrt(np.mean(indata**2))
            level = min(float(rms * 5.0), 1.0)
            try:
                self.level_callback(level)
            except Exception:
                pass

    def start(self) -> None:
        with self._lock:
            if self._is_recording:
                return
            self._frames.clear()
            self._is_recording = True
            self._start_time = time.time()

        dev_index = self.resolve_device_index(self.selected_device)
        dev_name = f"index={dev_index}" if dev_index is not None else "系統預設"

        try:
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                device=dev_index,
                callback=self._audio_callback,
                blocksize=1024,
            )
            self._stream.start()
            logger.info(f"Microphone recording started on [{dev_name}].")
        except Exception as e:
            self._is_recording = False
            logger.error(f"Failed to start audio stream on [{dev_name}]: {e}")
            raise

    def stop(self) -> np.ndarray | None:
        with self._lock:
            if not self._is_recording:
                return None
            self._is_recording = False

        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as e:
                logger.warning(f"Error closing audio stream: {e}")
            finally:
                self._stream = None

        logger.info(f"Microphone recording stopped. Collected {len(self._frames)} chunks.")

        if not self._frames:
            return None

        audio_data = np.concatenate(self._frames, axis=0)
        if audio_data.ndim > 1:
            audio_data = audio_data.squeeze()
        return audio_data

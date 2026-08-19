import logging
import os
import re
import tempfile
import time
import warnings

import numpy as np
import soundfile as sf
import torch

# Suppress noisy HuggingFace and PyTorch warnings
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

logger = logging.getLogger("breeze_asr.engine")


class BreezeASREngine:
    """100% Local Inference engine for MediaTek-Research/Breeze-ASR-25 on macOS (Apple Silicon MPS / GPU).

    Runs entirely on local hardware (Metal GPU) without connecting to HuggingFace during inference.
    """

    def __init__(
        self,
        model_id: str = "MediaTek-Research/Breeze-ASR-25",
        device: str | None = None,
        torch_dtype: str | None = None,
    ):
        self.model_id = model_id
        if device is None:
            self.device = "mps" if torch.backends.mps.is_available() else "cpu"
        else:
            self.device = device

        if torch_dtype is None:
            self.dtype = torch.float16 if self.device == "mps" else torch.float32
        else:
            self.dtype = torch.float16 if torch_dtype == "float16" else torch.float32

        self.model = None
        self.processor = None
        self.is_loaded = False

    def load_model(self) -> None:
        if self.is_loaded:
            return

        logger.info(f"Loading local Breeze-ASR-25 model on {self.device} (Metal GPU, dtype={self.dtype})...")
        start_time = time.time()

        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

        try:
            # Try loading from local cache first (100% offline)
            self.processor = AutoProcessor.from_pretrained(self.model_id, local_files_only=True)
            self.model = AutoModelForSpeechSeq2Seq.from_pretrained(
                self.model_id,
                dtype=self.dtype,
                low_cpu_mem_usage=True,
                use_safetensors=True,
                local_files_only=True,
            )
        except Exception:
            # Fallback to standard load if not in local cache yet
            self.processor = AutoProcessor.from_pretrained(self.model_id)
            self.model = AutoModelForSpeechSeq2Seq.from_pretrained(
                self.model_id,
                dtype=self.dtype,
                low_cpu_mem_usage=True,
                use_safetensors=True,
            )

        self.model.to(self.device)
        self.model.eval()

        self.is_loaded = True
        elapsed = time.time() - start_time
        logger.info(f"Breeze-ASR-25 loaded in {elapsed:.2f}s! Ready for fast local inference.")

    def transcribe(
        self,
        audio: str | np.ndarray | bytes,
        sample_rate: int = 16000,
        mode: str = "clean",
    ) -> str:
        """Transcribe audio to Traditional Chinese text using local Breeze-ASR-25 on Mac GPU.

        Args:
            audio: File path (str), raw float32/int16 numpy array, or audio bytes.
            sample_rate: Sampling rate of numpy array (default 16000).
            mode: 'raw', 'clean', or 'prompt'.
        """
        if not self.is_loaded:
            self.load_model()

        if isinstance(audio, bytes):
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                temp_path = f.name
                f.write(audio)
            try:
                audio_arr, sr = sf.read(temp_path)
                raw_text = self._transcribe_array(audio_arr, sr)
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
        elif isinstance(audio, str):
            audio_arr, sr = sf.read(audio)
            raw_text = self._transcribe_array(audio_arr, sr)
        elif isinstance(audio, np.ndarray):
            raw_text = self._transcribe_array(audio, sample_rate)
        else:
            raise ValueError(f"Unsupported audio input type: {type(audio)}")

        return self.format_text(raw_text, mode=mode)

    def _transcribe_array(self, audio_arr: np.ndarray, sample_rate: int = 16000) -> str:
        if audio_arr.dtype == np.int16:
            audio_arr = audio_arr.astype(np.float32) / 32768.0
        elif audio_arr.dtype != np.float32:
            audio_arr = audio_arr.astype(np.float32)

        # Convert stereo to mono
        if audio_arr.ndim > 1:
            audio_arr = np.mean(audio_arr, axis=-1)

        # Resample to 16000Hz if needed
        if sample_rate != 16000:
            import scipy.signal

            num_samples = int(len(audio_arr) * 16000 / sample_rate)
            audio_arr = scipy.signal.resample(audio_arr, num_samples)
            sample_rate = 16000

        # Fast direct GPU inference
        inputs = self.processor(
            audio_arr,
            sampling_rate=16000,
            return_tensors="pt",
        )
        input_features = inputs.input_features.to(self.device, dtype=self.dtype)

        forced_decoder_ids = self.processor.get_decoder_prompt_ids(
            language="zh",
            task="transcribe",
        )

        with torch.inference_mode():
            predicted_ids = self.model.generate(
                input_features,
                forced_decoder_ids=forced_decoder_ids,
                max_new_tokens=256,
            )

        transcription = self.processor.batch_decode(
            predicted_ids,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )[0]

        return transcription

    @staticmethod
    def format_text(text: str, mode: str = "clean") -> str:
        trimmed = text.strip()
        if not trimmed:
            return ""

        if mode == "raw":
            return trimmed

        if mode == "clean":
            normalized = re.sub(r"\s+", " ", trimmed)
            ending_punctuation = "。！？!?」』.)）"
            if normalized[-1] not in ending_punctuation:
                normalized += "。"
            return normalized

        return trimmed

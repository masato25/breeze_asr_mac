import logging
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logger = logging.getLogger("breeze_asr.server")

app = FastAPI(title="Breeze-ASR-25 Local Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Reference to the shared controller (set on app startup)
app_controller: Any = None


class TranscribeResponse(BaseModel):
    text: str
    mode: str
    model: str
    elapsed_seconds: float | None = None


@app.get("/health")
def health_check():
    if app_controller and app_controller.engine:
        return {
            "status": "ok",
            "model": app_controller.engine.model_id,
            "device": app_controller.engine.device,
            "is_loaded": app_controller.engine.is_loaded,
            "is_recording": app_controller.recorder.is_recording if app_controller.recorder else False,
        }
    return {"status": "starting"}


@app.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(
    file: UploadFile = File(...),
    mode: str = Form("clean"),
):
    if not app_controller or not app_controller.engine:
        raise HTTPException(status_code=503, detail="Breeze-ASR Engine not initialized")

    try:
        audio_bytes = await file.read()
        import time

        t0 = time.time()
        text = app_controller.engine.transcribe(audio_bytes, mode=mode)
        elapsed = time.time() - t0
        return TranscribeResponse(
            text=text,
            mode=mode,
            model=app_controller.engine.model_id,
            elapsed_seconds=round(elapsed, 3),
        )
    except Exception as e:
        logger.error(f"Transcription error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/record/toggle")
def toggle_recording():
    if not app_controller:
        raise HTTPException(status_code=503, detail="Controller not ready")
    app_controller.toggle_recording()
    return {"is_recording": app_controller.recorder.is_recording}

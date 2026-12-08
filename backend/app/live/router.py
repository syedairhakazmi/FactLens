"""HTTP endpoints of the live module (mounted by app/api/main.py)

POST   /api/live/sessions?filename=x.mp4&mode=file   the video file as the raw request body: saved under live_media/, a session starts
POST   /api/live/sessions/local              {"path": "Video Project 5.mp4", "mode": "file"}: a video that is already on disk (see media_dir ())
                                             mode=file processes the whole video before showing results; mode=stream follows the audio as it is read (default)
GET    /api/live/sessions/{id}               status
GET    /api/live/sessions/{id}/events?after=N  Server-Sent Events from event N on (the browser's EventSource reconnects with Last-Event-ID)
DELETE /api/live/sessions/{id}               stop
"""

import json
import os
import re
import uuid

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.live import session as live

router = APIRouter (prefix = "/api/live", tags = ["live"])

BACKEND_DIR = os.path.abspath (os.path.join (os.path.dirname (__file__), "..", ".."))
UPLOAD_DIR = os.path.join (BACKEND_DIR, "live_media")
MEDIA_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".flv", ".mp3", ".wav", ".m4a", ".ogg", ".opus", ".aac"}

def media_dir ():
    # the folder "local" sessions may read from (default: the backend folder). only audio and video files in it are allowed
    return os.path.abspath (os.environ.get ("FACTLENS_LIVE_MEDIA_DIR") or BACKEND_DIR)

def max_upload_bytes ():
    try:
        return int (float (os.environ.get ("FACTLENS_LIVE_MAX_UPLOAD_MB", "2048")) * 1024 * 1024)
    except ValueError:
        return 2048 * 1024 * 1024

def _media_extension (name):
    extension = os.path.splitext (name) [1].lower ()
    if extension not in MEDIA_EXTENSIONS:
        raise HTTPException (status_code = 400, detail = "Only audio and video files are accepted (" + ", ".join (sorted (MEDIA_EXTENSIONS)) + ").")
    return extension

def _start (path, name, language = "auto", mode = "stream", verification_mode = "baseline"):
    if mode not in ("file", "stream"):
        raise HTTPException (status_code = 400, detail = "mode must be 'file' (whole video in the backend) or 'stream' (live audio).")
    if verification_mode not in ("baseline", "enhanced"):
        raise HTTPException (status_code = 400, detail = "verification_mode must be 'baseline' or 'enhanced'.")
    try:
        session = live.create_session (path, name, language = language, mode = mode, verification_mode = verification_mode)
    except live.Busy as exc:
        raise HTTPException (status_code = 409, detail = str (exc))
    session.start ()
    return session.info ()

@router.post ("/sessions")
async def create_from_upload (request: Request, filename: str = "video.mp4", language: str = "auto", mode: str = "stream", verification_mode: str = "baseline"):
    safe = re.sub (r"[^\w.\- ]", "_", os.path.basename (filename)) or "video.mp4"
    _media_extension (safe)
    folder = os.path.join (UPLOAD_DIR, uuid.uuid4 ().hex [:10])
    os.makedirs (folder, exist_ok = True)
    path = os.path.join (folder, safe)
    limit, size = max_upload_bytes (), 0
    with open (path, "wb") as file:
        async for chunk in request.stream ():
            size += len (chunk)
            if size > limit:
                file.close ()
                os.remove (path)
                raise HTTPException (status_code = 413, detail = "The file is larger than the upload limit.")
            file.write (chunk)
    if size == 0:
        os.remove (path)
        raise HTTPException (status_code = 400, detail = "The request body is empty: send the video file as the body.")
    return _start (path, safe, language = language, mode = mode, verification_mode = verification_mode)

class LocalRequest (BaseModel):
    path: str
    language: str = "auto"
    mode: str = "stream"
    verification_mode: str = "baseline"

@router.post ("/sessions/local")
def create_from_local_file (payload: LocalRequest):
    root = media_dir ()
    full = os.path.realpath (os.path.join (root, payload.path))
    if os.path.commonpath ([os.path.realpath (root), full]) != os.path.realpath (root):
        raise HTTPException (status_code = 400, detail = "The file must be inside " + root + ".")
    _media_extension (full)
    if not os.path.isfile (full):
        raise HTTPException (status_code = 404, detail = "File not found: " + payload.path)
    return _start (full, os.path.basename (full), language = payload.language, mode = payload.mode, verification_mode = payload.verification_mode)

def _session_or_404 (session_id):
    session = live.get_session (session_id)
    if session is None:
        raise HTTPException (status_code = 404, detail = "No such live session.")
    return session

@router.post ("/sessions/stop-active")
def stop_active_session ():
    session = live.get_active_session ()
    if session is None:
        return {"stopped": False}
    session.cancel ()
    return {"stopped": True, "session_id": session.id}

@router.get ("/sessions/{session_id}")
def session_status (session_id: str):
    return _session_or_404 (session_id).info ()

@router.delete ("/sessions/{session_id}")
def stop_session (session_id: str):
    session = _session_or_404 (session_id)
    session.cancel ()
    return session.info ()

def _stream (session, index):
    # Server-Sent Events: "id" lets the browser resume, a comment line every 15 s keeps the connection open
    while True:
        events, finished = session.wait_events (index, 15.0)
        for event in events:
            yield "id: " + str (event ["id"]) + "\nevent: " + event ["type"] + "\ndata: " + json.dumps (event, ensure_ascii = False) + "\n\n"
            index = event ["id"] + 1
        if finished and index >= len (session.events):
            return
        if not events:
            yield ": keep-alive\n\n"

@router.get ("/sessions/{session_id}/events")
def session_events (session_id: str, request: Request, after: int = 0):
    session = _session_or_404 (session_id)
    resume = request.headers.get ("last-event-id")
    start = int (resume) + 1 if resume and resume.isdigit () else max (0, after)
    return StreamingResponse (_stream (session, start), media_type = "text/event-stream",
                              headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

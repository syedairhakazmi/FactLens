"""API endpoints for ephemeral shared UI workspaces."""

import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import workspaces

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


class WorkspaceCreate(BaseModel):
    state: dict = Field(default_factory=dict)


class WorkspaceUpdate(BaseModel):
    state: dict
    client_id: str | None = None


def _room_or_404(room_id):
    try:
        return workspaces.get(room_id)
    except workspaces.WorkspaceNotFound:
        raise HTTPException(status_code=404, detail="Shared workspace not found. It may have expired or the API restarted.")


@router.post("")
def create_workspace(payload: WorkspaceCreate):
    try:
        return workspaces.create(payload.state)
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc))


@router.get("/default")
def get_default_workspace():
    return workspaces.get_default()


@router.get("/{room_id}")
def get_workspace(room_id: str):
    return workspaces.snapshot(_room_or_404(room_id))


@router.put("/{room_id}")
def update_workspace(room_id: str, payload: WorkspaceUpdate):
    _room_or_404(room_id)
    try:
        return workspaces.update(room_id, payload.state, payload.client_id)
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc))


def _events(room_id, index):
    while True:
        try:
            events = workspaces.wait_events(room_id, index, 15.0)
        except workspaces.WorkspaceNotFound:
            return
        for event in events:
            yield "id: " + str(event["id"]) + "\nevent: state\ndata: " + json.dumps(event, ensure_ascii=False) + "\n\n"
            index = event["id"]
        if not events:
            yield ": keep-alive\n\n"


@router.get("/{room_id}/events")
def workspace_events(room_id: str, request: Request, after: int = 0):
    _room_or_404(room_id)
    resume = request.headers.get("last-event-id")
    index = int(resume) if resume and resume.isdigit() else max(0, after)
    return StreamingResponse(_events(room_id, index), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

"""Ephemeral, shareable UI workspaces for syncing a FactLens run across devices.

Workspace IDs act as bearer links. State is intentionally kept in process memory
and is cleared when the API restarts; this is a lightweight live collaboration
feature, not durable case storage or an authenticated user account system.
"""

import json
import threading
import time
import uuid


MAX_STATE_BYTES = 2_000_000
ROOM_TTL_SECONDS = 24 * 60 * 60
DEFAULT_WORKSPACE_ID = "00000000000000000000000000000001"
_rooms = {}
_rooms_lock = threading.Lock()


class WorkspaceNotFound(Exception):
    pass


def _prune(now=None):
    now = now or time.time()
    stale = [key for key, value in _rooms.items()
             if key != DEFAULT_WORKSPACE_ID and now - value["updated_at"] > ROOM_TTL_SECONDS]
    for key in stale:
        _rooms.pop(key, None)


def create(initial_state=None):
    state = initial_state or {}
    if len(json.dumps(state, ensure_ascii=False).encode("utf-8")) > MAX_STATE_BYTES:
        raise ValueError("Workspace state is too large.")
    with _rooms_lock:
        _prune()
        room_id = uuid.uuid4().hex
        room = {"id": room_id, "revision": 0, "state": state, "updated_at": time.time(),
                "events": [], "condition": threading.Condition()}
        _rooms[room_id] = room
        return snapshot(room)


def get_default():
    """Return the shared room used by default by screens on this FactLens server."""
    with _rooms_lock:
        _prune()
        room = _rooms.get(DEFAULT_WORKSPACE_ID)
        if room is None:
            room = {"id": DEFAULT_WORKSPACE_ID, "revision": 0, "state": {}, "updated_at": time.time(),
                    "events": [], "condition": threading.Condition()}
            _rooms[DEFAULT_WORKSPACE_ID] = room
        return snapshot(room)


def snapshot(room):
    return {"workspace_id": room["id"], "revision": room["revision"], "state": room["state"],
            "updated_at": room["updated_at"]}


def get(room_id):
    with _rooms_lock:
        _prune()
        room = _rooms.get(room_id)
        if room is None:
            raise WorkspaceNotFound(room_id)
        return room


def update(room_id, state, client_id=None):
    if not isinstance(state, dict):
        raise ValueError("Workspace state must be an object.")
    if len(json.dumps(state, ensure_ascii=False).encode("utf-8")) > MAX_STATE_BYTES:
        raise ValueError("Workspace state is too large.")
    room = get(room_id)
    with room["condition"]:
        room["revision"] += 1
        room["state"] = state
        room["updated_at"] = time.time()
        event = {"id": room["revision"], "client_id": client_id, **snapshot(room)}
        room["events"].append(event)
        room["events"] = room["events"][-500:]
        room["condition"].notify_all()
        return snapshot(room)


def wait_events(room_id, after, timeout=15.0):
    room = get(room_id)
    deadline = time.time() + timeout
    with room["condition"]:
        while room["revision"] <= after:
            remaining = deadline - time.time()
            if remaining <= 0:
                break
            room["condition"].wait(remaining)
        events = [event for event in room["events"] if event["id"] > after]
        # If a client fell behind the bounded event buffer, recover with a fresh snapshot.
        if room["events"] and after < room["events"][0]["id"] - 1:
            events = [{"id": room["revision"], "client_id": None, **snapshot(room)}]
        return events

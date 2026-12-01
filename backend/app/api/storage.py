"""Persistencia de salones como archivos JSON en DATA_DIR (por defecto backend/data/rooms)."""

import os
import re
import uuid
from pathlib import Path

from app.core.room25d import Room25D

DATA_DIR = Path(os.environ.get("AULAVISION_DATA", Path(__file__).resolve().parents[2] / "data"))
ROOMS = DATA_DIR / "rooms"
_ID = re.compile(r"^[a-z0-9_-]{1,64}$")


def _path(room_id: str) -> Path:
    if not _ID.fullmatch(room_id):  # evita path traversal
        raise KeyError(room_id)
    return ROOMS / f"{room_id}.json"


def save(room: Room25D, room_id: str | None = None) -> str:
    room_id = room_id or uuid.uuid4().hex[:8]
    path = _path(room_id)
    ROOMS.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(room.model_dump_json(indent=2))
    tmp.replace(path)  # escritura atómica
    return room_id


def load(room_id: str) -> Room25D:
    path = _path(room_id)
    if not path.exists():
        raise KeyError(room_id)
    return Room25D.model_validate_json(path.read_text())


def list_rooms() -> list[dict[str, str]]:
    if not ROOMS.exists():
        return []
    return [
        {"id": p.stem, "name": Room25D.model_validate_json(p.read_text()).name}
        for p in sorted(ROOMS.glob("*.json"))
    ]

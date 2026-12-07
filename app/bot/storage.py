from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder, KeyBuilder, StateType, StorageKey

from app.database import Database


class DatabaseFSMStorage(BaseStorage):
    """Persistent FSM storage backed by Database (SQLite or PostgreSQL)."""

    def __init__(self, db: Database, key_builder: KeyBuilder | None = None) -> None:
        self.db = db
        self.key_builder = key_builder or DefaultKeyBuilder()

    def _key(self, key: StorageKey) -> str:
        return self.key_builder.build(key)

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        raw_state = state.state if isinstance(state, State) else state
        await self.db.set_fsm_state(self._key(key), raw_state)

    async def get_state(self, key: StorageKey) -> str | None:
        return await self.db.get_fsm_state(self._key(key))

    async def set_data(self, key: StorageKey, data: Mapping[str, Any]) -> None:
        encoded = json.dumps(dict(data), ensure_ascii=False)
        await self.db.set_fsm_data_json(self._key(key), encoded)

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        raw = await self.db.get_fsm_data_json(self._key(key))
        try:
            loaded = json.loads(raw)
            return loaded if isinstance(loaded, dict) else {}
        except ValueError:
            return {}

    async def close(self) -> None:
        return None

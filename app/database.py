from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import aiosqlite


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        parsed = urlparse(url)
        if parsed.query:
            filtered = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k != "channel_binding"]
            url = urlunparse(parsed._replace(query=urlencode(filtered)))
    return url


def _pg_sql(sql: str) -> str:
    """Convert SQLite `?` placeholders outside string literals to `$1, $2, ...`."""
    out: list[str] = []
    idx = 0
    in_quote = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_quote and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_quote = not in_quote
        elif ch == "?" and not in_quote:
            idx += 1
            out.append(f"${idx}")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class _DBSession:
    """Unified async session over either aiosqlite or an asyncpg pool connection."""

    def __init__(self, db: Database) -> None:
        self._db = db
        self._sqlite_conn: aiosqlite.Connection | None = None
        self._pg_pool: Any = None
        self._pg_conn: Any = None
        self._pg_tx: Any = None

    async def __aenter__(self) -> _DBSession:
        if self._db.is_postgres:
            self._pg_pool = await self._db._get_pg_pool()
            self._pg_conn = await self._pg_pool.acquire()
            self._pg_tx = self._pg_conn.transaction()
            await self._pg_tx.start()
        else:
            self._sqlite_conn = await aiosqlite.connect(self._db.db_path)
            self._sqlite_conn.row_factory = aiosqlite.Row
            await self._sqlite_conn.execute("PRAGMA foreign_keys = ON;")
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._db.is_postgres:
            try:
                if self._pg_tx is not None:
                    if exc_type is not None:
                        await self._pg_tx.rollback()
                    else:
                        await self._pg_tx.commit()
            finally:
                if self._pg_pool is not None and self._pg_conn is not None:
                    await self._pg_pool.release(self._pg_conn)
        elif self._sqlite_conn is not None:
            try:
                if exc_type is None:
                    await self._sqlite_conn.commit()
                else:
                    await self._sqlite_conn.rollback()
            finally:
                await self._sqlite_conn.close()

    async def fetchall(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> list[dict[str, Any]]:
        if self._db.is_postgres:
            rows = await self._pg_conn.fetch(_pg_sql(sql), *params)
            return [dict(r) for r in rows]
        cur = await self._sqlite_conn.execute(sql, tuple(params))
        return [dict(r) for r in await cur.fetchall()]

    async def fetchone(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> dict[str, Any] | None:
        if self._db.is_postgres:
            row = await self._pg_conn.fetchrow(_pg_sql(sql), *params)
            return dict(row) if row is not None else None
        cur = await self._sqlite_conn.execute(sql, tuple(params))
        row = await cur.fetchone()
        return dict(row) if row is not None else None

    async def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> None:
        if self._db.is_postgres:
            await self._pg_conn.execute(_pg_sql(sql), *params)
        else:
            await self._sqlite_conn.execute(sql, tuple(params))

    async def execute_rowcount(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> int:
        if self._db.is_postgres:
            status = await self._pg_conn.execute(_pg_sql(sql), *params)
            parts = str(status).split()
            return int(parts[-1]) if parts and parts[-1].isdigit() else 0
        cur = await self._sqlite_conn.execute(sql, tuple(params))
        return int(cur.rowcount or 0)

    async def insert_returning_id(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> int:
        if self._db.is_postgres:
            pg_query = _pg_sql(sql.rstrip().rstrip(";")) + " RETURNING id"
            val = await self._pg_conn.fetchval(pg_query, *params)
            return int(val)
        cur = await self._sqlite_conn.execute(sql, tuple(params))
        return int(cur.lastrowid)


class Database:
    def __init__(self, db_path: Path, database_url: str = "") -> None:
        self.db_path = db_path
        self.database_url = _normalize_pg_url(database_url.strip())
        self.is_postgres = self.database_url.startswith("postgresql://")
        self._pg_pool: Any = None
        self._pg_pool_loop: asyncio.AbstractEventLoop | None = None
        if not self.is_postgres:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

    async def _get_pg_pool(self) -> Any:
        loop = asyncio.get_running_loop()
        if self._pg_pool is not None and self._pg_pool_loop is not loop:
            self._pg_pool = None
            self._pg_pool_loop = None
        if self._pg_pool is None:
            import asyncpg

            self._pg_pool = await asyncpg.create_pool(
                self.database_url,
                min_size=1,
                max_size=5,
                statement_cache_size=0,
            )
            self._pg_pool_loop = loop
        return self._pg_pool

    async def close(self) -> None:
        if self._pg_pool is not None:
            await self._pg_pool.close()
            self._pg_pool = None

    def _session(self) -> _DBSession:
        return _DBSession(self)

    async def init_db(self) -> None:
        if self.is_postgres:
            await self._init_postgres()
        else:
            await self._init_sqlite()

    async def _init_postgres(self) -> None:
        pool = await self._get_pg_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS states (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS cities (
                    id SERIAL PRIMARY KEY,
                    state_id INTEGER NOT NULL REFERENCES states(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    UNIQUE(state_id, name)
                );

                CREATE TABLE IF NOT EXISTS areas (
                    id SERIAL PRIMARY KEY,
                    city_id INTEGER NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    UNIQUE(city_id, name)
                );

                CREATE TABLE IF NOT EXISTS properties (
                    id SERIAL PRIMARY KEY,
                    deal_type TEXT NOT NULL CHECK (deal_type IN ('sale', 'rent')),
                    property_type TEXT NOT NULL CHECK (property_type IN ('apartment', 'house', 'office', 'parking', 'storage')),
                    state_id INTEGER NOT NULL REFERENCES states(id),
                    city_id INTEGER NOT NULL REFERENCES cities(id),
                    area_id INTEGER NOT NULL REFERENCES areas(id),
                    address TEXT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    area_sqm DOUBLE PRECISION NOT NULL,
                    rooms TEXT,
                    floor TEXT,
                    price_usd BIGINT NOT NULL,
                    price_uah BIGINT NOT NULL,
                    contact_telegram TEXT,
                    contact_phone TEXT,
                    has_generator INTEGER,
                    has_inverter INTEGER,
                    pet_friendly INTEGER,
                    has_security INTEGER,
                    has_pool INTEGER,
                    views_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'sold', 'rented')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS property_media (
                    id SERIAL PRIMARY KEY,
                    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
                    file_path TEXT NOT NULL,
                    telegram_file_id TEXT,
                    sort_order INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS profile_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS subscribers (
                    user_id BIGINT PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inquiries (
                    id SERIAL PRIMARY KEY,
                    property_id INTEGER REFERENCES properties(id) ON DELETE SET NULL,
                    user_id BIGINT,
                    username TEXT,
                    full_name TEXT,
                    contact_info TEXT NOT NULL,
                    note TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS bot_fsm_state (
                    storage_key TEXT PRIMARY KEY,
                    state TEXT,
                    data_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_properties_filters
                    ON properties(status, deal_type, property_type, state_id, city_id, area_id);
                """
            )

    async def _init_sqlite(self) -> None:
        conn = await aiosqlite.connect(self.db_path)
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA foreign_keys = ON;")
        try:
            await conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS states (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS cities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    state_id INTEGER NOT NULL REFERENCES states(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    UNIQUE(state_id, name)
                );

                CREATE TABLE IF NOT EXISTS areas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    city_id INTEGER NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    UNIQUE(city_id, name)
                );

                CREATE TABLE IF NOT EXISTS properties (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    deal_type TEXT NOT NULL CHECK (deal_type IN ('sale', 'rent')),
                    property_type TEXT NOT NULL CHECK (property_type IN ('apartment', 'house', 'office', 'parking', 'storage')),
                    state_id INTEGER NOT NULL REFERENCES states(id),
                    city_id INTEGER NOT NULL REFERENCES cities(id),
                    area_id INTEGER NOT NULL REFERENCES areas(id),
                    address TEXT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    area_sqm REAL NOT NULL,
                    rooms TEXT,
                    floor TEXT,
                    price_usd INTEGER NOT NULL,
                    price_uah INTEGER NOT NULL,
                    contact_telegram TEXT,
                    contact_phone TEXT,
                    has_generator INTEGER,
                    has_inverter INTEGER,
                    pet_friendly INTEGER,
                    has_security INTEGER,
                    has_pool INTEGER,
                    views_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'sold', 'rented')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS property_media (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
                    file_path TEXT NOT NULL,
                    telegram_file_id TEXT,
                    sort_order INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS profile_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS subscribers (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inquiries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER REFERENCES properties(id) ON DELETE SET NULL,
                    user_id INTEGER,
                    username TEXT,
                    full_name TEXT,
                    contact_info TEXT NOT NULL,
                    note TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS bot_fsm_state (
                    storage_key TEXT PRIMARY KEY,
                    state TEXT,
                    data_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_properties_filters
                    ON properties(status, deal_type, property_type, state_id, city_id, area_id);
                """
            )
            cur = await conn.execute("PRAGMA table_info(properties)")
            cols = {row["name"] for row in await cur.fetchall()}
            for col_name, col_def in (
                ("address", "TEXT"),
                ("views_count", "INTEGER NOT NULL DEFAULT 0"),
                ("contact_telegram", "TEXT"),
                ("contact_phone", "TEXT"),
                ("has_generator", "INTEGER"),
                ("has_inverter", "INTEGER"),
                ("pet_friendly", "INTEGER"),
                ("has_security", "INTEGER"),
                ("has_pool", "INTEGER"),
            ):
                if col_name not in cols:
                    await conn.execute(f"ALTER TABLE properties ADD COLUMN {col_name} {col_def}")

            tbl_cur = await conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='properties'"
            )
            tbl_row = await tbl_cur.fetchone()
            if tbl_row and "'office'" not in (tbl_row["sql"] or ""):
                await conn.execute("PRAGMA foreign_keys = OFF;")
                await conn.executescript(
                    """
                    CREATE TABLE properties_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        deal_type TEXT NOT NULL CHECK (deal_type IN ('sale', 'rent')),
                        property_type TEXT NOT NULL CHECK (property_type IN ('apartment', 'house', 'office', 'parking', 'storage')),
                        state_id INTEGER NOT NULL REFERENCES states(id),
                        city_id INTEGER NOT NULL REFERENCES cities(id),
                        area_id INTEGER NOT NULL REFERENCES areas(id),
                        address TEXT,
                        title TEXT NOT NULL,
                        description TEXT NOT NULL,
                        area_sqm REAL NOT NULL,
                        rooms TEXT,
                        floor TEXT,
                        price_usd INTEGER NOT NULL,
                        price_uah INTEGER NOT NULL,
                        contact_telegram TEXT,
                        contact_phone TEXT,
                        has_generator INTEGER,
                        has_inverter INTEGER,
                        pet_friendly INTEGER,
                        has_security INTEGER,
                        has_pool INTEGER,
                        views_count INTEGER NOT NULL DEFAULT 0,
                        status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'sold', 'rented')),
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    INSERT INTO properties_new (
                        id, deal_type, property_type, state_id, city_id, area_id, address,
                        title, description, area_sqm, rooms, floor, price_usd, price_uah,
                        contact_telegram, contact_phone, has_generator, has_inverter,
                        pet_friendly, has_security, has_pool, views_count, status, created_at, updated_at
                    )
                    SELECT
                        id, deal_type, property_type, state_id, city_id, area_id, address,
                        title, description, area_sqm, rooms, floor, price_usd, price_uah,
                        contact_telegram, contact_phone, has_generator, has_inverter,
                        pet_friendly, has_security, has_pool, views_count, status, created_at, updated_at
                    FROM properties;
                    DROP TABLE properties;
                    ALTER TABLE properties_new RENAME TO properties;
                    CREATE INDEX IF NOT EXISTS idx_properties_filters
                        ON properties(status, deal_type, property_type, state_id, city_id, area_id);
                    """
                )
                await conn.execute("PRAGMA foreign_keys = ON;")

            await conn.commit()
        finally:
            await conn.close()

    # ---------- Locations ----------

    async def get_or_create_state(self, name: str) -> int:
        clean = name.strip()
        async with self._session() as db:
            await db.execute("INSERT INTO states (name) VALUES (?) ON CONFLICT DO NOTHING", (clean,))
            row = await db.fetchone("SELECT id FROM states WHERE name = ?", (clean,))
            assert row is not None
            return int(row["id"])

    async def get_or_create_city(self, state_id: int, name: str) -> int:
        clean = name.strip()
        async with self._session() as db:
            await db.execute(
                "INSERT INTO cities (state_id, name) VALUES (?, ?) ON CONFLICT DO NOTHING",
                (state_id, clean),
            )
            row = await db.fetchone(
                "SELECT id FROM cities WHERE state_id = ? AND name = ?",
                (state_id, clean),
            )
            assert row is not None
            return int(row["id"])

    async def get_or_create_area(self, city_id: int, name: str) -> int:
        clean = name.strip()
        async with self._session() as db:
            await db.execute(
                "INSERT INTO areas (city_id, name) VALUES (?, ?) ON CONFLICT DO NOTHING",
                (city_id, clean),
            )
            row = await db.fetchone(
                "SELECT id FROM areas WHERE city_id = ? AND name = ?",
                (city_id, clean),
            )
            assert row is not None
            return int(row["id"])

    async def list_states(self, only_with_active: bool = False) -> list[dict[str, Any]]:
        if only_with_active:
            sql = """
                SELECT DISTINCT s.id, s.name
                FROM states s
                JOIN properties p ON p.state_id = s.id AND p.status = 'active'
                ORDER BY s.name
            """
        else:
            sql = "SELECT id, name FROM states ORDER BY name"
        async with self._session() as db:
            return await db.fetchall(sql)

    async def list_cities(self, state_id: int, only_with_active: bool = False) -> list[dict[str, Any]]:
        if only_with_active:
            sql = """
                SELECT DISTINCT c.id, c.state_id, c.name
                FROM cities c
                JOIN properties p ON p.city_id = c.id AND p.status = 'active'
                WHERE c.state_id = ?
                ORDER BY c.name
            """
        else:
            sql = "SELECT id, state_id, name FROM cities WHERE state_id = ? ORDER BY name"
        async with self._session() as db:
            return await db.fetchall(sql, (state_id,))

    async def list_areas(self, city_id: int, only_with_active: bool = False) -> list[dict[str, Any]]:
        if only_with_active:
            sql = """
                SELECT DISTINCT a.id, a.city_id, a.name
                FROM areas a
                JOIN properties p ON p.area_id = a.id AND p.status = 'active'
                WHERE a.city_id = ?
                ORDER BY a.name
            """
        else:
            sql = "SELECT id, city_id, name FROM areas WHERE city_id = ? ORDER BY name"
        async with self._session() as db:
            return await db.fetchall(sql, (city_id,))

    async def get_locations_tree(self) -> list[dict[str, Any]]:
        async with self._session() as db:
            states = await db.fetchall("SELECT id, name FROM states ORDER BY name")
            cities = await db.fetchall("SELECT id, state_id, name FROM cities ORDER BY name")
            areas = await db.fetchall("SELECT id, city_id, name FROM areas ORDER BY name")

        areas_by_city: dict[int, list[dict[str, Any]]] = {}
        for area in areas:
            areas_by_city.setdefault(area["city_id"], []).append(area)

        cities_by_state: dict[int, list[dict[str, Any]]] = {}
        for city in cities:
            city["areas"] = areas_by_city.get(city["id"], [])
            cities_by_state.setdefault(city["state_id"], []).append(city)

        for state in states:
            state["cities"] = cities_by_state.get(state["id"], [])
        return states

    async def get_location_names(self, state_id: int, city_id: int, area_id: int) -> dict[str, str]:
        async with self._session() as db:
            row = await db.fetchone(
                """
                SELECT s.name AS state_name, c.name AS city_name, a.name AS area_name
                FROM states s
                JOIN cities c ON c.state_id = s.id
                JOIN areas a ON a.city_id = c.id
                WHERE s.id = ? AND c.id = ? AND a.id = ?
                """,
                (state_id, city_id, area_id),
            )
            return row if row else {"state_name": "", "city_name": "", "area_name": ""}

    # ---------- Properties ----------

    async def create_property(
        self,
        *,
        deal_type: str,
        property_type: str,
        state_id: int,
        city_id: int,
        area_id: int,
        address: str | None = None,
        title: str,
        description: str,
        area_sqm: float,
        rooms: str | None,
        floor: str | None,
        price_usd: int,
        price_uah: int,
        contact_telegram: str | None = None,
        contact_phone: str | None = None,
        has_generator: bool | None = None,
        has_inverter: bool | None = None,
        pet_friendly: bool | None = None,
        has_security: bool | None = None,
        has_pool: bool | None = None,
        media: list[dict[str, str | None]] | None = None,
    ) -> int:
        now = _utc_now()
        async with self._session() as db:
            prop_id = await db.insert_returning_id(
                """
                INSERT INTO properties (
                    deal_type, property_type, state_id, city_id, area_id, address,
                    title, description, area_sqm, rooms, floor,
                    price_usd, price_uah, contact_telegram, contact_phone,
                    has_generator, has_inverter, pet_friendly, has_security, has_pool,
                    views_count, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'active', ?, ?)
                """,
                (
                    deal_type,
                    property_type,
                    state_id,
                    city_id,
                    area_id,
                    address.strip() if address else None,
                    title.strip(),
                    description.strip(),
                    area_sqm,
                    rooms.strip() if rooms else None,
                    floor.strip() if floor else None,
                    price_usd,
                    price_uah,
                    contact_telegram.strip() if contact_telegram else None,
                    contact_phone.strip() if contact_phone else None,
                    (1 if has_generator else 0) if has_generator is not None else None,
                    (1 if has_inverter else 0) if has_inverter is not None else None,
                    (1 if pet_friendly else 0) if pet_friendly is not None else None,
                    (1 if has_security else 0) if has_security is not None else None,
                    (1 if has_pool else 0) if has_pool is not None else None,
                    now,
                    now,
                ),
            )
            if media:
                for idx, item in enumerate(media):
                    await db.execute(
                        """
                        INSERT INTO property_media (property_id, file_path, telegram_file_id, sort_order)
                        VALUES (?, ?, ?, ?)
                        """,
                        (prop_id, item["file_path"], item.get("telegram_file_id"), idx),
                    )
            return prop_id

    async def _attach_media(self, db: _DBSession, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not rows:
            return []
        prop_ids = [r["id"] for r in rows]
        placeholders = ",".join("?" for _ in prop_ids)
        media_rows = await db.fetchall(
            f"""
            SELECT id, property_id, file_path, telegram_file_id, sort_order
            FROM property_media
            WHERE property_id IN ({placeholders})
            ORDER BY sort_order ASC, id ASC
            """,
            prop_ids,
        )
        media_by_prop: dict[int, list[dict[str, Any]]] = {}
        for m in media_rows:
            media_by_prop.setdefault(m["property_id"], []).append(m)
        for r in rows:
            r["media"] = media_by_prop.get(r["id"], [])
        return rows

    async def get_property(self, prop_id: int) -> dict[str, Any] | None:
        async with self._session() as db:
            row = await db.fetchone(
                """
                SELECT p.*, s.name AS state_name, c.name AS city_name, a.name AS area_name
                FROM properties p
                JOIN states s ON s.id = p.state_id
                JOIN cities c ON c.id = p.city_id
                JOIN areas a ON a.id = p.area_id
                WHERE p.id = ?
                """,
                (prop_id,),
            )
            if not row:
                return None
            items = await self._attach_media(db, [row])
            return items[0]

    async def get_media_by_file_path(self, file_path: str) -> str | None:
        async with self._session() as db:
            row = await db.fetchone(
                """
                SELECT telegram_file_id
                FROM property_media
                WHERE file_path = ? AND telegram_file_id IS NOT NULL
                LIMIT 1
                """,
                (file_path,),
            )
            if row and row.get("telegram_file_id"):
                return str(row["telegram_file_id"])
            portrait = await db.fetchone(
                "SELECT value FROM profile_settings WHERE key = 'portrait_path'"
            )
            if portrait and portrait.get("value") == file_path:
                fid = await db.fetchone(
                    "SELECT value FROM profile_settings WHERE key = 'portrait_file_id'"
                )
                if fid and fid.get("value"):
                    return str(fid["value"])
            return None

    async def list_properties(
        self,
        *,
        deal_type: str | None = None,
        property_type: str | None = None,
        state_id: int | None = None,
        city_id: int | None = None,
        area_id: int | None = None,
        include_inactive: bool = False,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if not include_inactive:
            clauses.append("p.status = 'active'")
        if deal_type:
            clauses.append("p.deal_type = ?")
            params.append(deal_type)
        if property_type:
            clauses.append("p.property_type = ?")
            params.append(property_type)
        if state_id:
            clauses.append("p.state_id = ?")
            params.append(state_id)
        if city_id:
            clauses.append("p.city_id = ?")
            params.append(city_id)
        if area_id:
            clauses.append("p.area_id = ?")
            params.append(area_id)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT p.*, s.name AS state_name, c.name AS city_name, a.name AS area_name
            FROM properties p
            JOIN states s ON s.id = p.state_id
            JOIN cities c ON c.id = p.city_id
            JOIN areas a ON a.id = p.area_id
            {where_sql}
            ORDER BY p.id DESC
            LIMIT ?
        """
        params.append(limit)
        async with self._session() as db:
            rows = await db.fetchall(sql, params)
            return await self._attach_media(db, rows)

    async def update_property_price(self, prop_id: int, price_usd: int, price_uah: int) -> bool:
        async with self._session() as db:
            updated = await db.execute_rowcount(
                """
                UPDATE properties
                SET price_usd = ?, price_uah = ?, updated_at = ?
                WHERE id = ?
                """,
                (price_usd, price_uah, _utc_now(), prop_id),
            )
            return updated > 0

    async def update_property_status(self, prop_id: int, status: str) -> bool:
        async with self._session() as db:
            updated = await db.execute_rowcount(
                """
                UPDATE properties
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, _utc_now(), prop_id),
            )
            return updated > 0

    async def increment_property_views(self, prop_id: int) -> int:
        async with self._session() as db:
            await db.execute(
                "UPDATE properties SET views_count = views_count + 1 WHERE id = ?",
                (prop_id,),
            )
            row = await db.fetchone("SELECT views_count FROM properties WHERE id = ?", (prop_id,))
            return int(row["views_count"]) if row else 0

    async def get_total_views(self) -> int:
        async with self._session() as db:
            row = await db.fetchone("SELECT COALESCE(SUM(views_count), 0) AS total FROM properties")
            return int(row["total"]) if row else 0

    async def delete_property(self, prop_id: int) -> list[str]:
        async with self._session() as db:
            media_rows = await db.fetchall(
                "SELECT file_path FROM property_media WHERE property_id = ?",
                (prop_id,),
            )
            file_paths = [r["file_path"] for r in media_rows]
            await db.execute("DELETE FROM properties WHERE id = ?", (prop_id,))
            return file_paths

    # ---------- Profile / Bio ----------

    async def get_profile(self) -> dict[str, str]:
        async with self._session() as db:
            rows = await db.fetchall("SELECT key, value FROM profile_settings")
            return {r["key"]: r["value"] for r in rows}

    async def set_profile_field(self, key: str, value: str) -> None:
        async with self._session() as db:
            await db.execute(
                """
                INSERT INTO profile_settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    async def set_profile_defaults(self, defaults: dict[str, str]) -> None:
        async with self._session() as db:
            for key, value in defaults.items():
                await db.execute(
                    "INSERT INTO profile_settings (key, value) VALUES (?, ?) ON CONFLICT DO NOTHING",
                    (key, value),
                )

    async def get_usd_uah_rate(self, fallback: float = 41.5) -> float:
        profile = await self.get_profile()
        raw = profile.get("usd_uah_rate", "")
        try:
            return float(raw) if raw else fallback
        except ValueError:
            return fallback

    # ---------- Subscribers (Free VIP Alerts) ----------

    async def set_subscriber(
        self,
        user_id: int,
        username: str | None,
        full_name: str | None,
        is_active: bool,
    ) -> None:
        async with self._session() as db:
            await db.execute(
                """
                INSERT INTO subscribers (user_id, username, full_name, is_active, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    full_name = excluded.full_name,
                    is_active = excluded.is_active
                """,
                (user_id, username, full_name, 1 if is_active else 0, _utc_now()),
            )

    async def is_subscriber(self, user_id: int) -> bool:
        async with self._session() as db:
            row = await db.fetchone(
                "SELECT is_active FROM subscribers WHERE user_id = ?",
                (user_id,),
            )
            return bool(row and row["is_active"] == 1)

    async def list_active_subscribers(self) -> list[int]:
        async with self._session() as db:
            rows = await db.fetchall("SELECT user_id FROM subscribers WHERE is_active = 1")
            return [int(r["user_id"]) for r in rows]

    async def count_active_subscribers(self) -> int:
        async with self._session() as db:
            row = await db.fetchone("SELECT COUNT(*) AS cnt FROM subscribers WHERE is_active = 1")
            return int(row["cnt"]) if row else 0

    # ---------- Inquiries ----------

    async def create_inquiry(
        self,
        *,
        property_id: int | None,
        user_id: int | None,
        username: str | None,
        full_name: str | None,
        contact_info: str,
        note: str | None = None,
    ) -> int:
        async with self._session() as db:
            return await db.insert_returning_id(
                """
                INSERT INTO inquiries (property_id, user_id, username, full_name, contact_info, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (property_id, user_id, username, full_name, contact_info, note, _utc_now()),
            )

    async def count_properties(self) -> int:
        async with self._session() as db:
            row = await db.fetchone("SELECT COUNT(*) AS cnt FROM properties")
            return int(row["cnt"]) if row else 0

    # ---------- Persistent FSM Storage ----------

    async def get_fsm_state(self, storage_key: str) -> str | None:
        async with self._session() as db:
            row = await db.fetchone(
                "SELECT state FROM bot_fsm_state WHERE storage_key = ?",
                (storage_key,),
            )
            return row["state"] if row else None

    async def set_fsm_state(self, storage_key: str, state: str | None) -> None:
        async with self._session() as db:
            await db.execute(
                """
                INSERT INTO bot_fsm_state (storage_key, state, data_json)
                VALUES (?, ?, '{}')
                ON CONFLICT(storage_key) DO UPDATE SET state = excluded.state
                """,
                (storage_key, state),
            )
            if state is None:
                await db.execute(
                    "DELETE FROM bot_fsm_state WHERE storage_key = ? AND state IS NULL AND data_json = '{}'",
                    (storage_key,),
                )

    async def get_fsm_data_json(self, storage_key: str) -> str:
        async with self._session() as db:
            row = await db.fetchone(
                "SELECT data_json FROM bot_fsm_state WHERE storage_key = ?",
                (storage_key,),
            )
            return str(row["data_json"]) if row and row.get("data_json") else "{}"

    async def set_fsm_data_json(self, storage_key: str, data_json: str) -> None:
        async with self._session() as db:
            await db.execute(
                """
                INSERT INTO bot_fsm_state (storage_key, state, data_json)
                VALUES (?, NULL, ?)
                ON CONFLICT(storage_key) DO UPDATE SET data_json = excluded.data_json
                """,
                (storage_key, data_json),
            )
            if data_json == "{}":
                await db.execute(
                    "DELETE FROM bot_fsm_state WHERE storage_key = ? AND state IS NULL AND data_json = '{}'",
                    (storage_key,),
                )


from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    async def _connect(self) -> aiosqlite.Connection:
        conn = await aiosqlite.connect(self.db_path)
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    async def init_db(self) -> None:
        conn = await self._connect()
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

                CREATE INDEX IF NOT EXISTS idx_properties_filters
                    ON properties(status, deal_type, property_type, state_id, city_id, area_id);
                """
            )
            # Safe migrations for existing databases
            cur = await conn.execute("PRAGMA table_info(properties)")
            cols = {row["name"] for row in await cur.fetchall()}
            if "address" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN address TEXT")
            if "views_count" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN views_count INTEGER NOT NULL DEFAULT 0")
            if "contact_telegram" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN contact_telegram TEXT")
            if "contact_phone" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN contact_phone TEXT")
            if "has_generator" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN has_generator INTEGER")
            if "has_inverter" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN has_inverter INTEGER")
            if "pet_friendly" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN pet_friendly INTEGER")
            if "has_security" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN has_security INTEGER")
            if "has_pool" not in cols:
                await conn.execute("ALTER TABLE properties ADD COLUMN has_pool INTEGER")

            # Migrate CHECK constraint if 'office' is missing in existing table definition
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
        conn = await self._connect()
        try:
            await conn.execute("INSERT OR IGNORE INTO states (name) VALUES (?)", (clean,))
            await conn.commit()
            cur = await conn.execute("SELECT id FROM states WHERE name = ?", (clean,))
            row = await cur.fetchone()
            return int(row["id"])
        finally:
            await conn.close()

    async def get_or_create_city(self, state_id: int, name: str) -> int:
        clean = name.strip()
        conn = await self._connect()
        try:
            await conn.execute(
                "INSERT OR IGNORE INTO cities (state_id, name) VALUES (?, ?)",
                (state_id, clean),
            )
            await conn.commit()
            cur = await conn.execute(
                "SELECT id FROM cities WHERE state_id = ? AND name = ?",
                (state_id, clean),
            )
            row = await cur.fetchone()
            return int(row["id"])
        finally:
            await conn.close()

    async def get_or_create_area(self, city_id: int, name: str) -> int:
        clean = name.strip()
        conn = await self._connect()
        try:
            await conn.execute(
                "INSERT OR IGNORE INTO areas (city_id, name) VALUES (?, ?)",
                (city_id, clean),
            )
            await conn.commit()
            cur = await conn.execute(
                "SELECT id FROM areas WHERE city_id = ? AND name = ?",
                (city_id, clean),
            )
            row = await cur.fetchone()
            return int(row["id"])
        finally:
            await conn.close()

    async def list_states(self, only_with_active: bool = False) -> list[dict[str, Any]]:
        conn = await self._connect()
        try:
            if only_with_active:
                sql = """
                    SELECT DISTINCT s.id, s.name
                    FROM states s
                    JOIN properties p ON p.state_id = s.id AND p.status = 'active'
                    ORDER BY s.name
                """
            else:
                sql = "SELECT id, name FROM states ORDER BY name"
            cur = await conn.execute(sql)
            return [dict(r) for r in await cur.fetchall()]
        finally:
            await conn.close()

    async def list_cities(self, state_id: int, only_with_active: bool = False) -> list[dict[str, Any]]:
        conn = await self._connect()
        try:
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
            cur = await conn.execute(sql, (state_id,))
            return [dict(r) for r in await cur.fetchall()]
        finally:
            await conn.close()

    async def list_areas(self, city_id: int, only_with_active: bool = False) -> list[dict[str, Any]]:
        conn = await self._connect()
        try:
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
            cur = await conn.execute(sql, (city_id,))
            return [dict(r) for r in await cur.fetchall()]
        finally:
            await conn.close()

    async def get_locations_tree(self) -> list[dict[str, Any]]:
        conn = await self._connect()
        try:
            states = [dict(r) for r in await (await conn.execute("SELECT id, name FROM states ORDER BY name")).fetchall()]
            cities = [dict(r) for r in await (await conn.execute("SELECT id, state_id, name FROM cities ORDER BY name")).fetchall()]
            areas = [dict(r) for r in await (await conn.execute("SELECT id, city_id, name FROM areas ORDER BY name")).fetchall()]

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
        finally:
            await conn.close()

    async def get_location_names(self, state_id: int, city_id: int, area_id: int) -> dict[str, str]:
        conn = await self._connect()
        try:
            cur = await conn.execute(
                """
                SELECT s.name AS state_name, c.name AS city_name, a.name AS area_name
                FROM states s
                JOIN cities c ON c.state_id = s.id
                JOIN areas a ON a.city_id = c.id
                WHERE s.id = ? AND c.id = ? AND a.id = ?
                """,
                (state_id, city_id, area_id),
            )
            row = await cur.fetchone()
            return dict(row) if row else {"state_name": "", "city_name": "", "area_name": ""}
        finally:
            await conn.close()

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
        conn = await self._connect()
        try:
            cur = await conn.execute(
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
            prop_id = int(cur.lastrowid)
            if media:
                for idx, item in enumerate(media):
                    await conn.execute(
                        """
                        INSERT INTO property_media (property_id, file_path, telegram_file_id, sort_order)
                        VALUES (?, ?, ?, ?)
                        """,
                        (prop_id, item["file_path"], item.get("telegram_file_id"), idx),
                    )
            await conn.commit()
            return prop_id
        finally:
            await conn.close()

    async def _attach_media(self, conn: aiosqlite.Connection, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not rows:
            return []
        prop_ids = [r["id"] for r in rows]
        placeholders = ",".join("?" for _ in prop_ids)
        cur = await conn.execute(
            f"""
            SELECT id, property_id, file_path, telegram_file_id, sort_order
            FROM property_media
            WHERE property_id IN ({placeholders})
            ORDER BY sort_order ASC, id ASC
            """,
            prop_ids,
        )
        media_by_prop: dict[int, list[dict[str, Any]]] = {}
        for m in await cur.fetchall():
            media_by_prop.setdefault(m["property_id"], []).append(dict(m))
        for r in rows:
            r["media"] = media_by_prop.get(r["id"], [])
        return rows

    async def get_property(self, prop_id: int) -> dict[str, Any] | None:
        conn = await self._connect()
        try:
            cur = await conn.execute(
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
            row = await cur.fetchone()
            if not row:
                return None
            items = await self._attach_media(conn, [dict(row)])
            return items[0]
        finally:
            await conn.close()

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
        conn = await self._connect()
        try:
            cur = await conn.execute(sql, params)
            rows = [dict(r) for r in await cur.fetchall()]
            return await self._attach_media(conn, rows)
        finally:
            await conn.close()

    async def update_property_price(self, prop_id: int, price_usd: int, price_uah: int) -> bool:
        conn = await self._connect()
        try:
            cur = await conn.execute(
                """
                UPDATE properties
                SET price_usd = ?, price_uah = ?, updated_at = ?
                WHERE id = ?
                """,
                (price_usd, price_uah, _utc_now(), prop_id),
            )
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def update_property_status(self, prop_id: int, status: str) -> bool:
        conn = await self._connect()
        try:
            cur = await conn.execute(
                """
                UPDATE properties
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, _utc_now(), prop_id),
            )
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def increment_property_views(self, prop_id: int) -> int:
        conn = await self._connect()
        try:
            await conn.execute(
                "UPDATE properties SET views_count = views_count + 1 WHERE id = ?",
                (prop_id,),
            )
            await conn.commit()
            cur = await conn.execute("SELECT views_count FROM properties WHERE id = ?", (prop_id,))
            row = await cur.fetchone()
            return int(row["views_count"]) if row else 0
        finally:
            await conn.close()

    async def get_total_views(self) -> int:
        conn = await self._connect()
        try:
            cur = await conn.execute("SELECT COALESCE(SUM(views_count), 0) AS total FROM properties")
            row = await cur.fetchone()
            return int(row["total"]) if row else 0
        finally:
            await conn.close()

    async def delete_property(self, prop_id: int) -> list[str]:
        conn = await self._connect()
        try:
            cur = await conn.execute(
                "SELECT file_path FROM property_media WHERE property_id = ?",
                (prop_id,),
            )
            file_paths = [r["file_path"] for r in await cur.fetchall()]
            await conn.execute("DELETE FROM properties WHERE id = ?", (prop_id,))
            await conn.commit()
            return file_paths
        finally:
            await conn.close()

    # ---------- Profile / Bio ----------

    async def get_profile(self) -> dict[str, str]:
        conn = await self._connect()
        try:
            cur = await conn.execute("SELECT key, value FROM profile_settings")
            return {r["key"]: r["value"] for r in await cur.fetchall()}
        finally:
            await conn.close()

    async def set_profile_field(self, key: str, value: str) -> None:
        conn = await self._connect()
        try:
            await conn.execute(
                """
                INSERT INTO profile_settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def set_profile_defaults(self, defaults: dict[str, str]) -> None:
        conn = await self._connect()
        try:
            for key, value in defaults.items():
                await conn.execute(
                    "INSERT OR IGNORE INTO profile_settings (key, value) VALUES (?, ?)",
                    (key, value),
                )
            await conn.commit()
        finally:
            await conn.close()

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
        conn = await self._connect()
        try:
            await conn.execute(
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
            await conn.commit()
        finally:
            await conn.close()

    async def is_subscriber(self, user_id: int) -> bool:
        conn = await self._connect()
        try:
            cur = await conn.execute(
                "SELECT is_active FROM subscribers WHERE user_id = ?",
                (user_id,),
            )
            row = await cur.fetchone()
            return bool(row and row["is_active"] == 1)
        finally:
            await conn.close()

    async def list_active_subscribers(self) -> list[int]:
        conn = await self._connect()
        try:
            cur = await conn.execute("SELECT user_id FROM subscribers WHERE is_active = 1")
            return [int(r["user_id"]) for r in await cur.fetchall()]
        finally:
            await conn.close()

    async def count_active_subscribers(self) -> int:
        conn = await self._connect()
        try:
            cur = await conn.execute("SELECT COUNT(*) AS cnt FROM subscribers WHERE is_active = 1")
            row = await cur.fetchone()
            return int(row["cnt"]) if row else 0
        finally:
            await conn.close()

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
        conn = await self._connect()
        try:
            cur = await conn.execute(
                """
                INSERT INTO inquiries (property_id, user_id, username, full_name, contact_info, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (property_id, user_id, username, full_name, contact_info, note, _utc_now()),
            )
            await conn.commit()
            return int(cur.lastrowid)
        finally:
            await conn.close()

    async def count_properties(self) -> int:
        conn = await self._connect()
        try:
            cur = await conn.execute("SELECT COUNT(*) AS cnt FROM properties")
            row = await cur.fetchone()
            return int(row["cnt"]) if row else 0
        finally:
            await conn.close()

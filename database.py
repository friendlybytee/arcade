from datetime import datetime
from pathlib import Path
import sqlite3

import config
from entities import Record


class RecordsDB:
    def __init__(self, db_path: Path | str | None = None) -> None:
        base_dir = Path(__file__).resolve().parent
        self.db_path = Path(db_path) if db_path is not None else base_dir / "records.db"
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    score INTEGER NOT NULL,
                    survival_time REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def save_record(self, score: int, survival_time: float) -> bool:
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self._connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO records (score, survival_time, created_at)
                VALUES (?, ?, ?)
                """,
                (int(score), float(survival_time), created_at),
            )
            inserted_id = cur.lastrowid

            conn.execute(
                """
                DELETE FROM records
                WHERE id NOT IN (
                    SELECT id
                    FROM records
                    ORDER BY score DESC, survival_time DESC, id ASC
                    LIMIT ?
                )
                """,
                (config.MAX_RECORDS,),
            )

            row = conn.execute(
                "SELECT 1 FROM records WHERE id = ?",
                (inserted_id,),
            ).fetchone()
            conn.commit()
            return row is not None
        finally:
            conn.close()

    def get_top_records(self, limit: int = config.MAX_RECORDS) -> list[Record]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT id, score, survival_time, created_at
                FROM records
                ORDER BY score DESC, survival_time DESC, id ASC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
            return [
                Record(
                    id=int(row[0]),
                    score=int(row[1]),
                    survival_time=float(row[2]),
                    created_at=str(row[3]),
                )
                for row in rows
            ]
        finally:
            conn.close()

    def get_best_score(self) -> int:
        conn = self._connect()
        try:
            row = conn.execute("SELECT MAX(score) FROM records").fetchone()
            if row is None or row[0] is None:
                return 0
            return int(row[0])
        finally:
            conn.close()

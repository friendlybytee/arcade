from datetime import datetime
from pathlib import Path

import config
from entities import Record


# временная заглушка базы рекордов в памяти для этапа 1
class RecordsDB:
    def __init__(self, db_path: Path | None = None) -> None:
        base_dir = Path(__file__).resolve().parent
        self.db_path = Path(db_path) if db_path is not None else base_dir / "records.db"
        self._records: list[Record] = []
        self._next_id = 1

    def save_record(self, score: int, survival_time: float) -> bool:
        record = Record(
            id=self._next_id,
            score=int(score),
            survival_time=float(survival_time),
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        self._next_id += 1
        self._records.append(record)
        self._records.sort(key=lambda r: (-r.score, -r.survival_time, r.id))
        self._records = self._records[: config.MAX_RECORDS]
        return any(r.id == record.id for r in self._records)

    def get_top_records(self, limit: int = config.MAX_RECORDS) -> list[Record]:
        return list(self._records[:limit])

    def get_best_score(self) -> int:
        if not self._records:
            return 0
        return self._records[0].score

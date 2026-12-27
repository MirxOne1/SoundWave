"""Доповнення каталогу першої версії SoundWave."""
import sqlite3
from pathlib import Path
from time import time_ns

ROOT = Path(__file__).resolve().parent


def extend(conn):
    source = sqlite3.connect(":memory:")
    try:
        for file in ("schema.sql", "demo.sql"):
            source.executescript((ROOT / file).read_text(encoding="utf8"))
        fields = "name, category, price, description, specs"
        rows = source.execute(f"SELECT {fields} FROM products WHERE id > 4")
        with conn:
            for row in rows:
                conn.execute(f"INSERT INTO products({fields}) SELECT ?,?,?,?,? "
                             "WHERE NOT EXISTS (SELECT 1 FROM products WHERE name=?)",
                             (*row, row[0]))
    finally:
        source.close()


if __name__ == "__main__":
    path = ROOT / "instance" / "store.db"
    if not path.exists():
        raise SystemExit("Run python -m flask --app app demo first")
    db = sqlite3.connect(path)
    backup = sqlite3.connect(path.with_name(f"backup-{time_ns()}.db"))
    db.backup(backup)
    backup.close()
    extend(db)
    print("Products:", db.execute("SELECT count(*) FROM products").fetchone()[0])
    db.close()

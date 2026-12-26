"""
db.py - the dashboard's ONLY data access layer.

The dashboard runs the project's own analytical queries, unchanged, from sql/scripts.sql
(labelled R1 ... R8) against PostgreSQL every time the page runs.
No CSV is read here and no extra query is written for the dashboard.

Connection: DATABASE_URL, or the standard libpq variables (PGHOST, PGPORT, PGUSER,
PGPASSWORD, PGDATABASE), read from the .env file in the project root.
"""
import os
import re
from decimal import Decimal
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_FILE = ROOT / "sql" / "scripts.sql"
load_dotenv(ROOT / ".env", override=True)

_MARKER = re.compile(r"(?m)^--\s*(R\d+):")


def _connect() -> psycopg.Connection:
    return psycopg.connect(os.getenv("DATABASE_URL", ""), connect_timeout=5)


def get_sql(label: str) -> str:
    """Text of query <label> (e.g. 'R1') exactly as written in sql/scripts.sql."""
    text = SCRIPTS_FILE.read_text(encoding="utf-8")
    marks = list(_MARKER.finditer(text))
    for i, m in enumerate(marks):
        if m.group(1) == label:
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            return text[m.start():end].strip()
    raise KeyError(f"{label} not found in {SCRIPTS_FILE}")


def run_script(label: str) -> pd.DataFrame:
    """Execute analytical query <label> from sql/scripts.sql and return its result."""
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(get_sql(label))
            cols = [c.name for c in cur.description]
            df = pd.DataFrame(cur.fetchall(), columns=cols)
    # PostgreSQL NUMERIC arrives as Decimal -> float for Plotly / pandas
    for c in df.columns:
        if df[c].dtype == object and df[c].map(lambda v: isinstance(v, Decimal)).any():
            df[c] = df[c].astype(float)
    return df


def check_connection():
    """None if PostgreSQL is reachable, otherwise the error message."""
    try:
        with _connect() as conn:
            conn.execute("SELECT 1")
        return None
    except Exception as exc:  # noqa: BLE001
        return str(exc)

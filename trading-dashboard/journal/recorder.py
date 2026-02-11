"""매매일지 저장/조회 (SQLite)."""

import sqlite3
from datetime import datetime
from pathlib import Path

from journal.models import JournalEntry

DB_PATH = Path(__file__).parent.parent / "data" / "journal.db"


def _get_conn() -> sqlite3.Connection:
    """DB 연결 (없으면 테이블 자동 생성)."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS journal (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp       TEXT NOT NULL,
            stock_code      TEXT NOT NULL,
            stock_name      TEXT NOT NULL,
            reference_line  REAL,
            reference_type  TEXT,
            breakout_met    INTEGER,
            volume_ok       INTEGER,
            close_above     INTEGER,
            decision        TEXT,
            result          TEXT,
            followed_rules  INTEGER,
            notes           TEXT
        )
    """)
    conn.commit()
    return conn


def save_entry(entry: JournalEntry) -> int:
    """기록 저장. 저장된 ID 반환."""
    conn = _get_conn()
    cursor = conn.execute(
        """
        INSERT INTO journal
            (timestamp, stock_code, stock_name, reference_line,
             reference_type, breakout_met, volume_ok, close_above,
             decision, result, followed_rules, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            entry.timestamp.isoformat(),
            entry.stock_code,
            entry.stock_name,
            entry.reference_line,
            entry.reference_type,
            int(entry.breakout_met),
            int(entry.volume_ok),
            int(entry.close_above),
            entry.decision,
            entry.result,
            int(entry.followed_rules),
            entry.notes,
        ),
    )
    conn.commit()
    entry_id = cursor.lastrowid
    conn.close()
    return entry_id


def load_entries(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    stock_code: str | None = None,
) -> list[JournalEntry]:
    """기록 조회."""
    conn = _get_conn()
    query = "SELECT * FROM journal WHERE 1=1"
    params: list = []

    if date_from:
        query += " AND timestamp >= ?"
        params.append(date_from.isoformat())
    if date_to:
        query += " AND timestamp <= ?"
        params.append(date_to.isoformat())
    if stock_code:
        query += " AND stock_code = ?"
        params.append(stock_code)

    query += " ORDER BY timestamp DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    entries = []
    for row in rows:
        entries.append(
            JournalEntry(
                id=row[0],
                timestamp=datetime.fromisoformat(row[1]),
                stock_code=row[2],
                stock_name=row[3],
                reference_line=row[4],
                reference_type=row[5],
                breakout_met=bool(row[6]),
                volume_ok=bool(row[7]),
                close_above=bool(row[8]),
                decision=row[9],
                result=row[10],
                followed_rules=bool(row[11]),
                notes=row[12],
            )
        )
    return entries


def get_stats(entries: list[JournalEntry]) -> dict:
    """매매일지 통계."""
    if not entries:
        return {
            "total": 0,
            "entries_count": 0,
            "pass_count": 0,
            "win_count": 0,
            "loss_count": 0,
            "win_rate": 0.0,
            "rules_followed_rate": 0.0,
        }

    total = len(entries)
    entries_made = [e for e in entries if e.decision == "진입"]
    passes = [e for e in entries if e.decision == "패스"]
    wins = [e for e in entries_made if e.result == "1R 도달"]
    losses = [e for e in entries_made if e.result == "손절"]
    rules_ok = [e for e in entries if e.followed_rules]

    return {
        "total": total,
        "entries_count": len(entries_made),
        "pass_count": len(passes),
        "win_count": len(wins),
        "loss_count": len(losses),
        "win_rate": len(wins) / len(entries_made) * 100 if entries_made else 0.0,
        "rules_followed_rate": len(rules_ok) / total * 100 if total else 0.0,
    }

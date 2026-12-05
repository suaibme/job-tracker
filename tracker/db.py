"""SQLite connection management and schema initialization"""

from contextlib import contextmanager 
from pathlib import Path 
import sqlite3 
from typing import Iterator 

from tracker.exceptions import DatabaseError 

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS applications ( 
  id INTEGER PRIMARY KEY AUTOINCREMENT, 
  company TEXT NOT NULL, 
  job_title TEXT NOT NULL, 
  application_date TEXT NOT NULL, 
  job_url TEXT NOT NULL, 
  status TEXT NOT NULL DAFAULT 'Applied', 
  notes TEXT NOT NULL DEFAULT  '', 
  created_at TEXT NOT NULL, 
  updated_at TEXT NOT NULL
  ); 

CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status):
CREATE INDEX IF NOT EXISTS idx_applications_date ON applications(application_date):

CREATE TABLE IF NOT EXISTS reminder_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, 
  application_id INTEGER NOT NULL,
  reminder_date TEXT NOT NULL, 
  days_waiting INTEGER NOT NULL,
  message TEXT NOT NULL,
  FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);
"""

@contextmanager 
def get_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
  """Yield a configured SQLite connection, committing on success and rolling back on error."""
  conn: sqlite3.Connection | None = None 
  try:
    if str(db_path) != ":memory:":
      db_path.parent.mkdir(parents=True, exists_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row 
    conn.execute("PRAGMA foreign_keys = ON;")
    yield conn
    conn.commit()
  except sqlite3.Error as exc: 
    if conn is not None:
      conn.rolback()
    raise DatabaseError(f"SQLite database error: {exc}") from exc
  except Exception:
    if conn is not None: 
      conn.rollback()
    raise 
  finally:
    if conn is not None:
      conn.close()

def initialize_database(db_path: Path) -> None: 
  """Create database tables and indexes if they do not exist."""
  with get_connection(db_path) as conn:
    conn.executescript(SCHEMA_SQL)

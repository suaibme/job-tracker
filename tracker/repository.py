"""Database repository for CRUD operations, search, and filtering"""

from datetime import datetime, timezone 
import sqlite3 
from typing import List, Optional 

from tracker.exceptions import ApplicationNotFoundError, DatabaseError
from tracker.models import JobApplication, normalize_status 

def _now_timestamp() -> str: 
  return datetime.now(timezone.utc).isoformat(timespec="seconds")

def add_application(conn: sqlite3.Connection, app: JobApplication) -> JobApplication:
  """Insert a validated JobApplication into SQLite and return it with its now ID."""
  now = _now_timestamp()
  try:
    cursor = conn.execute(
      """
    INSERT INTO applications (
      company, job_title, application_date, job_url, status, notes, created_at, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
    """,
    (
      app.company,
      app.job_title,
      app.application_date,
      app.job_url,
      app.status,
      app.notes,
      now,
      now
      ),
    )
    app.id = cursor.lastrowid 
    app.created_at = now 
    app.updated_at = now
    return app 
  except sqlite3.Error as exc: 
    raise DatabaseError(f"Failed to insert application: {exc}") from exc 

def get_application_by_id(conn: sqlite3.Connection, app_id: int) -> JobApplication:
  """Fetch a single application by primary key ID or raise ApplicationNotFoundError."""
  row = conn.execute("SELECT * FROM applications WHERE id = ?;", (app_id,)).fetchone()
  if row is None:
    raise ApplicationNotFoundError(f"No job application found with ID {app_id}.")
  return JobApplication.from_row(row)

def list_applications(
    conn: sqlite3.Connection,
    status: Optional[str] = None,
    order_by_newest: bool = True,
) -> List[JobApplication]:
  """List applications, optionally filtered by status."""
  direction = "DESC" if order_by_newest else "ASC"
  if status:
    valid_status = normalize_status(status)
    rows = conn.execute(
      f"SELECT * FROM applications WHERE status = ? ORDER BY application_date {direction}, id {direction};",
      (valid_status,),
    ).fetchall()
  else:
    rows = conn.execute(
      f"SELECT * FROM applications ORDER BY application_date {direction}, id {direction};"
    ).fetchall()
  return [JobApplication.from_row(r) for r in rows]

def update_application_status(
    conn: sqlite3.Connection,
    app_id: int,
    new_status: str,
    notes: Optional[str] = None,
) -> JobApplication:
    """Update an application's status (and optionally append/replace notes)."""
    existing = get_application_by_id(conn, app_id)
    normalized = normalize_status(new_status)
    now = _now_timestamp()
    updated_notes = existing.notes if notes is None else notes.strip()

    conn.execute(
      """
      UPDATE applications
      SET status = ?, notes = ?, updated_at = ?
      WHERE id = ?;
      """,
      (normalized, updated_notes, now, app_id),
    )
    return get_application_by_id(conn, app_id)

def delete_application(conn: sqlite3.Connection, app_id: int) -> None:
  """Delete an application by ID raising ApplicationNotFoundError if missing."""
  get_application_by_id(conn, app_id)
  conn.execute("DELETE FROM applications WHERE id = ?;", (app_id,))

def search_applications(
  conn: sqlite3.Connection,
  keyword: str,
  status: Optional[str] = None, 
) -> List[JobApplication]:
  """Search applications matching keyword in company, job_title, or notes."""
  term = (keyword or "").strip()
  escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
  pattern = f"%{escaped}%" 

  if status:
    valid_status = normalize_status(status)
    rows = conn.execute(
      """
      SELECT * FROM applications
      WHERE status = ?
        AND (
          company LIKE ? ESCAPE '\\'
            OR job_title LIKE ? ESCAPE '\\'
            OR notes LIKE ? ESCAPE '\\'
            )
      ORDER BY application_date DESC, id DESC;
      """, 
      (valid_status, pattern, pattern, pattern),
    ).fetchall()

  else: 
    rows = conn.execute(
      """
      SELECT * FROM applications
      WHERE company LIKE ? ESCAPE '\\'
        OR job_title LIKE ? ESCAPE '\\'
        OR notes LIKE ? ESCAPE '\\'
      ORDER BY application_date DESC, id DESC;
      """,
      (pattern, pattern, pattern),
    ).fetchall()
  return [JobApplication.from_row(r) for r in rows]

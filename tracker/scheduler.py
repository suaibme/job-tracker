"""Scheduled reminder checks and reminder history persistence."""

from datetime import date 
import logging
import sqlite3 
import time 
from typing import Any, Dict, List, Optional 

from tracker.analytics import generate_follow_up_reminders 

from tracker.config import DEFAULT_STALE_DAYS

logger = logging.getLogger("tracker.scheduler")

def record_reminders(
    conn: sqlite3.Connection, 
    reminders: List[Dict[str, Any]],
    reminder_date: Optional[date] = None, 
) -> int:
  """Persist generated reminders to reminder_logs and return count saved."""
  stamp = (reminder_date or date.today()).isoformat()
  saved = 0 
  for item in reminders: 
    app_id = item.get("application_id")
    if app_id is None: 
      continue 
    conn.execute(
      """
      INSERT INTO reminder_logs (application_id, reminder_date, days_waiting, message)
      VALUES (?, ?, ?, ?);
      """, 
      (app_id, stamp, int(item["days_waiting"]), str(item["message"])),
    )
    saved += 1
  return saved 

def run_scheduled_check_once(
    conn: sqlite3.Connection, 
    stale_days: int = DEFAULT_STALE_DAYS, 
    persist_logs: bool = True,
    reference_date: Optional[date] = None, 
) -> List[Dict[str, Any]]: 
  """Run one reminder check cycle and log results."""
  reminders = generate_follow_up_reminders(
    conn, stale_days=stale_days, reference_date=reference_date
  )
  if persist_logs and reminders:
    saved = record_reminders(conn, reminders, reference_date=reference_date)
    logger.info("Scheduled check recorded %d reminder(s) (stale_days=%d).", saved, stale_days)
  else:
    logger.info("Scheduled check found %d stale application(s).", len(reminders))
  return reminders 

def run_scheduler_loop(
    conn_factory: Any,
    interval_seconds: float = 3600.0,
    stale_days: int = DEFAULT_STALE_DAYS,
    max_runs: int = 0,
) -> None: 
  """Run reminder checks repeatedly every 'interval_seconds' untile stopped or max_runs hit."""
  runs = 0
  try:
    while True:
      with conn_factory() as conn: 
        reminders = run_scheduled_check_once(conn, stale_days=stale_days, persist_logs=True)
        for r in reminders: 
          print(f"[REMINDER] {r['message']}")
      runs += 1
      if max_runs > 0 and runs >= max_runs:
        break 
      sleep_for = max(0.1, float(interval_seconds))
      time.sleep(sleep_for)
  except KeyboardInterrupt:
    logger.info("Scheduler loop stopped by user after %d run(s).", runs)
    print("\nScheduler stopped.")
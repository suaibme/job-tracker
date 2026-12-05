"""Waiting-period calculations, follow-up reminders, and weekly reports."""

from collections import Counter
from datetime import date, timedelta 
import sqlite3
from typing import Any, Dict, List, Optional 

from tracker.config import DEFAULT_STALE_DAYS, VALID_STATUSES 
from tracker.models import JobApplication 
from tracker.repository import list_applications 

def days_since_application(application_date_str: str, reference_date: Optional[date] = None) -> int:
  """Calculate elapsed days between application_date_str (YYYY-MM-DD) and reference_date."""
  ref = reference_date or date.today()
  app_date = date.fromisoformat(application_date_str) 
  return max(0, (ref - app_date).days) 

def find_stale_applications(
    conn: sqlite3.Connection,
    stale_days: int = DEFAULT_STALE_DAYS, 
    reference_date: Optional[date] = None,
) -> List[Dict[str, Any]]: 
  """Return active 'Applied' applications waiting at least 'stale_days' with no respons."""
  ref = reference_date or date.today()
  threshold = max(0, int(stale_days)) 
  applied_apps: List[JobApplication] = list_applications(conn, status="Applied", order_by_newest=False)

  stale_items: List[Dict[str, Any]] = []
  for app in applied_apps: 
    waited = days_since_application(app.application_date, reference_date=ref)
    if waited >= threshold:
      stale_items.append({
        "application": app,
        "days_waiting": waited,
      })

    stale_items.sort(key=lambda item: item["days_waiting"], reverse=True)
    return stale_items 

def generate_follow_up_reminders(
    conn: sqlite3.Connection, 
    stale_days: int = DEFAULT_STALE_DAYS, 
    reference_date: Optional[date] = None, 
  ) -> List[Dict[str, Any]]: 
    """Build actionable follow-up reminder records for stale applications."""
    stale_entries = find_stale_applications(conn, stale_days=stale_days, reference_date=reference_date)
    reminders: List[Dict[str, Any]] = []

    for entry in stale_entries:
      app: JobApplication = entry["application"]
      waited: int = entry["days_waiting"]
      msg = (
        f"Follow up with {app.company} regarding '{app.job_title}' "
        f"(applied {app.application_date}, {waited} days ago: URL: {app.job_url})"
      )
      reminders.append({
        "application_id": app.id,
        "company": app.company,
        "job_title": app.job_title, 
        "application_date": app.application_date, 
        "days_waiting": waited, 
        "job_url": app.job_url,
        "message": msg,
      })
    return reminders

def generate_weekly_report(
    conn: sqlite3.Connection, 
    days: int = 7, 
    reference_date: Optional[date] = None,
    stale_days: int = DEFAULT_STALE_DAYS, 
) -> Dict[str, Any]:
    """Generate a summary report covering the last 'days' days plus status & stale counts."""
    ref = reference_date or date.today() 
    window_days = max(1, int(days))
    start_date = ref - timedelta(days=window_days - 1)

    all_apps = list_applications(conn, order_by_newest=True)
    recent_apps = [
       app for app in all_apps
       if start_date <= date.fromisoformat(app.application_date) <= ref
       ]
    status_counts: Dict[str, int] = {s: 0 for s in VALID_STATUSES}
    for s, cnt in Counter(app.status for app in all_apps).items():
       status_counts[s] = cnt 

    stale_entries = find_stale_applications(conn, stale_days=stale_days, reference_date=ref)

    return {
       "period_start": start_date.isoformat(),
       "period_end": ref.isoformat(), 
       "window_days": window_days, 
       "total_applications": len(all_apps), 
       "applications_in_period": len(recent_apps),
       "recent_applications": [a.to_dict() for a in recent_apps],
       "status_breakdown": status_counts, 
       "stale_count": len(stale_entries),
       "stale_days_threshold": stale_days,
      }

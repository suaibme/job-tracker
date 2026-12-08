#!/usr/bin/env python3 
"""Command-line interface for the Automated Job Application Tracker."""

import argparse 
import logging 
import sys 
from typing import List 

from tracker import __version__
from tracker.analytics import generate_follow_up_reminders, generate_weekly_report
from tracker.config import(
  DEFAULT_DB_PATH, 
  DEFAULT_EXPORT_DIR, 
  DEFAULT_LOG_PATH,
  DEFAULT_STALE_DAYS,
  TrackerConfig, 
  VALID_STATUSES,
)

from tracker.db import get_connection, initialize_database 
from tracker.exceptions import TrackerError
from tracker.exporters import export_applications_to_csv, export_weekly_report_html
from tracker.logging_setup import setup_logging 
from tracker.models import JobApplication 
from tracker.repository import (
  add_application,
  delete_application,
  list_applications,
  search_applications,
  update_application_status,
)
from tracker.scheduler import run_scheduled_check_once, run_scheduler_loop

SAMPLE_APPLICATIONS = [
  ("Paystack", "Backend Python Engineer", "2026-11-05", "https://paystack.com/careers/backend-py", "Applied", "Referred by former colleague"),
  ("Flutterwave", "Software Engineer, Core Payments", "2026-11-18", "https://fluterwave.com/careers/payments-eng", "Interview", "Technical screen scheduled"),
  ("Monzo", "Platform Engineer (Python/SQL)", "2026-11-10", "https://monzo.com/careers/platform-eng", "Applied", "Submitted via careers portal"),
  ("Stripe", "Backend Engineer, Billing", "2026-10-20", "https://stripe.com/jobs/billing-backend", "Tailored resume upload"),
  ("Linear", "Product Engineer", "2026-11-28", "https://linear.app/careers/product-eng", "Applied", "Tailored resume uploaded"),
]

def _print_apps(apps: List[JobApplication]) -> None: 
  if not apps: 
    print("No matching job applications found.")
    return 
  for app in apps: 
    print(
      f"[{app.id}] {app.company} - {app.job_title} | "
      f"Date: {app.application_date} | Status: {app.status} | URL: {app.job_url}"
    )
    if app.notes: 
      print(f"      Notes: {app.notes}")

def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(
    prog="job-tracker",
    description="Automated Job Application Tracker (SQLite + Standard Library).", 
  )
  parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
  parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Path to SQLite database")
  parser.add_argument("--log", default=str(DEFAULT_LOG_PATH), help="Path to log file")

  sub = parser.add_subparsers(dest="command", required=True) 

  sub.add_parser("seed", help="Insert realistic sample job applications")

  p_add = sub.add_parser("add", help="Add a new job application")
  p_add.add_argument("--company", required=True) 
  p_add.add_argument("--title", required=True)
  p_add.add_argument("--date", required=True, help="Application date (YYYY-MM-DD)")
  p_add.add_argument("--url", required=True, help="Job posting URL")
  p_add.add_argument("--status", default="Applied", choices=VALID_STATUSES)
  p_add.add_argument("--notes", default="")

  p_list = sub.add_parser("list", help="list job applications")
  p_list.add_argument("--status", choices=VALID_STATUSES, default=None)

  p_search = sub.add_parser("search", help="Search applications by keyword and/or status")
  p_search.add_argument("--keyword", default="")
  p_search.add_argument("--status", choices=VALID_STATUSES, default=None)

  p_upd = sub.add_parser("update", help="Update application status and/or notes")
  p_upd.add_argument("id", type=int)
  p_upd.add_argument("--status", required=True, choices=VALID_STATUSES)
  p_upd.add_argument("--notes", default=None)

  p_del = sub.add_parser("delete", help="Delete an application by ID")
  p_del.add_argument("id", type=int) 

  p_rem = sub.add_parser("reminders", help="Show follow-up reminders for stale applications")
  p_rem.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)
  p_rem.add_argument("--save-log", action="store_true")

  p_rep = sub.add_parser("report", help="Generate weekly application summary report")
  p_rep.add_argument("--days", type=int, default=7)
  p_rep.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)

  p_exp = sub.add_parser("export", help="Export applications to CSV and/or weekly report to HTML")
  p_exp.add_argument("--csv", default=None, help="Output CSV path")
  p_exp.add_argument("--html", default=None, help="Output HTML report path")
  p_exp.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)

  p_sched = sub.add_parser("schedule", help="Run scheduled reminder checks")
  p_sched.add_argument("--interval", type=float, default=3600.0, help="Seconds between runs")
  p_sched.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)
  p_sched.add_argument("--max-runs", type=int, default=1, help="Number of runs(0 = infinite)")

  return parser 

def main(argv: List[str] | None = None) -> int:
  parser = build_parser()
  args = parser.parse_args(argv) 
  cfg = TrackerConfig(db_path=args.db__class__(args.db) if hasattr(args.db, "__class__") else DEFAULT_DB_PATH)

  from pathlib import Path 
  db_path = Path(args.db)
  log_path = Path(args.log)

  logger = setup_logging(log_path)

  try:
    initialize_database(db_path)

    if args.command == "seed":
      with get_connection(db_path) as conn:
        for comp, title, dt, url, st, nts in SAMPLE_APPLICATIONS:
          add_application(conn, JobApplication(comp, title, dt, url, st, nts))
      print(f"Seeded {len(SAMPLE_APPLICATIONS)} sample applications into {db_path}.")
      return 0

    if args.command == "schedule":
      run_scheduler_loop(
        conn_factory=lambda: get_connection(db_path),
        interval_seconds=args.interval,
        stale_days=args.stale_days, 
        max_runs=args.max_runs, 
      )
      return 0
    
    with get_connection(db_path) as conn:
      if args.command == "add":
        created = add_application(
          conn,
          JobApplication(
            company=args.company,
            job_title=args.title,
            application_date=args.date, 
            job_url=args.url, 
            status=args.status,
            notes=args.notes, 
          ),
        )  
        print(f"Added application #{created.id}: {created.company} - {created.job_title}")

      elif args.command == "list":
        _print_apps(list_applications(conn, status=args.status))
      elif args.command == "search":
        _print_apps(search_applications(conn, keyword=args.keyword, status=args.status))
      elif args.command == "update":
        updated = update_application_status(conn, args.id, args.status, notes=args.notes)
        print(f"Updated application #{updated.id} -> {updated.status}")
      elif args.command == "delete": 
        delete_application(conn, args.id)
        print(f"Deleted application #{args.id}.")
      elif args.command == "reminders":
        rems = generate_follow_up_reminders(conn, stale_days=args.stale_days)
        if args.save_log and rems: 
          run_scheduled_check_once(conn, stale_days=args.stale_days, persis_logs=True)
        if not rems: 
          print("No stale applications needing follow-up.")
        for r in rems:
          print(f"- {r['message']}")
      elif args.command == "report":
        rep = generate_weekly_report(conn, days=args.days, stale_days=args.stale_days)
        print(f"Weekly Report ({rep['period_start']} to {rep['period_end']}):")
        print(f" New in last {rep['window_days']} days: {rep['applications_in_period']}")
        print(f" Total applications: {rep['total_applications']}")
        print(f" Stale (>= {rep['stale_days_threshold']}d): {rep['stale_count']}")
        print(f" Status breakdown:", rep["status_breakdown"])
      elif args.command == "export":
        apps = list_applications(conn)
        if args.csv:
          out_csv = export_applications_to_csv(apps, Path(args.csv))
          print(f"CSV exported to {out_csv}")
        if args.html:
          rep = generate_weekly_report(conn, days=args.days, stale_days=args.stale_days)
          out_html = export_weekly_report_html(rep, Path(args.html))
          print(f"HTML report exported to {out_html}") 
        if not args.csv and not args.html: 
          default_csv = DEFAULT_EXPORT_DIR / "applications.csv"
          export_applications_to_csv(apps, default_csv)
          print(f"CSV exported to {default_csv}")
      return 0
  except TrackerError as exc:
    logger.error("Tracker error: %s", exc)
    print(f"Error: {exc}", file=sys.stderr)
    return 1
  except Exception as exc:
    logger.exception("Unexpected error: %s", exc)
    print(f"Unexpected error: {exc}", file=sys.stderr)
    return 1

if __name__ == "__main__":
  sys.exit(main())


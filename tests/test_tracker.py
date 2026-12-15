"""Unit tests for the Automated Job Application Tracker."""

import csv 
from datetime import date 
from pathlib import Path 
import tempfile 
import unittest 

from cli import main as cli_main 
from tracker.analytics import (
  days_since_application, 
  find_stale_applications,
  generate_follow_up_reminders,
  generate_weekly_report,
)

from tracker.db import get_connection, initialize_database 
from tracker.exceptions import ApplicationNotFoundError, ValidationError 
from tracker.exporters import export_applications_to_csv, export_weekly_report_html 
from tracker.models import JobApplication 
from tracker.repository import (
  add_application,
  delete_application, 
  list_applications,
  search_applications,
  update_application_status,
)

from tracker.scheduler import run_scheduled_check_once 

class TestJobApplicationTracker(unittest.TestCase): 
  """Test suite using temporary SQLite database."""

  def setUp(self) -> None: 
    self.tmp = tempfile.TemporaryDirectory() 
    self.db_path = Path(self.tmp.name) / "test_tracker.db"
    initialize_database(self.db_path)

  def tearDown(self) -> None: 
    self.tmp.cleanup()

  def test_validation_rejects_bad_inputs(self) -> None: 
    with self.assertRaises(ValidationError):
      JobApplication("", "Engineer", "2026-11-01", "https://example.com/job")
    with self.assertRaises(ValidationError):
      JobApplication("Acme", "Engineer", "not-a-date", "https://example.com/job")
    with self.assertRaises(ValidationError): 
      JobApplication("Acme", "Engineer", "2026-11-01", "ftp://bad-scheme.com")
    with self.assertRaises(ValidationError):
      JobApplication("Acme", "Engineer", "2026-11-01", "https://example.com/job", status="Ghost")

  def test_crud_search_and_status_updates(self) -> None:
    with get_connection(self.db_path) as conn: 
      a1 = add_application(
        conn,
        JobApplication("Paystack", "Backend Engineer", "2026-11-01", "https://paystack.com/1", "Applied", "API team"),
      )
      a2 = add_application(
        conn,
        JobApplication("Linear", "Frontend Engineer", "2026-11-25", "https://linear.app/2", "Interview", "Design systems"),
      )
      self.assertIsNotNone(a1.id)
      self.assertEqual(len(list_applications(conn)), 2)

      found = search_applications(conn, keyword="Backend")
      self.assertEqual(len(found), 1)
      self.assertEqual(found[0].company, "Paystack")

      updated = update_application_status(conn, a1.id, "Offered", notes="Offer letter received")

      self.assertEqual(updated.status, "Offered")
      self.assertEqual(updated.notes, "Offer letter received")

      delete_application(conn, a2.id)
      with self.assertRaises(ApplicationNotFoundError):
        delete_application(conn, a2.id)

  def test_waiting_period_reminders_and_weekly_report(self) -> None:
    ref = date(2026, 12, 1)
    self.assertEqual(days_since_application("2026-11-20", reference_date=ref), 11)
    with get_connection(self.db_path) as conn:
      add_application(conn, JobApplication("Monzo", "Platform Eng", "2026-11-10", "https://monzo.com/1", "Applied"))
      add_application(conn, JobApplication("Stripe", "Billing Eng", "2026-11-28", "https://stripe.com/2", "Applied"))
      add_application(conn, JobApplication("Figma", "Tools Eng", "2026-11-01", "https://figma.com/3", "Interview"))

      stale = find_stale_applications(conn, stale_days=7, reference_date=ref)
      self.assertEqual(len(stale), 1)
      self.assertEqual(stale[0]["application"].company, "Monzo")
      self.assertEqual(stale[0]["days_waiting"], 21)

      rems = generate_follow_up_reminders(conn, stale_days=7, reference_date=ref)
      self.assertEqual(len(rems), 1)
      saved_count = len(run_scheduled_check_once(conn, stale_days=7, persist_logs=True, reference_date=ref))
      self.assertEqual(saved_count, 1)

      report = generate_weekly_report(conn, days=7, reference_date=ref, stale_days=7)
      self.assertEqual(report["applications_in_period"], 1) # Stripe on 2026-11-28
      self.assertEqual(report["total_applications"], 3)

  def test_csv_and_html_exports(self) -> None: 
      csv_path = Path(self.tmp.name) / "apps.csv"
      html_path = Path(self.tmp.name) / "report.html"

      with get_connection(self.db_path) as conn: 
        add_application(conn, JobApplication("Paystack", "Backend Eng", "2026-11-15", "https://paystack.com/j", "Applied"))
        apps = list_applications(conn)
        rep = generate_weekly_report(conn, days=7, reference_date=date(2026, 12, 1))

      export_applications_to_csv(apps, csv_path)
      export_weekly_report_html(rep, html_path)

      with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
      self.assertEqual(len(rows), 1)
      self.assertEqual(rows[0]["company"], "Paystack")

      html_text = html_path.read_text(encoding="utf-8") 
      self.assertIn("Weekly Job Application Report", html_text)

  def test_cli_seed_list_and_report(self) -> None: 
    log_file = Path(self.tmp.name) / "test.log"
    code = cli_main(["--db", str(self.db_path), "--log", str(log_file), "seed"])
    self.assertEqual(code, 0)
    code2 = cli_main(["--db", str(self.db_path), "--log", str(log_file), "list", "--status", "Applied"])
    self.assertEqual(code2, 0)

if __name__== "__main__":
  unittest.main()

"""Export job applications and weekly reports to csv and HTML files."""

import csv 
import html 
from pathlib import Path 
from typing import Any, Dict, List 

from tracker.exceptions import ExportError 
from tracker.models import JobApplication 

CSV_COLUMNS = [
  "id",
  "company",
  "job_title",
  "application_date",
  "status",
  "job_url",
  "notes",
  "created_at",
  "updated_at"
]

def export_applications_to_csv(applications: List[JobApplication], output_path: Path) ->Path:
  """Write job applications to a UTF-8 CSV file."""
  try:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
      writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
      writer.writeheader()
      for app in applications:
        writer.writerow(app.to_dict())
    return output_path
  except OSError as exc:
    raise ExportError(f"Failed to write CSV export '{output_path}': {exc}") from exc

def export_weekly_report_html(report: Dict[str, Any], output_path: Path) -> Path:
  """Render a weekly report dictionary into a standalone HTML file."""
  try:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    status_rows_html = []
    for status_name, count in report.get("status_breakdown", {}).items():
      status_rows_html.append(
        f"<tr><td>{html.escape(str(status_name))}</td><td>{count}</td></tr>"
      )
    recent_rows_html = []
    for item in report.get("recent_applications", []):
      recent_rows_html.append(
        "<tr>"
        f"<td>{html.escape(str(item.get('company', '')))}</td>"
        f"<td>{html.escape(str(item.get('job_title', '')))}</td>"
        f"<td>{html.escape(str(item.get('application_date', '')))}</td>"
        f"<td>{html.escape(str(item.get('status', '')))}</td>"
        "</tr>"
      )
    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Weekly Job Application Report</title>
  <style>
    body {{ font=family: Arial, sans-serif; margin: 2rem; color: #1e293b; }}
    h1 {{ color: #0f172a; }}
    table {{ border-collapse: collapse; width: 100%; margin: 1rem 0 2rem 0; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 0.5rem 0.75rem; text=align: left; }}
    th {{ background-color: #f1f5f9; }}
  </style>
</head>
<body>
  <h1>Weekly Job Application Report</h1>
  <p><strong>Window:</strong> {html.escape(str(report.get('period_start')))} to
  {html.escape(str(report.get('period_end')))}</p>
  <p><strong>Applications in Period:</strong> {report.get('applications_in_period', 0)} |
    <strong>Total Tracked:</strong> {report.get('total_applications', 0)} |
    <strong>Stale (&ge;{report.get('stale_days_threshold', 7)}d):</strong>
{report.get('stale_count', 0)}</p>

  <h2>Status Breakdown</h2>
  <table>
    <thead><tr><th>Status</th><th>Count</th></tr></thead>
    <tbody>{"".join(status_rows_html)}</tbody>
  </table>

  <h2>Applications Submitted in Period</h2>
  <table>
    <thead><tr><th>Company</th><th>Job Title</th><th>Date</th><th>Status</th></tr></thead>
    <tbody>{"".join(recent_rows_html) if recent_rows_html else "<tr><td colspan=\"4\">No applications in this period.</td></tr>"}</tbody>
  </table>
</body>
</html>
"""

    with output_path.open("w", encoding="utf-8") as handle:
      handle.write(html_doc)
    return output_path
  except OSError as exc:
    raise ExportError(f"Failed to write HTML report '{output_path}': {exc}") from exc 
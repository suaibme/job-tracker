"""Domain model and validation logic for job applications."""

from dataclasses import dataclass 
from datetime import date 
from typing import Any, Dict, Optional 
from urllib.parse import urlparse 

from tracker.config import VALID_STATUSES 
from tracker.exceptions import ValidationError 

def normalize_status(status: str) -> str: 
  """Validate and nomarlize status casing against VALID_STATUSES."""
  if not isinstance(status, str) or not status.strip():
    raise ValidationError("Status cannot be empty.")
  cleaned = status.strip().capitalize()
  for allowed in VALID_STATUSES:
    if allowed.lower() == cleaned.lower():
      return allowed 
  raise ValidationError(
    f"Invalid status '{status}'. Allowed statuses: {', '.join(VALID_STATUSES)}."
  )

def validate_iso_date(date_str: str) -> str: 
  """Ensure date_str is a valid YYYY-MM-DD date and return it normalized."""
  if not isinstance(date_str, str) or not date_str.strip():
    raise ValidationError("Application date cannot be empty (expected YYYY-MM-DD).")
  try:
    parsed = date.fromisoformat(date_str.strip())
    return parsed.isoformat()
  except ValueError as exc:
    raise ValidationError(
      f"Invalid date '{date_str}'. Use YYYY-MM-DD format (e.g., 2026-11-15)."
    ) from exc 

def validate_job_url(url: str) -> str: 
  """Ensure job_url is a non-empty http or https URL."""
  if not isinstance(url, str) or not url.strip():
    raise ValidationError("Job URL cannot be empty.")
  cleaned = url.strip()
  parsed = urlparse(cleaned)
  if parsed.scheme not in {"http", "https"} or not parsed.netloc:
    raise ValidationError(
      f"Invalid job URL '{url}'. Must start with http:// or https:// and include a host."
    )
  return cleaned 

@dataclass 
class JobApplication:
  """Represents a single job application record."""
  company: str
  job_title: str 
  application_date: str 
  job_url: str 
  status: str = "Applied"
  notes: str = ""
  id: Optional[int] = None 
  created_at: Optional[str] = None 
  updated_at: Optional[str] = None 

  def __post_init__(self) -> None: 
    if not isinstance(self.company, str) or not self.company.strip(): 
      raise ValidationError("Company name cannot be empty.")
    if not isinstance(self.job_title, str) or not self.job_title.strip():
      raise ValidationError("Job title cannot be empty.")
    self.company = self.company.strip()
    self.job_title = self.job_title.strip()
    self.application_date = validate_iso_date(self.application_date)
    self.job_url = validate_job_url(self.job_url)
    self.status = normalize_status(self.status)
    self.notes = (self.notes or "").strip()

  def to_dict(self) -> Dict[str, Any]: 
    """Convert application instance into a plain dictionary."""
    return {
      "id": self.id,
      "company": self.company,
      "job_title": self.job_title, 
      "application_date": self.application_date,
      "job_url": self.job_url,
      "status": self.status,
      "notes": self.notes,
      "created_at": self.created_at,
      "updated_at": self.updated_at,
    }

  @classmethod 
  def from_row(cls, row: Any) -> "JobApplication": 
    """Build a JobApplication from a sqlite3.Row or dictionary."""
    return cls(
      id=row["id"],
      company=row["company"],
      job_title=row["job_title"],
      application_date=row["application_date"],
      job_url=row["job_url"],
      status=row["status"],
      notes=row["notes"] or "",
      created_at=row["created_at"],
      updated_at=row["updated_at"],
      notes=row["notes"] or "",
      created_at=row["created_at"],
      updated_at=row["updated_at"],

    )

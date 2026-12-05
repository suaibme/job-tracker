"""Custom exceptions for the Job Application Tracker"""

class TrackerError(Exception):
  """Base exception for all job tracker errors."""

class DatabaseError(TrackerError):
  """Raised when database initialization or query execution fails."""

class ValidationError(TrackerError): 
  """Raised when application fields, dates, URLs, or statuses are invalid."""

class ApplicationNotFoundError(TrackerError): 
  """Raised when a requested job application ID does not exist."""

class ExportError(TrackerError): 
  """Raised when exporting data to csv or HTML fails."""
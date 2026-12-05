"""Configuration constants and JSON settings helper."""

from dataclasses import dataclass 
import json 
from pathlib import Path 
from typing import Any, Dict 

BASE_DIR = Path(__file__).resolve().parent.parent 
DEFAULT_DIR_PATH = BASE_DIR / "tracker.db"
DEFAULT_LOG_PATH = BASE_DIR / "logs" / "tracker.log"
DEFAULT_EXPORT_DIR = BASE_DIR / "exports"
DEFAULT_SETTINGS_PATH = BASE_DIR / "tracker_settings.json"

VALID_STATUSES = ("Applied", "Interview", "Rejected", "Offered", "Withdrawn")
DEFAULT_STALE_DAYS = 7

@dataclass(frozen=True)
class TrackerConfig: 
  """Runtime settings for the applications."""
  db_path: Path = DEFAULT_DB_PATH 
  log_path: Path = DEFAULT_LOG_PATH 
  export_dir: Path = DEFAULT_EXPORT_DIR
  stale_days: int = DEFAULT_STALE_DAYS 

def save_settings_json(settings: Dict[str, Any], path: Path = DEFAULT_SETTINGS_PATH) -> Path:
  """Save configuration dictionary to a JSON file."""
  path.parent.mkdir(parents=True, exist_ok=True)
  with path.open("w", encoding="utf-8") as handle:
    json.dump(settings, handle, indent=2)
    handle.write("\n")
  return path 

def load_settings_json(path: Path = DEFAULT_SETTINGS_PATH) -> Dict[str, Any]:
  """Load settings from JSON if present, otherwise return defaults."""
  if not path.exists():
    return {"stale_days": DEFAUL_STALE_DAYS}
  with path.open("r", encoding="utf-8") as handle:
    data = json.load(handle)
  return data if isinstance(data, dict) else {"stale_days": DEFAULT_STALE_DAYS}


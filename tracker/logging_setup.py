"""Logging configuration for the Job Application Tracker."""

import logging
from pathlib import Path 

def setup_logging(log_path: Path, level: int = logging.INFO) -> logging.Logger: 
  """Configure root/package logging to write to a file."""
  log_path.parent.mkdir(parents=True, exist_ok=True)
  logger = logging.getLogger("tracker")
  logger.setLevel(level)

  if not logger.handlers:
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    formatter = logging.Formatter(
      "%(asctime)s [%(levelname)s] %(name)s: %(message)s", 
      datefmt="%Y-%m-%d %H:%M:%S", 
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
  return logger 
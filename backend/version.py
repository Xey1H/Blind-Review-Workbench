from pathlib import Path
import sys

VERSION = "0.3.2"

REVIEWER = bool(getattr(sys,'frozen',False) and (Path(__file__).resolve().parents[1]/'reviewer.mode').is_file())

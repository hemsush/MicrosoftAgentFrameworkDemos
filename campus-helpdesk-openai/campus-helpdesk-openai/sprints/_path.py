"""Lets you run sprints as plain scripts: python sprints/01_first_agent.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")  # tree characters on Windows consoles

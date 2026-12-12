"""Entry point for the packaged, isolated Python runtime."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().with_name("app")))

from librelisten.main import main

raise SystemExit(main())

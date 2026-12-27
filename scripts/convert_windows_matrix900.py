#!/usr/bin/env python3
"""Convert user-owned Matrix900 Windows presets using the packaged converter."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nextuxlinq.windows_import import main

if __name__ == "__main__":
    main()

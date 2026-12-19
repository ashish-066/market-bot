import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

FIXTURES_DIR = Path(
    os.getenv("FIXTURES_DIR", str(BASE_DIR / "fixtures"))
).expanduser().resolve()

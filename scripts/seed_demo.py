"""Load demo customers into the local database:  python scripts/seed_demo.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import envcheck  # noqa: E402

envcheck.ensure()
from app.demo import seed  # noqa: E402
from app.main import app  # noqa: E402

db = app.state.db.Session()
print(seed(db))

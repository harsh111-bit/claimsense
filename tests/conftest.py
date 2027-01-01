import os
import sys
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(__file__).parent / "test.db")
os.environ["CLAIMSENSE_MODE"] = "replay"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app.db import Base, SessionLocal, engine
from app.pipeline import seed


@pytest.fixture()
def session():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        seed(s)
        yield s

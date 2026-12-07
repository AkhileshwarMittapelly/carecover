import sys, tempfile
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

@pytest.fixture(scope="session")
def engine():
    from app.store import PolicyStore, QueryLog
    from app.pipeline import Engine
    d = tempfile.mkdtemp()
    return Engine(PolicyStore(d + "/p"), QueryLog(d + "/q.db"))

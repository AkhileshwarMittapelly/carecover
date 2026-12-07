import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.sample_policy import build
out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/policies/sample-shield.pdf")
out.parent.mkdir(parents=True, exist_ok=True)
build(out)
print("wrote", out)

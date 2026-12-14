import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLED = ROOT / "fixtures" / "demo_paper_styled.pdf"

if not STYLED.exists():
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "make_sample_pdf.py")],
        cwd=ROOT,
        check=True,
    )

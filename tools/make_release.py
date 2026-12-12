"""Server deployment ke liye clean zip: sirf production code (Vercel/tests/dev files nahi).
Usage: python tools/make_release.py  ->  dist/udhaar-portal-release.zip"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ["src", "frontend", "config", "apps_script", "run.py", "scheduler.py", "Dockerfile",
           "docker-compose.yml", ".env.example", "README.md"]
SAMPLE = ["data/mis_dummy.csv"]
REQ = ["fastapi>=0.110", "uvicorn>=0.29", "python-multipart>=0.0.9", "python-dotenv>=1.0", "PyYAML>=6.0",
       "requests>=2.31", "openpyxl>=3.1", "tzdata>=2024.1", "gspread>=6.0"]

out = ROOT / "dist" / "udhaar-portal-release.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for item in INCLUDE + SAMPLE:
        p = ROOT / item
        for f in ([p] if p.is_file() else sorted(p.rglob("*"))):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                z.write(f, f.relative_to(ROOT))
    z.writestr("requirements.txt", "\n".join(REQ) + "\n")
    z.writestr("data/.gitkeep", "")
print("created", out, f"({out.stat().st_size // 1024} KB)")

"""One command for the whole pipeline:  python run_all.py [--download]
  --download   fetch the raw file from Kaggle first (uses config/settings.json 'source')."""
import subprocess
import sys

steps = []
if "--download" in sys.argv:
    steps.append([sys.executable, "scripts/kaggle_download.py", "--config", "config/settings.json"])
steps += [[sys.executable, "-m", "etl.build_warehouse"], [sys.executable, "-m", "analysis.report"],
          [sys.executable, "-m", "preview.render_preview"], [sys.executable, "report/build_pbip.py"],
          [sys.executable, "-m", "pytest", "-q"]]
for s in steps:
    print("\n$", " ".join(s[1:]))
    if subprocess.run(s).returncode:
        sys.exit(1)

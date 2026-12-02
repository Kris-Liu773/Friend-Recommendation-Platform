import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "server"
folder = ROOT / "build" / "friendapp"

shutil.rmtree(folder, ignore_errors=True)
shutil.copytree(SERVER / "algorithms", folder / "algorithms", ignore=shutil.ignore_patterns("__pycache__"))
(folder / "common").mkdir()
for name in ["__init__.py", "contracts.py"]:
  shutil.copy(SERVER / "common" / name, folder / "common")
for name in ["lambda_function.py", "api_utils.py", "datatier.py"]:
  shutil.copy(ROOT / name, folder)
shutil.copy(ROOT / "friendapp-server-config.ini", folder)
subprocess.run([sys.executable, "-m", "pip", "install", "pymysql", "--quiet", "--target", str(folder)], check=True)

shutil.make_archive(str(ROOT / "build" / "friendapp"), "zip", folder)
print("built build/friendapp.zip")
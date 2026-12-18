"""Makes sure WorkMate runs with the right Python.

Most "ModuleNotFoundError" problems come from running a *different* Python than the one the
packages were installed into (e.g. the system Python instead of .venv). Call ensure() first:
it re-launches the script with .venv's Python if that exists, and otherwise tells you exactly
what to run.   Diagnose any time with:  python envcheck.py
"""
import importlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED = {  # import name -> pip package
    "fastapi": "fastapi", "uvicorn": "uvicorn[standard]", "sqlalchemy": "sqlalchemy",
    "pydantic": "pydantic", "multipart": "python-multipart",
}


def venv_python():
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python"):
        p = ROOT / rel
        if p.exists():
            return p
    return None


def missing():
    out = []
    for mod, pkg in REQUIRED.items():
        try:
            importlib.import_module(mod)
        except ImportError:
            out.append(pkg)
    return out


def ensure(extra_dev=False):
    sys.path.insert(0, str(ROOT))
    miss = missing()
    if not miss:
        return
    vp = venv_python()
    in_venv = Path(sys.prefix).resolve() == (ROOT / '.venv').resolve()
    if vp and not in_venv and not os.environ.get("WORKMATE_REEXEC"):
        print(f"[WorkMate] Missing {', '.join(miss)} in {sys.executable}\n"
              f"[WorkMate] Switching to the project's virtual environment: {vp}\n")
        os.environ["WORKMATE_REEXEC"] = "1"
        sys.exit(subprocess.call([str(vp), *sys.argv]))
    print(f"\n[WorkMate] Missing Python packages: {', '.join(miss)}\n"
          f"[WorkMate] Python in use: {sys.executable}\n")
    if vp is None:
        print("There is no .venv yet. Run the setup once:\n"
              "   Windows :  scripts\\setup.bat\n"
              "   Mac/Linux: bash scripts/setup.sh\n"
              "or install into this Python directly:")
    else:
        print("Install into this Python:")
    print(f'   "{sys.executable}" -m pip install -r requirements.txt\n')
    sys.exit(1)


if __name__ == "__main__":
    print("Python      :", sys.executable, sys.version.split()[0])
    print("Project dir :", ROOT)
    print("Virtual env :", venv_python() or "NOT FOUND (run the setup script)")
    m = missing()
    print("Missing     :", ", ".join(m) if m else "nothing - all required packages are installed")
    for mod, pkg in (("pytest", "pytest"), ("httpx", "httpx")):
        try:
            importlib.import_module(mod)
        except ImportError:
            print(f"Optional    : {pkg} not installed (only needed for tests): pip install -r requirements-dev.txt")

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# talelle_setup creates ~/TalelleApps at import time and copies ./logging.conf
# from the CWD, so HOME and CWD are fixed before any application import.
_fake_home = tempfile.mkdtemp(prefix="collage-home-")
atexit.register(shutil.rmtree, _fake_home, ignore_errors=True)
os.environ["HOME"] = _fake_home
os.environ["USERPROFILE"] = _fake_home
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.chdir(REPO_ROOT)
sys.path.insert(0, str(REPO_ROOT))

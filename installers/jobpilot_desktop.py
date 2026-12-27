"""Opens JobPilot in its own window. build_desktop.ps1 turns this file into JobPilot.exe."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the project folder, when run from the source

from jobagent.desktop import main  # noqa: E402

if __name__ == "__main__":
    main()

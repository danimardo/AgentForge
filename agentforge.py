"""Entrypoint for local agents, usable from any working directory with Python -I."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    if sys.argv[1:2] == ["resources"]:
        sys.argv.pop(1)
        from audit.observer import main
    else:
        from audit.knowledge import main
    main()

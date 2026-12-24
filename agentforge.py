"""Entrypoint for local agents, usable from any working directory with Python -I."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    if sys.argv[1:2] in (["projects"],["init"]):
        import sqlite3
        import subprocess
        from audit.resources import connect
        from plugin.projects import cli
        if sys.argv[1]=="projects":
            sys.argv.pop(1)
        try:
            cli(connect())
        except (ValueError,OSError,sqlite3.Error,subprocess.SubprocessError) as error:
            sys.exit(f"AgentForge · {error}")
        sys.exit(0)
    if sys.argv[1:]==["model-center"]:
        from audit.observer import preview
        sys.exit(preview(companion=True))
    if sys.argv[1:2] == ["monitor-models"]:
        from audit.watch import collect, folder
        sys.exit(collect(folder()))
    if sys.argv[1:2] == ["recommend"]:
        sys.argv.pop(1)
        from audit.policy import main
        sys.exit(main())
    if sys.argv[1:2] == ["rust"]:
        from audit.cargo_budget import main
        sys.exit(main())
    if sys.argv[1:2] == ["resources"]:
        sys.argv.pop(1)
        from audit.observer import main
    else:
        from audit.knowledge import main
    main()

import os
import runpy
import sys

from launcher.app import Launcher

if __name__ == "__main__":
    Launcher().run()

    if Launcher.selected_entrypoint:
        script_path = Launcher.selected_entrypoint
        project_dir = os.path.dirname(script_path)
        os.chdir(project_dir)
        if project_dir not in sys.path:
            sys.path.insert(0, project_dir)
        runpy.run_path(script_path, run_name="__main__")

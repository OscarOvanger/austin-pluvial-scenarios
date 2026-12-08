'''Install the pinned, corrected RichDEM FSM fork into the active environment.'''
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from patch_richdem import apply

RICHDEM_URL = "https://github.com/mdp0023/richdem.git"
RICHDEM_COMMIT = "717abd7e1db0632f047ec4d57224a557d6212012"


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def main():
    with TemporaryDirectory(prefix="austin-richdem-") as directory:
        source = Path(directory) / "richdem"
        run("git", "clone", RICHDEM_URL, str(source))
        run("git", "checkout", "--detach", RICHDEM_COMMIT, cwd=source)
        apply(source)
        wrapper = source / "wrappers" / "pyrichdem"
        run(sys.executable, "-s", "setup.py", "build_ext", "--force", cwd=wrapper)
        run(sys.executable, "-s", "-m", "pip", "install", "--no-build-isolation",
            "--no-deps", "--force-reinstall", str(wrapper))
    run(sys.executable, "-s", "-c", "from _richdem import depression_hierarchy")


if __name__ == "__main__":
    main()

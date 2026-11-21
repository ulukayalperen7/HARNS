"""Build the course disk image in isolation and check the mounted app on an empty workspace."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def build(output: Path) -> None:
    if platform.system() != "Darwin":
        raise ValueError("Build the macOS disk image on macOS")
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[2]
    host = root / "ui" / "desktop"
    python = host / ".venv" / "bin" / "python"
    with TemporaryDirectory() as temporary:
        stage = Path(temporary)
        desktop = stage / "ui" / "desktop"
        desktop.mkdir(parents=True)
        for source in host.glob("*.py"):
            shutil.copy(source, desktop)
        shutil.copytree(host / "assets", desktop / "assets")
        with (output / "build.log").open("w") as log:
            subprocess.run(
                ["npm", "run", "build"],
                cwd=root / "ui",
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
            shutil.copytree(root / "ui" / "dist", stage / "ui" / "dist")
            subprocess.run(
                [python, desktop / "build.py"], stdout=log, stderr=subprocess.STDOUT, check=True
            )
        (image,) = (desktop / "dist").glob("*.dmg")
        image = Path(shutil.copy2(image, output))
        mount = stage / "mounted"
        mount.mkdir()
        subprocess.run(
            ["hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, image], check=True
        )
        try:
            env = {
                key: val
                for key, val in os.environ.items()
                if key not in {"VIRTUAL_ENV", "PYTHONPATH"}
            }
            executable = mount / "HARNS.app/Contents/MacOS/HARNS"
            startup = subprocess.check_output(
                [executable, "--check", "--workspace", stage / "empty"], env=env, timeout=90
            )
            result = json.loads(startup)
            if result["ok"] is not True or result["data"]["snapshots"] or result["data"]["runs"]:
                raise ValueError("Mounted app failed startup against an empty workspace")
            (output / "startup.json").write_bytes(startup)
        finally:
            subprocess.run(["hdiutil", "detach", mount], check=True)
    with image.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    (output / "SHA256SUMS").write_text(f"{digest}  {image.name}\n")
    print(image, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.output.resolve())

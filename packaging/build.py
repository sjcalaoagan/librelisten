"""Build an offline per-user installer from the locked wheel set."""

import argparse
from hashlib import file_digest
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "packaging"
PYTHON_VERSION = "3.12.14"
TARGETS = {
    "linux": ("linux-x86_64-gnu", "x86_64-manylinux_2_34"),
    "windows": ("windows-x86_64-none", "x86_64-pc-windows-msvc"),
}


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def build(target: str, output: Path, python_dir: Path):
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    runtime_target, wheel_target = TARGETS[target]
    runtime_name = f"cpython-{PYTHON_VERSION}-{runtime_target}"
    run("uv", "python", "install", "--no-bin", "--no-registry", "--install-dir", str(python_dir), runtime_name)

    with TemporaryDirectory(prefix="librelisten-build-", dir=output) as directory:
        work = Path(directory)
        bundle = work / "LibreListen"
        payload = bundle / "payload"
        payload.mkdir(parents=True)
        shutil.copytree(python_dir / runtime_name, payload / "python", symlinks=True,
                        ignore=shutil.ignore_patterns("python") if target == "windows" else None)

        requirements = work / "requirements.txt"
        run("uv", "export", "--locked", "--no-dev", "--extra", "narration", "--no-emit-project",
            "--quiet", "--output-file", str(requirements))
        wheels = work / "wheels"
        run("uv", "build", "--wheel", "--out-dir", str(wheels))
        wheel, = wheels.glob("librelisten-*.whl")
        app = payload / "app"
        install = ("uv", "pip", "install", "--python", sys.executable, "--python-version", "3.12",
                   "--python-platform", wheel_target, "--only-binary", ":all:", "--link-mode", "copy",
                   "--no-deps", "--target", str(app))
        run(*install, "--require-hashes", "-r", str(requirements))
        run(*install, str(wheel))

        shutil.copy2(SCRIPTS / "launch.py", payload)
        shutil.copy2(ROOT / "LICENSE", payload)
        shutil.copy2(ROOT / "README.md", payload)
        shutil.copy2(ROOT / "docs/installation.md", payload)

        if target == "linux":
            shutil.copy2(SCRIPTS / "install.sh", bundle)
            for name in ("librelisten", "uninstall.sh"):
                shutil.copy2(SCRIPTS / name, payload)
            # Git checkouts on Windows do not reliably preserve POSIX executable mode bits.
            for script in (bundle / "install.sh", payload / "librelisten", payload / "uninstall.sh"):
                script.chmod(0o755)
            artifact = output / f"LibreListen-{version}-linux-x86_64.tar.gz"
            staged = work / artifact.name
            with tarfile.open(staged, "w:gz", compresslevel=5) as archive:
                archive.add(bundle, arcname="LibreListen")
        else:
            shutil.copy2(SCRIPTS / "librelisten.ico", payload)
            compiler = os.environ.get("MAKENSIS", "makensis")
            flag = "/" if os.name == "nt" else "-"
            artifact = output / f"LibreListen-{version}-windows-x86_64-setup.exe"
            staged = work / artifact.name
            run(compiler, flag + "V2", flag + f"DPRODUCT_VERSION={version}", flag + f"DPAYLOAD={payload}",
                flag + f"DOUTPUT={staged}", str(SCRIPTS / "windows.nsi"))
        staged.replace(artifact)

    with artifact.open("rb") as package:
        digest = file_digest(package, "sha256").hexdigest()
    artifact.with_name(artifact.name + ".sha256").write_text(f"{digest}  {artifact.name}\n", encoding="ascii")
    print(artifact)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "dist")
    parser.add_argument("--python-dir", type=Path, help="Directory for the managed, portable Python builds.")
    args = parser.parse_args()
    output = args.out_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    build(args.target, output, (args.python_dir or output / "runtime").resolve())

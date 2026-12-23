"""First interactive Python selection step for the Sagittarius A* installer.

Run with: py -3.14-64 python_environment_check.py
This checks interpreters and selects a base Python, but does not install Python.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path


TARGET_MAJOR_MINOR = (3, 14)
TARGET_BITS = 64
DEFAULT_INSTALL_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Programs/Python/Python314"


def run_text(args: list[str], timeout: int = 10) -> str:
    try:
        result = subprocess.run(
            args,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def python_candidates() -> list[Path]:
    found: list[Path] = []
    launcher = shutil.which("py")
    if launcher:
        listing = run_text([launcher, "-0p"])
        for line in listing.splitlines():
            match = re.search(r"([A-Za-z]:\\.*?python(?:\.exe)?)\s*$", line, re.I)
            if match:
                found.append(Path(match.group(1)))

    path_python = shutil.which("python.exe") or shutil.which("python")
    if path_python:
        found.append(Path(path_python))

    # Include the interpreter running this checker, even when it was not listed.
    found.append(Path(sys.executable))

    unique: list[Path] = []
    seen: set[str] = set()
    for item in found:
        key = os.path.normcase(os.path.abspath(item))
        if key not in seen and item.is_file():
            seen.add(key)
            unique.append(Path(key))
    return unique


def inspect_python(path: Path) -> tuple[str, int, str] | None:
    details = run_text(
        [
            str(path),
            "-c",
            "import platform,struct,sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}|{struct.calcsize(\"P\")*8}|{platform.machine()}')",
        ]
    )
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)\|(32|64)\|(.+)", details)
    if not match:
        return None
    version = ".".join(match.group(i) for i in (1, 2, 3))
    return version, int(match.group(4)), match.group(5)


def main() -> None:
    print("Sagittarius A* — first compatibility check")
    print("=" * 43)
    print(f"Operating system: {platform.system()} {platform.release()}")
    print(f"Windows version:  {platform.version()}")
    print(f"Device type:      {platform.machine() or 'unknown'}")
    print(f"This checker:     {struct.calcsize('P') * 8}-bit Python")
    print()

    if platform.system() != "Windows":
        print("Status: this first installer prototype targets Windows only.")
        return

    candidates = python_candidates()
    print(f"Python interpreters found: {len(candidates)}")
    if not candidates:
        print("No Python interpreter was found by the Python Launcher or PATH.")
        print("\nPython install location")
        print(f"Default: {DEFAULT_INSTALL_DIR}")
        entered = input("Press Enter to keep this location, or type another folder: ").strip().strip('"')
        install_dir = Path(entered).expanduser() if entered else DEFAULT_INSTALL_DIR
        print(f"\nChosen install location: {install_dir}")
        print("Python is not installed yet; this is only the location choice.")
        return

    compatible = []
    for number, path in enumerate(candidates, start=1):
        details = inspect_python(path)
        print(f"\n{number}. {path}")
        if details is None:
            print("   Could not start this interpreter.")
            continue
        version, bits, machine = details
        print(f"   Version: {version} | Architecture: {bits}-bit ({machine})")
        good = tuple(map(int, version.split(".")[:2])) == TARGET_MAJOR_MINOR and bits == TARGET_BITS
        print(f"   Project match: {'YES' if good else 'no'} (needs Python 3.14, 64-bit)")
        if good:
            compatible.append((path, version, bits))

    print("\nResult:")
    if len(compatible) == 1:
        selected = compatible[0]
        print("Found one compatible Python; selected automatically:")
        print(f"{selected[0]} (Python {selected[1]}, {selected[2]}-bit)")
    elif len(compatible) > 1:
        print(f"Found {len(compatible)} compatible Python installations.")
        print("Choose which interpreter the project should use:")
        for index, (path, version, bits) in enumerate(compatible, start=1):
            print(f"  {index}. {path} — Python {version}, {bits}-bit")
        while True:
            choice = input(f"Enter a number (1-{len(compatible)}): ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(compatible):
                selected = compatible[int(choice) - 1]
                break
            print("Please enter one of the listed numbers.")
        print(f"Selected: {selected[0]} (Python {selected[1]}, {selected[2]}-bit)")
    else:
        print("No compatible Python 3.14 64-bit installation was found.")
        print("\nPython install location")
        print(f"Default: {DEFAULT_INSTALL_DIR}")
        entered = input("Press Enter to keep this location, or type another folder: ").strip().strip('"')
        install_dir = Path(entered).expanduser() if entered else DEFAULT_INSTALL_DIR
        print(f"\nChosen install location: {install_dir}")
        print("Python is not installed yet; this is only the location choice.")


if __name__ == "__main__":
    main()

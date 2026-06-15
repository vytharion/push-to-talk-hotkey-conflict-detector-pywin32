"""PyInstaller invocation helper.

Wraps `pyinstaller ptt_conflict_detector.spec` so a release build can be
produced from any platform with PyInstaller installed. The spec lives at
the codebase root; the `runner` seam keeps the unit tests offline.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


SPEC_FILENAME = "ptt_conflict_detector.spec"


def default_spec_path():
    """Return the canonical path to the PyInstaller spec at the codebase root."""
    return Path(__file__).resolve().parents[2] / SPEC_FILENAME


def build_command(spec_path, distpath=None, workpath=None, noconfirm=True):
    """Compose the argv list that invokes PyInstaller against `spec_path`.

    Kept pure (no subprocess call, no I/O) so tests can assert on the
    exact argv without touching the filesystem.
    """
    cmd = [sys.executable, "-m", "PyInstaller", str(spec_path)]
    if noconfirm:
        cmd.append("--noconfirm")
    if distpath is not None:
        cmd.extend(["--distpath", str(distpath)])
    if workpath is not None:
        cmd.extend(["--workpath", str(workpath)])
    return cmd


def build(spec_path=None, distpath=None, workpath=None, runner=None):
    """Run PyInstaller against the bundled spec and return the runner's result.

    `runner` defaults to `subprocess.run` with `check=True`; tests inject a
    stub so the suite never needs PyInstaller installed on the host.
    """
    spec = Path(spec_path) if spec_path is not None else default_spec_path()
    if not spec.is_file():
        raise FileNotFoundError(f"PyInstaller spec not found: {spec}")
    cmd = build_command(spec, distpath=distpath, workpath=workpath)
    invoker = runner if runner is not None else subprocess.run
    return invoker(cmd, check=True)

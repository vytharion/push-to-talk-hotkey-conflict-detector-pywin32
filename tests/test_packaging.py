import sys
from pathlib import Path

import pytest

from ptt_conflict_detector.packaging import (
    SPEC_FILENAME,
    build,
    build_command,
    default_spec_path,
)


def test_default_spec_path_points_to_existing_spec_at_codebase_root():
    path = default_spec_path()
    assert path.name == SPEC_FILENAME
    assert path.is_file()


def test_spec_file_targets_main_entrypoint_and_console_executable():
    text = default_spec_path().read_text(encoding="utf-8")
    assert "src/ptt_conflict_detector/__main__.py" in text
    assert 'name="ptt-conflict-detector"' in text
    assert "console=True" in text


def test_spec_file_lists_every_package_module_as_hiddenimport():
    text = default_spec_path().read_text(encoding="utf-8")
    expected = (
        "ptt_conflict_detector.cli",
        "ptt_conflict_detector.combo",
        "ptt_conflict_detector.hotkey",
        "ptt_conflict_detector.message_pump",
        "ptt_conflict_detector.probe",
        "ptt_conflict_detector.resolver",
        "ptt_conflict_detector.scanner",
    )
    for module in expected:
        assert module in text


def test_build_command_invokes_pyinstaller_with_current_interpreter():
    cmd = build_command(Path("/tmp/x.spec"))
    assert cmd[0] == sys.executable
    assert cmd[1:4] == ["-m", "PyInstaller", "/tmp/x.spec"]
    assert "--noconfirm" in cmd


def test_build_command_appends_distpath_and_workpath_when_provided():
    cmd = build_command(
        Path("x.spec"),
        distpath=Path("/dist/out"),
        workpath=Path("/work/tmp"),
    )
    assert "--distpath" in cmd
    assert "/dist/out" in cmd
    assert "--workpath" in cmd
    assert "/work/tmp" in cmd


def test_build_command_omits_noconfirm_when_disabled():
    cmd = build_command(Path("x.spec"), noconfirm=False)
    assert "--noconfirm" not in cmd


def test_build_invokes_runner_with_check_true_against_real_spec(tmp_path):
    spec = tmp_path / SPEC_FILENAME
    spec.write_text("# stub spec", encoding="utf-8")
    received = []

    def runner(cmd, check):
        received.append((list(cmd), check))
        return "ok"

    result = build(spec_path=spec, runner=runner)

    assert result == "ok"
    assert len(received) == 1
    cmd, check = received[0]
    assert check is True
    assert str(spec) in cmd
    assert cmd[0] == sys.executable


def test_build_raises_when_spec_file_missing(tmp_path):
    missing = tmp_path / "nope.spec"
    with pytest.raises(FileNotFoundError):
        build(spec_path=missing, runner=lambda *a, **kw: None)

"""End-to-end smoke test for the packaged CLI.

Stages a fake Microsoft Teams config under a synthetic `APPDATA` root,
runs `main(["scan", "--candidate", ...])` against the real scanner, and
asserts that the conflict is surfaced with the documented exit code and
human-readable message — the same behaviour the PyInstaller binary will
expose to a Windows user once shipped.
"""
import json

from ptt_conflict_detector.cli import main


_PTT_COMBO = "Ctrl+Space"
_FREE_COMBO = "Ctrl+Alt+F11"


def _stage_teams_config(appdata_root, hotkeys):
    teams_dir = appdata_root / "Microsoft" / "Teams"
    teams_dir.mkdir(parents=True)
    config_path = teams_dir / "desktop-config.json"
    config_path.write_text(json.dumps({"hotkeys": hotkeys}), encoding="utf-8")
    return config_path


def _appdata_root(tmp_path):
    appdata = tmp_path / "appdata"
    appdata.mkdir()
    return appdata


def test_smoke_conflicting_candidate_exits_nonzero_and_names_app(monkeypatch, tmp_path):
    appdata = _appdata_root(tmp_path)
    _stage_teams_config(appdata, {"ptt": _PTT_COMBO})
    monkeypatch.setenv("APPDATA", str(appdata))

    written = []
    exit_code = main(
        argv=["scan", "--candidate", _PTT_COMBO, "--exit-on-conflict"],
        write_fn=written.append,
    )
    output = "".join(written)

    assert exit_code == 1
    assert "== Microsoft Teams" in output
    assert "ptt: Ctrl+Space" in output
    assert "CONFLICT  Ctrl+Space" in output
    assert "claimed by Microsoft Teams for ptt" in output


def test_smoke_non_conflicting_candidate_exits_zero_with_ok_line(monkeypatch, tmp_path):
    appdata = _appdata_root(tmp_path)
    _stage_teams_config(appdata, {"ptt": _PTT_COMBO})
    monkeypatch.setenv("APPDATA", str(appdata))

    written = []
    exit_code = main(
        argv=["scan", "--candidate", _FREE_COMBO, "--exit-on-conflict"],
        write_fn=written.append,
    )
    output = "".join(written)

    assert exit_code == 0
    assert "OK    Ctrl+Alt+F11 — no conflicts found" in output


def test_smoke_without_exit_flag_reports_conflict_but_still_exits_zero(monkeypatch, tmp_path):
    appdata = _appdata_root(tmp_path)
    _stage_teams_config(appdata, {"ptt": _PTT_COMBO})
    monkeypatch.setenv("APPDATA", str(appdata))

    written = []
    exit_code = main(
        argv=["scan", "--candidate", _PTT_COMBO],
        write_fn=written.append,
    )
    output = "".join(written)

    assert exit_code == 0
    assert "CONFLICT  Ctrl+Space" in output


def test_smoke_scan_with_no_candidates_lists_teams_section(monkeypatch, tmp_path):
    appdata = _appdata_root(tmp_path)
    _stage_teams_config(appdata, {"ptt": _PTT_COMBO})
    monkeypatch.setenv("APPDATA", str(appdata))

    written = []
    exit_code = main(argv=["scan"], write_fn=written.append)
    output = "".join(written)

    assert exit_code == 0
    assert "== Microsoft Teams (not running) ==" in output
    assert "ptt: Ctrl+Space" in output

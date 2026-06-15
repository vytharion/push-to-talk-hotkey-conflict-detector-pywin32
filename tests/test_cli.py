from ptt_conflict_detector.cli import (
    find_conflicts,
    format_conflict_report,
    format_scan_report,
    main,
    watch,
)
from ptt_conflict_detector.combo import HotkeyCombo, parse_combo
from ptt_conflict_detector.hotkey import (
    MOD_CONTROL,
    MOD_SHIFT,
)
from ptt_conflict_detector.scanner import AppFinding, ConfiguredHotkey

VK_M = 0x4D
VK_SPACE = 0x20
VK_F12 = 0x7B


def _finding(app, running, paths, hotkeys):
    return AppFinding(
        app=app,
        running=running,
        config_paths_found=tuple(paths),
        hotkeys=tuple(hotkeys),
    )


def _hotkey(app, purpose, combo):
    return ConfiguredHotkey(app=app, purpose=purpose, combo=combo)


def test_find_conflicts_returns_every_app_that_claims_combo():
    combo = HotkeyCombo(MOD_CONTROL, VK_SPACE)
    findings = (
        _finding("Discord", True, ("/d.json",), [_hotkey("Discord", "ptt", combo)]),
        _finding("OBS", False, ("/o.ini",), [_hotkey("OBS", "ptt", combo)]),
        _finding("Steam", False, ("/s.vdf",), [_hotkey("Steam", "shot", HotkeyCombo(0, VK_F12))]),
    )

    assert find_conflicts(combo, findings) == (
        ("Discord", "ptt"),
        ("OBS", "ptt"),
    )


def test_find_conflicts_returns_empty_when_no_app_claims_combo():
    findings = (
        _finding("Steam", False, ("/s.vdf",), [_hotkey("Steam", "shot", HotkeyCombo(0, VK_F12))]),
    )
    assert find_conflicts(HotkeyCombo(MOD_CONTROL, VK_SPACE), findings) == ()


def test_format_scan_report_marks_running_and_lists_hotkeys():
    findings = (
        _finding(
            "Teams",
            True,
            ("/cfg/teams.json",),
            [_hotkey("Teams", "mute", HotkeyCombo(MOD_CONTROL | MOD_SHIFT, VK_M))],
        ),
    )

    output = format_scan_report(findings)

    assert "== Teams (running) ==" in output
    assert "  config: /cfg/teams.json" in output
    assert "  mute: Ctrl+Shift+M" in output
    assert output.endswith("\n")


def test_format_scan_report_says_no_config_when_paths_empty():
    findings = (_finding("Discord", False, (), ()),)

    output = format_scan_report(findings)

    assert "== Discord (not running) ==" in output
    assert "no config files found" in output
    assert "no hotkeys parsed" not in output


def test_format_scan_report_says_no_hotkeys_when_paths_found_but_empty():
    findings = (_finding("OBS", True, ("/o.ini",), ()),)

    output = format_scan_report(findings)

    assert "  config: /o.ini" in output
    assert "no hotkeys parsed" in output


def test_format_conflict_report_marks_conflict_and_ok_lines():
    combo_taken = HotkeyCombo(MOD_CONTROL, VK_SPACE)
    combo_free = HotkeyCombo(0, VK_F12)
    findings = (
        _finding("Discord", True, ("/d.json",), [_hotkey("Discord", "ptt", combo_taken)]),
    )

    output = format_conflict_report((combo_taken, combo_free), findings)

    assert "CONFLICT  Ctrl+Space" in output
    assert "claimed by Discord for ptt" in output
    assert "OK    F12 — no conflicts found" in output


def test_watch_emits_first_tick_then_only_on_change():
    sequence = [
        (_finding("Discord", False, (), ()),),
        (_finding("Discord", False, (), ()),),
        (_finding("Discord", True, (), ()),),
        (_finding("Discord", True, (), ()),),
    ]
    scans = iter(sequence)
    written = []
    sleeps = []

    watch(
        scan_fn=lambda: next(scans),
        render_fn=format_scan_report,
        sleep_fn=sleeps.append,
        write_fn=written.append,
        interval=0.25,
        max_ticks=4,
    )

    assert len(written) == 2
    assert "(not running)" in written[0]
    assert "(running)" in written[1]
    assert sleeps == [0.25, 0.25, 0.25]


def test_watch_skips_final_sleep_when_max_ticks_is_one():
    sleeps = []
    watch(
        scan_fn=lambda: (),
        render_fn=lambda findings: "x\n",
        sleep_fn=sleeps.append,
        write_fn=lambda text: None,
        interval=999.0,
        max_ticks=1,
    )
    assert sleeps == []


def test_main_scan_writes_report_to_injected_sink():
    findings = (
        _finding(
            "Discord",
            True,
            ("/d.json",),
            [_hotkey("Discord", "ptt", HotkeyCombo(MOD_CONTROL, VK_SPACE))],
        ),
    )
    written = []

    exit_code = main(
        argv=["scan"],
        scan_fn=lambda: findings,
        write_fn=written.append,
    )

    output = "".join(written)
    assert exit_code == 0
    assert "== Discord (running) ==" in output
    assert "  ptt: Ctrl+Space" in output


def test_main_scan_with_candidate_appends_conflict_report():
    findings = (
        _finding(
            "Discord",
            True,
            ("/d.json",),
            [_hotkey("Discord", "ptt", HotkeyCombo(MOD_CONTROL, VK_SPACE))],
        ),
    )
    written = []

    exit_code = main(
        argv=["scan", "--candidate", "Ctrl+Space"],
        scan_fn=lambda: findings,
        write_fn=written.append,
    )

    output = "".join(written)
    assert exit_code == 0
    assert "CONFLICT  Ctrl+Space" in output
    assert "claimed by Discord for ptt" in output


def test_main_scan_rejects_unparseable_candidate():
    written = []
    exit_code = main(
        argv=["scan", "--candidate", "Nonsense+++"],
        scan_fn=lambda: (),
        write_fn=written.append,
    )
    assert exit_code == 2
    assert "error:" in "".join(written)


def test_main_watch_runs_bounded_loop_and_emits_when_changed():
    sequence = [
        (_finding("OBS", False, (), ()),),
        (_finding("OBS", True, (), ()),),
    ]
    scans = iter(sequence)
    written = []
    sleeps = []

    exit_code = main(
        argv=["watch", "--interval", "0.1", "--max-ticks", "2"],
        scan_fn=lambda: next(scans),
        sleep_fn=sleeps.append,
        write_fn=written.append,
    )

    assert exit_code == 0
    assert len(written) == 2
    assert "(not running)" in written[0]
    assert "(running)" in written[1]
    assert sleeps == [0.1]


def test_main_watch_with_candidate_includes_conflict_in_change_detection():
    findings_taken = (
        _finding(
            "Discord",
            True,
            ("/d.json",),
            [_hotkey("Discord", "ptt", HotkeyCombo(MOD_CONTROL, VK_SPACE))],
        ),
    )
    findings_clean = (_finding("Discord", True, ("/d.json",), ()),)
    sequence = iter([findings_taken, findings_clean])
    written = []

    exit_code = main(
        argv=["watch", "--candidate", "Ctrl+Space", "--max-ticks", "2", "--interval", "0"],
        scan_fn=lambda: next(sequence),
        sleep_fn=lambda _seconds: None,
        write_fn=written.append,
    )

    assert exit_code == 0
    assert len(written) == 2
    assert "CONFLICT" in written[0]
    assert "OK" in written[1]


def test_parse_combo_is_used_by_main_for_candidate_strings():
    findings = (
        _finding(
            "Discord",
            True,
            ("/d.json",),
            [_hotkey("Discord", "ptt", parse_combo("Ctrl+Shift+M"))],
        ),
    )
    written = []

    exit_code = main(
        argv=["scan", "--candidate", "ctrl+shift+m"],
        scan_fn=lambda: findings,
        write_fn=written.append,
    )

    assert exit_code == 0
    assert "CONFLICT  Ctrl+Shift+M" in "".join(written)

from unittest.mock import MagicMock

from ptt_conflict_detector.combo import HotkeyCombo
from ptt_conflict_detector.hotkey import (
    MOD_CONTROL,
    MOD_SHIFT,
)
from ptt_conflict_detector.scanner import (
    KNOWN_APPS,
    AppFinding,
    ConfiguredHotkey,
    KnownApp,
    expand_path,
    extract_obs_hotkeys,
    extract_steam_hotkeys,
    extract_teams_hotkeys,
    scan_known_apps,
)

VK_TAB = 0x09
VK_SPACE = 0x20
VK_M = 0x4D
VK_F10 = 0x79
VK_F12 = 0x7B


def test_expand_path_substitutes_env_vars():
    env = {"APPDATA": "/u/cfg"}
    assert (
        expand_path("${APPDATA}/discord/settings.json", env)
        == "/u/cfg/discord/settings.json"
    )


def test_expand_path_supports_env_vars_with_parens():
    env = {"PROGRAMFILES(X86)": "/c/Program Files (x86)"}
    assert (
        expand_path("${PROGRAMFILES(X86)}/Steam/config.vdf", env)
        == "/c/Program Files (x86)/Steam/config.vdf"
    )


def test_expand_path_returns_none_when_env_var_missing():
    assert expand_path("${NOPE}/foo", {}) is None


def test_extract_obs_hotkeys_decodes_known_section():
    text = (
        "[General]\n"
        "Name=Untitled\n"
        "\n"
        "[Hotkeys]\n"
        'OBSBasic.StartStreaming={"bindings":'
        '[{"key":"OBS_KEY_F10","modifiers":{"control":true}}]}\n'
        "OBSBasic.StopStreaming=[]\n"
        'OBSBasic.PushToTalk={"bindings":'
        '[{"key":"OBS_KEY_SPACE","modifiers":{}}]}\n'
    )

    result = extract_obs_hotkeys(text)

    assert ("OBSBasic.StartStreaming", HotkeyCombo(MOD_CONTROL, VK_F10)) in result
    assert ("OBSBasic.PushToTalk", HotkeyCombo(0, VK_SPACE)) in result


def test_extract_obs_hotkeys_ignores_lines_outside_hotkeys_section():
    text = (
        "[General]\n"
        'Stuff={"bindings":[{"key":"OBS_KEY_F10","modifiers":{}}]}\n'
    )
    assert extract_obs_hotkeys(text) == ()


def test_extract_obs_hotkeys_skips_invalid_json():
    text = (
        "[Hotkeys]\n"
        "OBSBasic.Bad=not-json\n"
        'OBSBasic.Good={"bindings":[{"key":"OBS_KEY_F12","modifiers":{}}]}\n'
    )

    assert extract_obs_hotkeys(text) == (
        ("OBSBasic.Good", HotkeyCombo(0, VK_F12)),
    )


def test_extract_steam_hotkeys_finds_screenshot_and_overlay_keys():
    text = (
        '"InstallConfigStore"\n'
        "{\n"
        '    "Steam"\n'
        "    {\n"
        '        "InGameOverlayScreenshotHotKey"     "KEY_F12"\n'
        '        "InGameOverlayShortcutKey"          "shift,KEY_TAB"\n'
        "    }\n"
        "}\n"
    )

    result = extract_steam_hotkeys(text)

    assert ("InGameOverlayScreenshotHotKey", HotkeyCombo(0, VK_F12)) in result
    assert ("InGameOverlayShortcutKey", HotkeyCombo(MOD_SHIFT, VK_TAB)) in result


def test_extract_steam_hotkeys_drops_values_that_do_not_parse():
    text = '"PublicKey"   "abcdefghij"\n"OverlayHotKey" "KEY_F12"\n'

    result = extract_steam_hotkeys(text)

    assert result == (("OverlayHotKey", HotkeyCombo(0, VK_F12)),)


def test_extract_teams_hotkeys_parses_combo_strings():
    text = '{"hotkeys": {"toggle_mute": "Ctrl+Shift+M"}}'

    assert extract_teams_hotkeys(text) == (
        ("toggle_mute", HotkeyCombo(MOD_CONTROL | MOD_SHIFT, VK_M)),
    )


def test_extract_teams_hotkeys_returns_empty_for_invalid_json():
    assert extract_teams_hotkeys("{not json}") == ()


def test_extract_teams_hotkeys_skips_unparseable_combos():
    text = '{"hotkeys": {"good": "Ctrl+M", "bad": "Nonsense+++"}}'

    assert extract_teams_hotkeys(text) == (
        ("good", HotkeyCombo(MOD_CONTROL, VK_M)),
    )


def test_extract_teams_hotkeys_tolerates_non_dict_hotkeys_field():
    assert extract_teams_hotkeys('{"hotkeys": "broken"}') == ()


def test_scan_marks_app_running_when_process_matches_case_insensitively():
    apps = (
        KnownApp(
            name="Test",
            process_names=("foo.exe",),
            config_paths=(),
            extractor=None,
        ),
    )

    result = scan_known_apps(apps, env={}, fs=MagicMock(), processes=("Foo.EXE",))

    assert result[0].running is True


def test_scan_marks_app_not_running_when_no_process_matches():
    apps = (
        KnownApp(
            name="Test",
            process_names=("foo.exe",),
            config_paths=(),
            extractor=None,
        ),
    )

    result = scan_known_apps(apps, env={}, fs=MagicMock(), processes=("bar.exe",))

    assert result[0].running is False


def test_scan_reads_config_files_when_present():
    fs = MagicMock()
    fs.exists.side_effect = lambda path: path == "/cfg/teams.json"
    fs.read_text.return_value = '{"hotkeys": {"mute": "Ctrl+M"}}'
    apps = (
        KnownApp(
            name="Teams",
            process_names=(),
            config_paths=("${HOME}/teams.json",),
            extractor=extract_teams_hotkeys,
        ),
    )

    result = scan_known_apps(apps, env={"HOME": "/cfg"}, fs=fs, processes=())

    assert result[0] == AppFinding(
        app="Teams",
        running=False,
        config_paths_found=("/cfg/teams.json",),
        hotkeys=(
            ConfiguredHotkey(
                app="Teams",
                purpose="mute",
                combo=HotkeyCombo(MOD_CONTROL, VK_M),
            ),
        ),
    )


def test_scan_skips_missing_config_files():
    fs = MagicMock()
    fs.exists.return_value = False
    apps = (
        KnownApp(
            name="Teams",
            process_names=(),
            config_paths=("${HOME}/teams.json",),
            extractor=extract_teams_hotkeys,
        ),
    )

    result = scan_known_apps(apps, env={"HOME": "/cfg"}, fs=fs, processes=())

    fs.read_text.assert_not_called()
    assert result[0].config_paths_found == ()
    assert result[0].hotkeys == ()


def test_scan_skips_paths_with_missing_env_vars():
    fs = MagicMock()
    apps = (
        KnownApp(
            name="Steam",
            process_names=(),
            config_paths=("${UNSET}/steam.vdf",),
            extractor=None,
        ),
    )

    result = scan_known_apps(apps, env={}, fs=fs, processes=())

    fs.exists.assert_not_called()
    assert result[0].config_paths_found == ()


def test_scan_tolerates_filesystem_read_errors():
    fs = MagicMock()
    fs.exists.return_value = True
    fs.read_text.side_effect = OSError("permission denied")
    apps = (
        KnownApp(
            name="Teams",
            process_names=(),
            config_paths=("${HOME}/teams.json",),
            extractor=extract_teams_hotkeys,
        ),
    )

    result = scan_known_apps(apps, env={"HOME": "/cfg"}, fs=fs, processes=())

    assert result[0].config_paths_found == ()
    assert result[0].hotkeys == ()


def test_scan_uses_default_registry_when_called_without_apps():
    result = scan_known_apps(env={}, fs=MagicMock(spec=["exists", "read_text"]), processes=())
    assert tuple(finding.app for finding in result) == tuple(
        app.name for app in KNOWN_APPS
    )


def test_known_apps_covers_all_four_target_offenders():
    names = {app.name for app in KNOWN_APPS}
    assert {"Discord", "OBS", "Steam", "Microsoft Teams"} <= names


def test_known_apps_discord_entry_has_no_extractor():
    discord = next(app for app in KNOWN_APPS if app.name == "Discord")
    assert discord.extractor is None
    assert "discord.exe" in discord.process_names

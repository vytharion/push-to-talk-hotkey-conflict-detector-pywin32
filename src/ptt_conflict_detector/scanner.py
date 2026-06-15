from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable, Optional

from ptt_conflict_detector.combo import VK_CODES, HotkeyCombo, parse_combo
from ptt_conflict_detector.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_WIN,
)


@dataclass(frozen=True)
class ConfiguredHotkey:
    app: str
    purpose: str
    combo: HotkeyCombo


@dataclass(frozen=True)
class AppFinding:
    app: str
    running: bool
    config_paths_found: tuple
    hotkeys: tuple


@dataclass(frozen=True)
class KnownApp:
    name: str
    process_names: tuple
    config_paths: tuple
    extractor: Optional[Callable]


_ENV_VAR_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_()]*)\}")


def expand_path(template, env):
    """Substitute ${VAR} segments in a path template using `env`.

    Returns None if any referenced variable is absent — the caller skips
    that candidate rather than crashing on a half-resolved path.
    """
    missing = []

    def replace(match):
        key = match.group(1)
        value = env.get(key)
        if value is None:
            missing.append(key)
            return ""
        return value

    expanded = _ENV_VAR_PATTERN.sub(replace, template)
    if missing:
        return None
    return expanded


_OBS_MOD_FLAGS = {
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "command": MOD_WIN,
}

_OBS_KEY_PREFIX = "OBS_KEY_"


def extract_obs_hotkeys(text):
    """Pull `(purpose, HotkeyCombo)` pairs out of an OBS basic.ini text body.

    Only the `[Hotkeys]` section is scanned. Each value is a JSON document
    listing one or more bindings; unparseable values are skipped so a
    single corrupt entry never sinks the whole scan.
    """
    pairs = _read_ini_section(text, "Hotkeys")
    results = []
    for purpose, value in pairs:
        results.extend(_parse_obs_binding(purpose, value))
    return tuple(results)


def _read_ini_section(text, section_name):
    target = f"[{section_name}]"
    in_section = False
    pairs = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_section = stripped == target
            continue
        if in_section and "=" in stripped:
            key, _, value = stripped.partition("=")
            pairs.append((key.strip(), value.strip()))
    return pairs


def _parse_obs_binding(purpose, value):
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return []
    bindings = decoded.get("bindings") if isinstance(decoded, dict) else None
    if not bindings:
        return []
    return list(_obs_binding_combos(purpose, bindings))


def _obs_binding_combos(purpose, bindings):
    for entry in bindings:
        combo = _obs_entry_to_combo(entry)
        if combo is not None:
            yield (purpose, combo)


def _obs_entry_to_combo(entry):
    if not isinstance(entry, dict):
        return None
    vk = _obs_key_to_vk(entry.get("key", ""))
    if vk is None:
        return None
    return HotkeyCombo(modifiers=_obs_modifiers(entry.get("modifiers")), vk_code=vk)


def _obs_key_to_vk(key_name):
    if not isinstance(key_name, str) or not key_name.startswith(_OBS_KEY_PREFIX):
        return None
    suffix = key_name[len(_OBS_KEY_PREFIX):].lower()
    return VK_CODES.get(suffix)


def _obs_modifiers(raw):
    if not isinstance(raw, dict):
        return 0
    mods = 0
    for name, flag in _OBS_MOD_FLAGS.items():
        if raw.get(name):
            mods |= flag
    return mods


_STEAM_MOD_FLAGS = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
}

_STEAM_KEY_PREFIX = "KEY_"

_STEAM_HOTKEY_PATTERN = re.compile(
    r'"([A-Za-z_]*[Kk]ey)"\s+"([^"]+)"'
)


def extract_steam_hotkeys(text):
    """Extract `(purpose, HotkeyCombo)` pairs from a Steam config.vdf body.

    VDF is not standardised, so the parser matches any `"<name>" "<value>"`
    pair where the name ends in `Key`/`key` and the value resolves to a
    known modifier+key combination. Unresolvable values silently drop.
    """
    results = []
    for match in _STEAM_HOTKEY_PATTERN.finditer(text):
        purpose = match.group(1)
        combo = _steam_value_to_combo(match.group(2))
        if combo is not None:
            results.append((purpose, combo))
    return tuple(results)


def _steam_value_to_combo(value):
    parts = [segment.strip() for segment in value.split(",") if segment.strip()]
    modifiers = 0
    key_part = None
    for part in parts:
        lowered = part.lower()
        if lowered in _STEAM_MOD_FLAGS:
            modifiers |= _STEAM_MOD_FLAGS[lowered]
            continue
        key_part = part
    if key_part is None:
        return None
    return _steam_key_to_combo(key_part, modifiers)


def _steam_key_to_combo(key_part, modifiers):
    base = key_part.removeprefix(_STEAM_KEY_PREFIX).lower()
    vk = VK_CODES.get(base)
    if vk is None:
        return None
    return HotkeyCombo(modifiers=modifiers, vk_code=vk)


def extract_teams_hotkeys(text):
    """Decode `(purpose, HotkeyCombo)` pairs from a Teams desktop-config.json body.

    The expected shape is `{"hotkeys": {"<purpose>": "<combo>"}}` where each
    combo is the same `Ctrl+Shift+M` form `parse_combo` accepts. Anything
    that fails to parse is dropped without raising.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return ()
    hotkeys_map = data.get("hotkeys") if isinstance(data, dict) else None
    if not isinstance(hotkeys_map, dict):
        return ()
    return tuple(_teams_pairs(hotkeys_map))


def _teams_pairs(hotkeys_map):
    for purpose, raw in hotkeys_map.items():
        combo = _teams_value_to_combo(raw)
        if combo is not None:
            yield (purpose, combo)


def _teams_value_to_combo(raw):
    if not isinstance(raw, str):
        return None
    try:
        return parse_combo(raw)
    except ValueError:
        return None


KNOWN_APPS = (
    KnownApp(
        name="Discord",
        process_names=("discord.exe", "discordptb.exe", "discordcanary.exe"),
        config_paths=(
            "${APPDATA}/discord/settings.json",
            "${APPDATA}/discordptb/settings.json",
            "${APPDATA}/discordcanary/settings.json",
        ),
        extractor=None,
    ),
    KnownApp(
        name="OBS",
        process_names=("obs64.exe", "obs32.exe", "obs.exe"),
        config_paths=(
            "${APPDATA}/obs-studio/basic/profiles/Untitled/basic.ini",
        ),
        extractor=extract_obs_hotkeys,
    ),
    KnownApp(
        name="Steam",
        process_names=("steam.exe",),
        config_paths=(
            "${PROGRAMFILES(X86)}/Steam/config/config.vdf",
            "${PROGRAMFILES}/Steam/config/config.vdf",
        ),
        extractor=extract_steam_hotkeys,
    ),
    KnownApp(
        name="Microsoft Teams",
        process_names=("teams.exe", "ms-teams.exe"),
        config_paths=(
            "${APPDATA}/Microsoft/Teams/desktop-config.json",
        ),
        extractor=extract_teams_hotkeys,
    ),
)


class _DefaultFS:
    @staticmethod
    def exists(path):
        from pathlib import Path

        return Path(path).is_file()

    @staticmethod
    def read_text(path):
        from pathlib import Path

        return Path(path).read_text(encoding="utf-8")


def _default_env():
    import os

    return os.environ


def _default_fs():
    return _DefaultFS()


def scan_known_apps(known_apps=KNOWN_APPS, env=None, fs=None, processes=()):
    """Walk a registry of known offenders and report presence + claimed hotkeys.

    `env` provides path expansion (defaults to `os.environ`), `fs` provides
    `exists`/`read_text` for config files (defaults to a real filesystem),
    and `processes` is an iterable of currently-running executable names
    the caller has already enumerated.
    """
    effective_env = env if env is not None else _default_env()
    effective_fs = fs if fs is not None else _default_fs()
    process_names = _lower_set(processes)
    return tuple(
        _scan_app(app, effective_env, effective_fs, process_names)
        for app in known_apps
    )


def _lower_set(processes):
    return {str(name).lower() for name in processes}


def _scan_app(app, env, fs, process_names):
    running = any(name in process_names for name in app.process_names)
    found_paths = []
    hotkeys = []
    for template in app.config_paths:
        path = expand_path(template, env)
        if path is None:
            continue
        contents = _read_if_exists(fs, path)
        if contents is None:
            continue
        found_paths.append(path)
        hotkeys.extend(_extract(app, contents))
    return AppFinding(
        app=app.name,
        running=running,
        config_paths_found=tuple(found_paths),
        hotkeys=tuple(
            ConfiguredHotkey(app=app.name, purpose=purpose, combo=combo)
            for purpose, combo in hotkeys
        ),
    )


def _read_if_exists(fs, path):
    if not fs.exists(path):
        return None
    try:
        return fs.read_text(path)
    except OSError:
        return None


def _extract(app, contents):
    if app.extractor is None:
        return ()
    return app.extractor(contents)

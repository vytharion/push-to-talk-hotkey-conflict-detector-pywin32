from __future__ import annotations

from dataclasses import dataclass

from ptt_conflict_detector.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_WIN,
)


@dataclass(frozen=True)
class HotkeyCombo:
    modifiers: int
    vk_code: int

    def as_tuple(self):
        return (self.modifiers, self.vk_code)


MODIFIER_FLAGS = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "super": MOD_WIN,
}

_MODIFIER_PRINT_ORDER = (
    ("Ctrl", MOD_CONTROL),
    ("Alt", MOD_ALT),
    ("Shift", MOD_SHIFT),
    ("Win", MOD_WIN),
)


def _build_vk_lookup():
    codes = {
        "space": 0x20,
        "enter": 0x0D,
        "return": 0x0D,
        "tab": 0x09,
        "escape": 0x1B,
        "esc": 0x1B,
        "backspace": 0x08,
    }
    for offset in range(26):
        codes[chr(ord("a") + offset)] = 0x41 + offset
    for digit in range(10):
        codes[str(digit)] = 0x30 + digit
    for fn in range(1, 25):
        codes[f"f{fn}"] = 0x6F + fn
    return codes


def _build_vk_print_names():
    names = {
        0x20: "Space",
        0x0D: "Enter",
        0x09: "Tab",
        0x1B: "Escape",
        0x08: "Backspace",
    }
    for offset in range(26):
        names[0x41 + offset] = chr(ord("A") + offset)
    for digit in range(10):
        names[0x30 + digit] = str(digit)
    for fn in range(1, 25):
        names[0x6F + fn] = f"F{fn}"
    return names


VK_CODES = _build_vk_lookup()
_VK_PRINT_NAMES = _build_vk_print_names()


def parse_combo(text):
    """Parse a string like 'Ctrl+Shift+F12' into a HotkeyCombo.

    Case-insensitive. Modifier order does not matter. Exactly one
    non-modifier key must be present; everything else must be a known
    modifier name.
    """
    segments = _split_segments(text)
    modifiers, key_part = _partition_segments(segments, text)
    return HotkeyCombo(modifiers=modifiers, vk_code=_resolve_vk(key_part, text))


def format_combo(combo):
    """Render a HotkeyCombo back into the 'Ctrl+Shift+F12' form parse_combo accepts."""
    parts = [name for name, flag in _MODIFIER_PRINT_ORDER if combo.modifiers & flag]
    parts.append(_VK_PRINT_NAMES.get(combo.vk_code, f"0x{combo.vk_code:02X}"))
    return "+".join(parts)


def _split_segments(text):
    raw = [segment.strip() for segment in text.split("+")]
    if any(segment == "" for segment in raw):
        raise ValueError(f"empty segment in combo {text!r}")
    return raw


def _partition_segments(segments, text):
    modifiers = 0
    key_part = None
    for segment in segments:
        lowered = segment.lower()
        if lowered in MODIFIER_FLAGS:
            modifiers |= MODIFIER_FLAGS[lowered]
            continue
        key_part = _record_key_segment(key_part, segment, text)
    if key_part is None:
        raise ValueError(f"no non-modifier key in combo {text!r}")
    return modifiers, key_part


def _record_key_segment(existing, segment, text):
    if existing is not None:
        raise ValueError(
            f"multiple non-modifier keys in combo {text!r}: "
            f"{existing!r} and {segment!r}"
        )
    return segment


def _resolve_vk(key_part, text):
    lowered = key_part.lower()
    if lowered not in VK_CODES:
        raise ValueError(f"unknown key {key_part!r} in combo {text!r}")
    return VK_CODES[lowered]

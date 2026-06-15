import pytest

from ptt_conflict_detector.combo import (
    HotkeyCombo,
    format_combo,
    parse_combo,
)
from ptt_conflict_detector.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_WIN,
)

VK_BACKSPACE = 0x08
VK_TAB = 0x09
VK_ENTER = 0x0D
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_A = 0x41
VK_F1 = 0x70
VK_F12 = 0x7B
VK_F24 = 0x87


def test_parse_combo_recognizes_ctrl_shift_f12():
    combo = parse_combo("Ctrl+Shift+F12")
    assert combo == HotkeyCombo(modifiers=MOD_CONTROL | MOD_SHIFT, vk_code=VK_F12)


def test_parse_combo_is_case_insensitive_for_modifiers_and_keys():
    combo = parse_combo("cTrL+sHiFt+f12")
    assert combo == HotkeyCombo(modifiers=MOD_CONTROL | MOD_SHIFT, vk_code=VK_F12)


def test_parse_combo_supports_win_modifier_and_space_key():
    combo = parse_combo("Win+Space")
    assert combo == HotkeyCombo(modifiers=MOD_WIN, vk_code=VK_SPACE)


def test_parse_combo_supports_named_keys_and_letter_keys():
    assert parse_combo("Alt+A") == HotkeyCombo(modifiers=MOD_ALT, vk_code=VK_A)
    assert parse_combo("Enter") == HotkeyCombo(modifiers=0, vk_code=VK_ENTER)
    assert parse_combo("Tab") == HotkeyCombo(modifiers=0, vk_code=VK_TAB)
    assert parse_combo("Escape") == HotkeyCombo(modifiers=0, vk_code=VK_ESCAPE)
    assert parse_combo("Backspace") == HotkeyCombo(modifiers=0, vk_code=VK_BACKSPACE)


def test_parse_combo_supports_full_function_key_range():
    assert parse_combo("F1") == HotkeyCombo(modifiers=0, vk_code=VK_F1)
    assert parse_combo("F24") == HotkeyCombo(modifiers=0, vk_code=VK_F24)


def test_parse_combo_accepts_modifier_order_in_any_arrangement():
    a = parse_combo("Ctrl+Alt+Shift+A")
    b = parse_combo("Shift+Ctrl+Alt+A")
    assert a == b
    assert a.modifiers == MOD_CONTROL | MOD_ALT | MOD_SHIFT


def test_parse_combo_rejects_unknown_key_name():
    with pytest.raises(ValueError, match="unknown key"):
        parse_combo("Ctrl+Banana")


def test_parse_combo_rejects_multiple_non_modifier_keys():
    with pytest.raises(ValueError, match="multiple"):
        parse_combo("F1+F2")


def test_parse_combo_rejects_combo_with_only_modifiers():
    with pytest.raises(ValueError, match="no non-modifier key"):
        parse_combo("Ctrl+Shift")


def test_parse_combo_rejects_empty_segments():
    with pytest.raises(ValueError, match="empty segment"):
        parse_combo("Ctrl++F12")
    with pytest.raises(ValueError, match="empty segment"):
        parse_combo("+F12")
    with pytest.raises(ValueError, match="empty segment"):
        parse_combo("F12+")


def test_format_combo_orders_modifiers_canonically():
    combo = HotkeyCombo(
        modifiers=MOD_SHIFT | MOD_CONTROL | MOD_ALT | MOD_WIN, vk_code=VK_F12
    )
    assert format_combo(combo) == "Ctrl+Alt+Shift+Win+F12"


def test_format_combo_renders_lone_key_with_no_modifiers():
    assert format_combo(HotkeyCombo(modifiers=0, vk_code=VK_SPACE)) == "Space"


def test_format_combo_round_trips_through_parse():
    text = "Ctrl+Alt+Shift+Win+A"
    assert format_combo(parse_combo(text)) == text


def test_format_combo_emits_hex_for_unknown_vk_code():
    combo = HotkeyCombo(modifiers=0, vk_code=0xAB)
    assert format_combo(combo) == "0xAB"


def test_combo_as_tuple_matches_modifier_and_vk_pair():
    combo = HotkeyCombo(modifiers=MOD_ALT, vk_code=VK_F12)
    assert combo.as_tuple() == (MOD_ALT, VK_F12)

from unittest.mock import MagicMock, call

import pytest

from ptt_conflict_detector.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    WM_HOTKEY,
    HotkeyEvent,
    HotkeyRegistrar,
    decode_wm_hotkey,
)

VK_F12 = 0x7B
VK_SPACE = 0x20


def _wm_hotkey_msg(hotkey_id, modifiers, vk_code, hwnd="hwnd"):
    lparam = ((vk_code & 0xFFFF) << 16) | (modifiers & 0xFFFF)
    return (hwnd, WM_HOTKEY, hotkey_id, lparam)


def test_decode_wm_hotkey_extracts_id_modifiers_and_vk_code():
    msg = _wm_hotkey_msg(hotkey_id=1, modifiers=MOD_CONTROL | MOD_SHIFT, vk_code=VK_F12)

    event = decode_wm_hotkey(msg)

    assert event == HotkeyEvent(
        hotkey_id=1,
        modifiers=MOD_CONTROL | MOD_SHIFT,
        vk_code=VK_F12,
    )


def test_decode_wm_hotkey_handles_zero_modifiers():
    msg = _wm_hotkey_msg(hotkey_id=42, modifiers=0, vk_code=VK_SPACE)

    event = decode_wm_hotkey(msg)

    assert event.modifiers == 0
    assert event.vk_code == VK_SPACE
    assert event.hotkey_id == 42


def test_decode_wm_hotkey_isolates_low_and_high_words_of_lparam():
    # high word leaking into low word would corrupt modifiers; verify masking.
    msg = ("hwnd", WM_HOTKEY, 7, (0xABCD << 16) | 0x000F)

    event = decode_wm_hotkey(msg)

    assert event.modifiers == 0x000F
    assert event.vk_code == 0xABCD


def test_decode_wm_hotkey_rejects_non_hotkey_message():
    msg = ("hwnd", 0x0100, 1, 0)  # WM_KEYDOWN, not WM_HOTKEY

    with pytest.raises(ValueError, match="WM_HOTKEY"):
        decode_wm_hotkey(msg)


def test_register_delegates_to_win32_register_hotkey():
    fake_win32 = MagicMock()
    registrar = HotkeyRegistrar(win32=fake_win32)

    registrar.register(hwnd=0, hotkey_id=1, modifiers=MOD_ALT, vk_code=VK_F12)

    fake_win32.RegisterHotKey.assert_called_once_with(0, 1, MOD_ALT, VK_F12)
    assert registrar.registered == ((0, 1),)


def test_unregister_delegates_and_drops_entry():
    fake_win32 = MagicMock()
    registrar = HotkeyRegistrar(win32=fake_win32)
    registrar.register(hwnd=0, hotkey_id=1, modifiers=MOD_ALT, vk_code=VK_F12)

    registrar.unregister(hwnd=0, hotkey_id=1)

    fake_win32.UnregisterHotKey.assert_called_once_with(0, 1)
    assert registrar.registered == ()


def test_unregister_all_releases_every_registered_hotkey():
    fake_win32 = MagicMock()
    registrar = HotkeyRegistrar(win32=fake_win32)
    registrar.register(hwnd=0, hotkey_id=1, modifiers=MOD_ALT, vk_code=VK_F12)
    registrar.register(hwnd=0, hotkey_id=2, modifiers=MOD_CONTROL, vk_code=VK_SPACE)

    registrar.unregister_all()

    assert fake_win32.UnregisterHotKey.call_args_list == [
        call(0, 1),
        call(0, 2),
    ]
    assert registrar.registered == ()


def test_register_lazy_imports_win32gui_only_on_use():
    fake_win32 = MagicMock()
    loader = MagicMock(return_value=fake_win32)

    registrar = HotkeyRegistrar()
    registrar._loader = loader

    loader.assert_not_called()

    registrar.register(hwnd=0, hotkey_id=1, modifiers=MOD_ALT, vk_code=VK_F12)

    loader.assert_called_once_with()
    fake_win32.RegisterHotKey.assert_called_once_with(0, 1, MOD_ALT, VK_F12)

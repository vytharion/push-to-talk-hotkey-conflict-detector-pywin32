from unittest.mock import MagicMock

import pytest

from ptt_conflict_detector.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    HotkeyRegistrar,
)
from ptt_conflict_detector.probe import (
    ERROR_HOTKEY_ALREADY_REGISTERED,
    HotkeyAvailability,
    HotkeyProbe,
    snapshot_combos,
)

VK_F12 = 0x7B
VK_SPACE = 0x20
VK_A = 0x41


class _Win32Error(Exception):
    def __init__(self, winerror, message=""):
        super().__init__(message)
        self.winerror = winerror


def test_probe_reports_free_when_register_succeeds():
    fake_win32 = MagicMock()
    probe = HotkeyProbe(win32=fake_win32, probe_id=999)

    assert probe.is_in_use(MOD_ALT, VK_F12) is False
    fake_win32.RegisterHotKey.assert_called_once_with(0, 999, MOD_ALT, VK_F12)
    fake_win32.UnregisterHotKey.assert_called_once_with(0, 999)


def test_probe_reports_in_use_when_register_raises_already_registered():
    fake_win32 = MagicMock()
    fake_win32.RegisterHotKey.side_effect = _Win32Error(
        ERROR_HOTKEY_ALREADY_REGISTERED, "hotkey already registered"
    )
    probe = HotkeyProbe(win32=fake_win32)

    assert probe.is_in_use(MOD_CONTROL, VK_SPACE) is True
    fake_win32.UnregisterHotKey.assert_not_called()


def test_probe_propagates_unexpected_register_errors():
    fake_win32 = MagicMock()
    fake_win32.RegisterHotKey.side_effect = _Win32Error(5, "access denied")
    probe = HotkeyProbe(win32=fake_win32)

    with pytest.raises(_Win32Error):
        probe.is_in_use(MOD_SHIFT, VK_A)
    fake_win32.UnregisterHotKey.assert_not_called()


def test_probe_many_returns_one_result_per_combo():
    fake_win32 = MagicMock()
    fake_win32.RegisterHotKey.side_effect = [
        None,
        _Win32Error(ERROR_HOTKEY_ALREADY_REGISTERED),
    ]
    probe = HotkeyProbe(win32=fake_win32)

    result = probe.probe_many([(MOD_ALT, VK_F12), (MOD_CONTROL, VK_SPACE)])

    assert result == {
        (MOD_ALT, VK_F12): False,
        (MOD_CONTROL, VK_SPACE): True,
    }


def test_probe_lazy_imports_win32gui_only_on_use():
    fake_win32 = MagicMock()
    loader = MagicMock(return_value=fake_win32)

    probe = HotkeyProbe()
    probe._loader = loader

    loader.assert_not_called()

    probe.is_in_use(MOD_ALT, VK_F12)

    loader.assert_called_once_with()


def test_registrar_exposes_bindings_with_modifiers_and_vk_code():
    fake_win32 = MagicMock()
    registrar = HotkeyRegistrar(win32=fake_win32)
    registrar.register(hwnd=0, hotkey_id=1, modifiers=MOD_ALT, vk_code=VK_F12)
    registrar.register(hwnd=0, hotkey_id=2, modifiers=MOD_CONTROL, vk_code=VK_SPACE)

    bindings = registrar.bindings

    assert len(bindings) == 2
    assert (bindings[0].modifiers, bindings[0].vk_code) == (MOD_ALT, VK_F12)
    assert (bindings[1].modifiers, bindings[1].vk_code) == (MOD_CONTROL, VK_SPACE)


def test_snapshot_classifies_owned_taken_and_free_combos():
    registrar = HotkeyRegistrar(win32=MagicMock())
    registrar.register(hwnd=0, hotkey_id=1, modifiers=MOD_ALT, vk_code=VK_F12)

    fake_probe_win32 = MagicMock()

    def fake_register(hwnd, probe_id, modifiers, vk_code):
        if (modifiers, vk_code) == (MOD_CONTROL, VK_SPACE):
            raise _Win32Error(ERROR_HOTKEY_ALREADY_REGISTERED)

    fake_probe_win32.RegisterHotKey.side_effect = fake_register
    probe = HotkeyProbe(win32=fake_probe_win32)

    combos = [(MOD_ALT, VK_F12), (MOD_CONTROL, VK_SPACE), (MOD_SHIFT, VK_A)]
    report = snapshot_combos(combos, registrar, probe)

    assert report == (
        HotkeyAvailability(modifiers=MOD_ALT, vk_code=VK_F12, state="owned"),
        HotkeyAvailability(modifiers=MOD_CONTROL, vk_code=VK_SPACE, state="taken"),
        HotkeyAvailability(modifiers=MOD_SHIFT, vk_code=VK_A, state="free"),
    )
    assert fake_probe_win32.RegisterHotKey.call_count == 2

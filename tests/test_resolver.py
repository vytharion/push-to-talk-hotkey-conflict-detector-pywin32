from unittest.mock import MagicMock

from ptt_conflict_detector.combo import HotkeyCombo
from ptt_conflict_detector.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    HotkeyRegistrar,
)
from ptt_conflict_detector.probe import (
    ERROR_HOTKEY_ALREADY_REGISTERED,
    HotkeyProbe,
)
from ptt_conflict_detector.resolver import (
    HotkeyResolution,
    resolve_first_available,
)

VK_F12 = 0x7B
VK_SPACE = 0x20
VK_A = 0x41


class _Win32Error(Exception):
    def __init__(self, winerror, message=""):
        super().__init__(message)
        self.winerror = winerror


def _taken_for(taken_set):
    def fake_register(hwnd, probe_id, modifiers, vk_code):
        if (modifiers, vk_code) in taken_set:
            raise _Win32Error(ERROR_HOTKEY_ALREADY_REGISTERED)

    return fake_register


def test_resolve_returns_first_candidate_when_free():
    fake_probe_win32 = MagicMock()
    probe = HotkeyProbe(win32=fake_probe_win32)
    registrar = HotkeyRegistrar(win32=MagicMock())

    candidates = [
        HotkeyCombo(MOD_ALT, VK_F12),
        HotkeyCombo(MOD_CONTROL, VK_SPACE),
    ]

    result = resolve_first_available(candidates, registrar, probe)

    assert result == HotkeyResolution(
        chosen=HotkeyCombo(MOD_ALT, VK_F12), conflicts=()
    )
    assert fake_probe_win32.RegisterHotKey.call_count == 1


def test_resolve_falls_back_to_next_candidate_when_first_is_taken():
    fake_probe_win32 = MagicMock()
    fake_probe_win32.RegisterHotKey.side_effect = _taken_for(
        {(MOD_ALT, VK_F12)}
    )
    probe = HotkeyProbe(win32=fake_probe_win32)
    registrar = HotkeyRegistrar(win32=MagicMock())

    candidates = [
        HotkeyCombo(MOD_ALT, VK_F12),
        HotkeyCombo(MOD_CONTROL, VK_SPACE),
    ]

    result = resolve_first_available(candidates, registrar, probe)

    assert result.chosen == HotkeyCombo(MOD_CONTROL, VK_SPACE)
    assert result.conflicts == (HotkeyCombo(MOD_ALT, VK_F12),)


def test_resolve_returns_owned_combo_without_probing_the_os():
    registrar = HotkeyRegistrar(win32=MagicMock())
    registrar.register(hwnd=0, hotkey_id=1, modifiers=MOD_ALT, vk_code=VK_F12)

    fake_probe_win32 = MagicMock()
    probe = HotkeyProbe(win32=fake_probe_win32)

    candidates = [HotkeyCombo(MOD_ALT, VK_F12)]
    result = resolve_first_available(candidates, registrar, probe)

    assert result.chosen == HotkeyCombo(MOD_ALT, VK_F12)
    assert result.conflicts == ()
    fake_probe_win32.RegisterHotKey.assert_not_called()


def test_resolve_returns_none_when_every_candidate_is_taken():
    fake_probe_win32 = MagicMock()
    fake_probe_win32.RegisterHotKey.side_effect = _Win32Error(
        ERROR_HOTKEY_ALREADY_REGISTERED
    )
    probe = HotkeyProbe(win32=fake_probe_win32)
    registrar = HotkeyRegistrar(win32=MagicMock())

    candidates = [
        HotkeyCombo(MOD_ALT, VK_F12),
        HotkeyCombo(MOD_CONTROL, VK_SPACE),
        HotkeyCombo(MOD_SHIFT, VK_A),
    ]

    result = resolve_first_available(candidates, registrar, probe)

    assert result.chosen is None
    assert result.conflicts == tuple(candidates)


def test_resolve_handles_empty_candidate_list():
    result = resolve_first_available(
        [],
        HotkeyRegistrar(win32=MagicMock()),
        HotkeyProbe(win32=MagicMock()),
    )

    assert result == HotkeyResolution(chosen=None, conflicts=())


def test_resolve_stops_probing_after_first_available_hit():
    fake_probe_win32 = MagicMock()
    fake_probe_win32.RegisterHotKey.side_effect = _taken_for(
        {(MOD_ALT, VK_F12)}
    )
    probe = HotkeyProbe(win32=fake_probe_win32)
    registrar = HotkeyRegistrar(win32=MagicMock())

    candidates = [
        HotkeyCombo(MOD_ALT, VK_F12),
        HotkeyCombo(MOD_CONTROL, VK_SPACE),
        HotkeyCombo(MOD_SHIFT, VK_A),
    ]

    resolve_first_available(candidates, registrar, probe)

    probed_combos = [
        (call.args[2], call.args[3])
        for call in fake_probe_win32.RegisterHotKey.call_args_list
    ]
    assert probed_combos == [(MOD_ALT, VK_F12), (MOD_CONTROL, VK_SPACE)]

from __future__ import annotations

from dataclasses import dataclass

WM_HOTKEY = 0x0312

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000


@dataclass(frozen=True)
class HotkeyEvent:
    hotkey_id: int
    modifiers: int
    vk_code: int


def decode_wm_hotkey(msg):
    _hwnd, message, wparam, lparam = msg
    if message != WM_HOTKEY:
        raise ValueError(
            f"expected WM_HOTKEY ({WM_HOTKEY:#06x}), got {message:#06x}"
        )
    return HotkeyEvent(
        hotkey_id=wparam,
        modifiers=lparam & 0xFFFF,
        vk_code=(lparam >> 16) & 0xFFFF,
    )


def _default_win32():
    import win32gui

    return win32gui


class HotkeyRegistrar:
    def __init__(self, win32=None):
        self._win32 = win32
        self._loader = _default_win32
        self._registered: list[tuple[object, int]] = []

    def _gui(self):
        if self._win32 is None:
            self._win32 = self._loader()
        return self._win32

    def register(self, hwnd, hotkey_id, modifiers, vk_code):
        self._gui().RegisterHotKey(hwnd, hotkey_id, modifiers, vk_code)
        self._registered.append((hwnd, hotkey_id))

    def unregister(self, hwnd, hotkey_id):
        self._gui().UnregisterHotKey(hwnd, hotkey_id)
        self._registered = [
            entry for entry in self._registered if entry != (hwnd, hotkey_id)
        ]

    def unregister_all(self):
        for hwnd, hotkey_id in list(self._registered):
            self.unregister(hwnd, hotkey_id)

    @property
    def registered(self):
        return tuple(self._registered)

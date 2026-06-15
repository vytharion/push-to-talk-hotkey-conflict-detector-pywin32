from __future__ import annotations

from dataclasses import dataclass

ERROR_HOTKEY_ALREADY_REGISTERED = 1409


def _default_win32():
    import win32gui

    return win32gui


@dataclass(frozen=True)
class HotkeyAvailability:
    modifiers: int
    vk_code: int
    state: str


class HotkeyProbe:
    """Probe whether a (modifiers, vk_code) chord is currently claimed.

    Windows exposes no query API for hotkey ownership; the only signal is
    RegisterHotKey itself. A successful call means the combo was free at
    the moment of the probe — we release it immediately so the probe leaves
    no residual claim. Failure with winerror 1409 means another process
    already owns the chord.
    """

    def __init__(self, win32=None, probe_id=0xBFFF):
        self._win32 = win32
        self._loader = _default_win32
        self._probe_id = probe_id

    def _gui(self):
        if self._win32 is None:
            self._win32 = self._loader()
        return self._win32

    def is_in_use(self, modifiers, vk_code):
        gui = self._gui()
        try:
            gui.RegisterHotKey(0, self._probe_id, modifiers, vk_code)
        except Exception as exc:
            if _is_already_registered_error(exc):
                return True
            raise
        gui.UnregisterHotKey(0, self._probe_id)
        return False

    def probe_many(self, combos):
        return {combo: self.is_in_use(*combo) for combo in combos}


def _is_already_registered_error(exc):
    return getattr(exc, "winerror", None) == ERROR_HOTKEY_ALREADY_REGISTERED


def snapshot_combos(combos, registrar, probe):
    """Classify each combo as 'owned' (our registrar holds it), 'taken'
    (some other process holds it), or 'free' (nobody does).

    Owned combos short-circuit the probe — re-registering a chord we
    already own would either no-op or raise depending on the host, and
    either way the answer is already known without touching the OS.
    """
    owned = {(b.modifiers, b.vk_code) for b in registrar.bindings}
    return tuple(
        HotkeyAvailability(
            modifiers=combo[0],
            vk_code=combo[1],
            state=_classify(combo, owned, probe),
        )
        for combo in combos
    )


def _classify(combo, owned, probe):
    if combo in owned:
        return "owned"
    if probe.is_in_use(*combo):
        return "taken"
    return "free"

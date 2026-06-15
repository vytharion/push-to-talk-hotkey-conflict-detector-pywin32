from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ptt_conflict_detector.combo import HotkeyCombo


@dataclass(frozen=True)
class HotkeyResolution:
    """Outcome of walking a candidate list looking for the first usable chord.

    `chosen` is the combo we would claim — either one we already own or one
    the probe reports as free. `conflicts` lists every candidate that came
    before it and was already taken by another process.
    """

    chosen: Optional[HotkeyCombo]
    conflicts: tuple


def resolve_first_available(candidates, registrar, probe):
    owned = {(b.modifiers, b.vk_code) for b in registrar.bindings}
    conflicts = []
    for combo in candidates:
        state = _classify_candidate(combo, owned, probe)
        if state != "taken":
            return HotkeyResolution(chosen=combo, conflicts=tuple(conflicts))
        conflicts.append(combo)
    return HotkeyResolution(chosen=None, conflicts=tuple(conflicts))


def _classify_candidate(combo, owned, probe):
    if combo.as_tuple() in owned:
        return "owned"
    if probe.is_in_use(*combo.as_tuple()):
        return "taken"
    return "free"

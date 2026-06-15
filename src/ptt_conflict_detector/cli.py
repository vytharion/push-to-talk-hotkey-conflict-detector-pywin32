from __future__ import annotations

import argparse
import sys
import time

from ptt_conflict_detector.combo import format_combo, parse_combo
from ptt_conflict_detector.scanner import KNOWN_APPS, scan_known_apps


def find_conflicts(candidate, findings):
    """Return tuples of (app, purpose) where `candidate` matches a scanned hotkey.

    Comparison is by `HotkeyCombo` equality — same modifier bitmask + same
    vk_code. A non-empty result means at least one configured app already
    owns the chord and will swallow the keypress.
    """
    matches = []
    for finding in findings:
        for hotkey in finding.hotkeys:
            if hotkey.combo == candidate:
                matches.append((finding.app, hotkey.purpose))
    return tuple(matches)


def format_scan_report(findings):
    """Render scanned findings as a human-readable, line-oriented report.

    Output is stable: blank lines separate apps and the trailing newline is
    present so callers can compare two reports for equality across watch
    ticks without trimming whitespace.
    """
    sections = [_format_finding_section(finding) for finding in findings]
    body = "\n\n".join(sections).rstrip()
    return body + "\n"


def _format_finding_section(finding):
    status = "running" if finding.running else "not running"
    lines = [f"== {finding.app} ({status}) =="]
    lines.extend(_format_config_paths(finding))
    lines.extend(_format_hotkeys(finding))
    return "\n".join(lines)


def _format_config_paths(finding):
    if not finding.config_paths_found:
        return ["  no config files found"]
    return [f"  config: {path}" for path in finding.config_paths_found]


def _format_hotkeys(finding):
    if not finding.config_paths_found:
        return []
    if not finding.hotkeys:
        return ["  no hotkeys parsed"]
    return [
        f"  {hotkey.purpose}: {format_combo(hotkey.combo)}"
        for hotkey in finding.hotkeys
    ]


def format_conflict_report(candidates, findings):
    """For each candidate combo, list every (app, purpose) that already claims it.

    `OK` lines mean nothing in the scan owns that chord; `CONFLICT` lines
    include indented bullets identifying who took it and why.
    """
    lines = [_format_candidate_line(candidate, findings) for candidate in candidates]
    return "\n".join(line for line in lines if line) + "\n"


def _format_candidate_line(candidate, findings):
    conflicts = find_conflicts(candidate, findings)
    label = format_combo(candidate)
    if not conflicts:
        return f"OK    {label} — no conflicts found"
    header = f"CONFLICT  {label}"
    bullets = [f"    - claimed by {app} for {purpose}" for app, purpose in conflicts]
    return "\n".join([header, *bullets])


def watch(scan_fn, render_fn, sleep_fn, write_fn, interval, max_ticks):
    """Re-scan every `interval` seconds and emit ONLY when output changes.

    `max_ticks` caps the loop so tests are bounded; production passes a
    large sentinel and relies on SIGINT to stop. Sleep happens between
    ticks but never after the final one — otherwise a finite test would
    waste real time on the last sleep.
    """
    previous = None
    for tick in range(max_ticks):
        findings = scan_fn()
        rendered = render_fn(findings)
        if rendered != previous:
            write_fn(rendered)
            previous = rendered
        if tick + 1 < max_ticks:
            sleep_fn(interval)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ptt-conflict-detector",
        description="Detect hotkey conflicts that break push-to-talk on Windows.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scan_p = sub.add_parser(
        "scan",
        help="Scan known offenders once and print their claimed hotkeys.",
    )
    _add_candidate_arg(scan_p)
    scan_p.add_argument(
        "--exit-on-conflict",
        action="store_true",
        help="Exit with code 1 if any candidate is already claimed by a scanned app.",
    )

    watch_p = sub.add_parser(
        "watch",
        help="Continuously re-scan and emit when the report changes.",
    )
    watch_p.add_argument("--interval", type=float, default=5.0)
    watch_p.add_argument("--max-ticks", type=int, default=10**9)
    _add_candidate_arg(watch_p)

    return parser


def _add_candidate_arg(subparser):
    subparser.add_argument(
        "--candidate",
        action="append",
        default=[],
        metavar="COMBO",
        help="Candidate hotkey to flag as conflicting (e.g. 'Ctrl+Space'). Repeatable.",
    )


def _parse_candidates(raw_values):
    return tuple(parse_combo(value) for value in raw_values)


def _default_scan_fn():
    return lambda: scan_known_apps(KNOWN_APPS)


def _has_any_conflict(candidates, findings):
    return any(find_conflicts(candidate, findings) for candidate in candidates)


def _build_renderer(candidates):
    if not candidates:
        return format_scan_report
    def render(findings):
        return format_scan_report(findings) + format_conflict_report(candidates, findings)
    return render


def main(argv=None, scan_fn=None, sleep_fn=None, write_fn=None):
    """CLI entrypoint. Dependencies are injectable so tests can drive it offline.

    Returns the integer exit status — 0 on success, 2 when a candidate combo
    fails to parse. `scan_fn` returns the findings tuple; the production
    default uses the bundled registry but does not enumerate running
    processes (callers would normally pipe in `tasklist` output).
    """
    args = build_parser().parse_args(argv)
    write = write_fn or sys.stdout.write
    sleep = sleep_fn or time.sleep
    scanner = scan_fn or _default_scan_fn()

    try:
        candidates = _parse_candidates(args.candidate)
    except ValueError as exc:
        write(f"error: {exc}\n")
        return 2

    render = _build_renderer(candidates)
    if args.command == "scan":
        findings = scanner()
        write(render(findings))
        if getattr(args, "exit_on_conflict", False) and _has_any_conflict(candidates, findings):
            return 1
        return 0
    if args.command == "watch":
        watch(
            scan_fn=scanner,
            render_fn=render,
            sleep_fn=sleep,
            write_fn=write,
            interval=args.interval,
            max_ticks=args.max_ticks,
        )
        return 0
    return 1

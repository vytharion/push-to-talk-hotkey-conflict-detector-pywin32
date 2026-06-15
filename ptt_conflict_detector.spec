# PyInstaller spec for the ptt-conflict-detector single-file binary.
#
# Invoke from the codebase root:
#   pip install pyinstaller
#   pyinstaller ptt_conflict_detector.spec
#
# Output appears under dist/ptt-conflict-detector(.exe).
#
# `Analysis`, `PYZ`, and `EXE` are injected at runtime by PyInstaller,
# so this file is not importable as plain Python.

block_cipher = None

a = Analysis(
    ["src/ptt_conflict_detector/__main__.py"],
    pathex=["src"],
    binaries=[],
    datas=[],
    hiddenimports=[
        "ptt_conflict_detector.cli",
        "ptt_conflict_detector.combo",
        "ptt_conflict_detector.hotkey",
        "ptt_conflict_detector.message_pump",
        "ptt_conflict_detector.probe",
        "ptt_conflict_detector.resolver",
        "ptt_conflict_detector.scanner",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ptt-conflict-detector",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    target_arch=None,
)

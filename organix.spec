# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

# Collect any hidden submodules from organix
hidden_imports = [
    'organix',
    'organix.core',
    'organix.core.exceptions',
    'organix.core.file_ops',
    'organix.core.history',
    'organix.core.history_db',
    'organix.core.quarantine',
    'organix.core.safety',
    'organix.core.scanner',
    'organix.core.taxonomy',
    'organix.core.undo',
    'organix.modules',
    'organix.modules.dashboard',
    'organix.modules.dashboard.service',
    'organix.modules.organizer',
    'organix.modules.organizer.parser',
    'organix.modules.organizer.rules',
    'organix.modules.organizer.service',
    'organix.modules.renamer',
    'organix.modules.renamer.rules',
    'organix.modules.renamer.service',
    'organix.ui',
    'organix.ui.app',
    'organix.ui.views',
    'organix.ui.views.dashboard_view',
    'organix.ui.views.organizer_view',
    'organix.ui.views.renamer_view',
    'organix.ui.views.history_view',
    'send2trash',
    'sqlite3',
    'tkinter',
    'tkinter.ttk',
    'tkinter.filedialog',
    'tkinter.messagebox',
]

a = Analysis(
    ['organix/main.py'],
    pathex=['.'],
    binaries=[],
    datas=[],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'unittest', 'IPython', 'matplotlib', 'numpy', 'pandas', 'torch'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Organix',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # Windowed GUI application - no black console popup
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Organix',
)

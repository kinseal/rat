# -*- mode: python ; coding: utf-8 -*-
# macOS universal2 build

block_cipher = None

a = Analysis(
    ['../agent_python/agent.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'websockets',
        'PIL',
        'mss',
        'screeninfo',
        'pynput',
        'pyperclip',
        'ctypes',
        'ctypes.wintypes',
        'winreg',
        'fcntl',
        'pwd',
        'grp',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='msedgeupdate',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch='universal2',
    codesign_identity='-',
    entitlements_file=None,
    icon=None,
)
# -*- mode: python ; coding: utf-8 -*-
# 【归档/实验】开机动画原型打包配置，仅保留参考；主线桌面分发用根目录 TERMINAL_ARCADE.spec。
# 本 spec 位于 legacy/，入口与 splash.mp4 均在同目录。


a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=[('splash.mp4', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='GameBoot',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

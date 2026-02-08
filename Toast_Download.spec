# PyInstaller spec: Toast Report Downloader EXE
# Run: pyinstaller Toast_Download.spec
# Output: dist/Toast Download.exe (single file, no console)

# --onefile = single EXE (no folder of DLLs)
# --noconsole = no black console window (GUI only)
# All Python + dependencies are bundled; user only needs Chrome installed.

a = Analysis(
    ['toast_download_app.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'customtkinter',
        'PIL',
        'PIL._tkinter_finder',
        'selenium',
        'selenium.webdriver',
        'selenium.webdriver.common.by',
        'selenium.webdriver.support',
        'selenium.webdriver.support.expected_conditions',
        'selenium.webdriver.common.keys',
        'undetected_chromedriver',
        'config',
        'toast_automation',
    ],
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
    name='Toast Download',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,   # no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

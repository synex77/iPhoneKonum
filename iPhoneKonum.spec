# PyInstaller tarifi: build.bat ile calistir -> dist\iPhoneKonum\iPhoneKonum.exe
from PyInstaller.utils.hooks import collect_all

datas = [("index.html", "."), ("static", "static")]
binaries, hiddenimports = [], ["users"]
for pkg in ("pymobiledevice3", "developer_disk_image", "pmd_pytcp", "pmd_net_addr", "pytun_pmd3", "qh3",
            "ipsw_parser", "pyimg4", "opack2", "bytestruct", "typer_injector", "apple_symbols", "bpylist2",
            "pygnuutils", "pykdebugparser", "pycrashreport", "pyiosbackup", "webview"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

a = Analysis(["app.py"], pathex=["."], binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             excludes=["tkinter", "matplotlib", "pytest"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="iPhoneKonum", icon="icon.ico",
          console=False, upx=False, disable_windowed_traceback=True)
coll = COLLECT(exe, a.binaries, a.datas, name="iPhoneKonum", upx=False)

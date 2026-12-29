# How the .exe (Windows) and .app (Mac) are put together. Run build.bat, or see release.yml for the Mac.
import sys

from PyInstaller.utils.hooks import collect_all

from version import VERSION

MAC = sys.platform == "darwin"
data, libs, hidden = ([], [], []) if MAC else collect_all("winrt")
a = Analysis(["start.py"], binaries=libs, hiddenimports=hidden, excludes=["matplotlib", "scipy", "win" if MAC else "mac"],
             datas=data + [(f, ".") for f in ("valid.wav", "invalid.wav", "alarm.wav", "scan.wav", "logo.png")])
if MAC:
    exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="ticket-checker", console=False, upx=False)
    app = BUNDLE(COLLECT(exe, a.binaries, a.datas, name="ticket-checker", upx=False), name="Ticket checker.app",
                 icon="icon.icns", bundle_identifier="io.github.djkieranl29.br-ticket-checker", version=VERSION,
                 info_plist={"LSUIElement": True, "NSHighResolutionCapable": True, "CFBundleDisplayName": "Ticket checker"})
else:
    splash = Splash("splash.png", binaries=a.binaries, datas=a.datas, text_pos=(92, 78), text_size=10,
                    text_color="#a9adbd", text_default="Starting...", always_on_top=True)
    exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, splash, splash.binaries,
              name="br-ticket-checker", console=False, icon="icon.ico", upx=False)

# How the .exe (Windows) and .app (Mac) are put together. Run build.bat, or see release.yml for the Mac.
import sys

from PyInstaller.utils.hooks import collect_all

from version import VERSION

MAC = sys.platform == "darwin"
data, libs, hidden = ([], [], []) if MAC else collect_all("winrt")
a = Analysis(["start.py"], binaries=libs, hiddenimports=hidden, excludes=["matplotlib", "scipy", "win" if MAC else "mac"],
             datas=data + [(f, ".") for f in ("valid.wav", "invalid.wav", "alarm.wav", "scan.wav", "near.wav", "logo.png", "CHANGELOG.md", "stations.txt")])
if MAC:
    exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="ticket-checker", console=False, upx=False)
    app = BUNDLE(COLLECT(exe, a.binaries, a.datas, name="ticket-checker", upx=False), name="Ticket checker.app",
                 icon="icon.icns", bundle_identifier="io.github.djkieranl29.br-ticket-checker", version=VERSION,
                 info_plist={"LSUIElement": True, "NSHighResolutionCapable": True, "CFBundleDisplayName": "Ticket checker"})
else:
    # boot.py draws splash.png, and takes over from it with the same picture
    splash = Splash("splash.png", binaries=a.binaries, datas=a.datas, text_pos=(28, 306), text_size=11, text_font="{Segoe UI Semibold}",
                    text_color="#231a12", text_default="Starting...", always_on_top=True)
    exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, splash, splash.binaries,
              name="br-ticket-checker", console=False, icon="icon.ico", upx=False)

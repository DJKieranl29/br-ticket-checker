# How the .exe is put together. Run build.bat.
from PyInstaller.utils.hooks import collect_all

data, libs, hidden = collect_all("winrt")
a = Analysis(["start.py"], binaries=libs, hiddenimports=hidden, excludes=["matplotlib", "scipy"],
             datas=data + [(f, ".") for f in ("valid.wav", "invalid.wav", "alarm.wav", "scan.wav")])
splash = Splash("splash.png", binaries=a.binaries, datas=a.datas, text_pos=(92, 78), text_size=10,
                text_color="#a9adbd", text_default="Starting...", always_on_top=True)
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, splash, splash.binaries,
          name="br-ticket-checker", console=False, icon="icon.ico", upx=False)

# Build on a Mac for the native architecture of its Python interpreter.
from pathlib import Path
import sys

root = Path(SPECPATH).parents[1]
sys.path.insert(0, str(root))
from core import __version__

analysis = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    datas=[(str(root / "ui" / "settings.html"), "ui")],
    hiddenimports=["pystray._darwin", "Quartz", "CoreFoundation", "ApplicationServices", "AppKit",
                   "PyObjCTools.AppHelper", "PyObjCTools.MachSignals", "_sounddevice_data"],
    excludes=["core.desktop.windows", "core.desktop.ubuntu", "tkinter"],
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="VoiceType", console=False)
collection = COLLECT(exe, analysis.binaries, analysis.datas, name="VoiceType")
app = BUNDLE(
    collection,
    name="VoiceType.app",
    bundle_identifier="io.github.ryanhuge.voicetype",
    version=__version__,
    info_plist={
        "LSUIElement": True,
        "NSMicrophoneUsageDescription": "VoiceType 在你啟動口述時錄音，將語音轉成文字。",
        "CFBundleShortVersionString": __version__,
    },
)

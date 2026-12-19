import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "src"))
from claude_on_discord import __version__, config  # noqa: E402

numbers = tuple(int(n) for n in __version__.split(".")) + (0,)
version = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("FileDescription", config.APP_NAME),
            StringStruct("ProductName", config.APP_NAME),
            StringStruct("FileVersion", __version__),
            StringStruct("ProductVersion", __version__),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ])

web = ROOT / "src" / "claude_on_discord" / "ui" / "web"
analysis = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT / "src")],
    datas=[(str(web), "claude_on_discord/ui/web")],
    hiddenimports=["pystray._win32", "keyring.backends.Windows"],
    excludes=["tkinter", "pytest", "nacl", "davey", "numpy"],
)
exe = EXE(
    PYZ(analysis.pure), analysis.scripts, exclude_binaries=True, name="ClaudeOnDiscord",
    console=False, icon=str(web / "app.ico"), version=version)
COLLECT(exe, analysis.binaries, analysis.datas, name="ClaudeOnDiscord")

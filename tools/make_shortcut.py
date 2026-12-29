# -*- coding: utf-8 -*-
"""在当前用户桌面创建「悦己影库」快捷方式（Windows，需 pip install pylnk3）。"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ICON = ROOT / "icons" / "yuji_icon.ico"
APP = ROOT / "app.py"


def main():
    import pylnk3

    pythonw = Path(sys.executable).with_name("pythonw.exe")
    target = str(pythonw if pythonw.exists() else Path(sys.executable))
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
    lnk = desktop / "悦己影库.lnk"
    pylnk3.for_file(
        target,
        lnk_name=str(lnk),
        arguments='"%s"' % APP,
        description="悦己影库 YUJI TV 桌面应用（独立窗口）",
        icon_file=str(ICON),
        icon_index=0,
        work_dir=str(ROOT),
    )
    print("created:", lnk)


if __name__ == "__main__":
    main()

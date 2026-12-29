# -*- coding: utf-8 -*-
import os, pylnk3
desktop = os.path.join(os.environ['USERPROFILE'], 'Desktop')
lnk = os.path.join(desktop, '\u60a6\u5df1TV.lnk')
target = r'D:\Users\buddy-1\Apps\CinemaHub\launch.vbs'
icon = r'D:\Users\buddy-1\Apps\CinemaHub\icons\yuji_icon.ico'
work = r'D:\Users\buddy-1\Apps\CinemaHub'
pylnk3.for_file(target, lnk_name=lnk, arguments=None, description='悦己TV 4K 影音门户（自动启动服务并打开）', icon_file=icon, icon_index=0, work_dir=work)
print('created:', lnk, os.path.getsize(lnk))
with open(lnk, 'rb') as f:
    p = pylnk3.parse(f)
print('target:', p.shell_link.local_base_path)
print('workdir:', getattr(p, 'work_dir', ''))
print('desc:', getattr(p, 'description', ''))
print('icon:', getattr(p, 'icon', ''))

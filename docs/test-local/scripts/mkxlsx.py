# Tạo file import tốt / lỗi từ file mẫu: python3 mkxlsx.py mau.xlsx <nhãn>
import io,sys,zipfile
def edit(src,dst,subs):
    zi=zipfile.ZipFile(src); zo=zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED)
    for i in zi.namelist():
        b=zi.read(i)
        if i.endswith('.xml'):
            t=b.decode('utf-8')
            for a,c in subs: t=t.replace(a,c)
            b=t.encode()
        zo.writestr(i,b)
    zo.close()
src,tag=sys.argv[1:3]; q=('Dependency Injection là gì?',f'Dependency Injection là gì ({tag})?')
edit(src,'good.xlsx',[q]); edit(src,'bad.xlsx',[q,('<t>Junior</t>','<t>Thần đồng</t>'),('<t>Lợi ích</t>','<t></t>')])

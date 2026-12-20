from PIL import Image,ImageFont,ImageDraw
import base64,io,sys
from pathlib import Path
a=Image.new('RGB',(768,3*256),'white')
d=ImageDraw.Draw(a)
blue='#001aff'
wine='#ff1112'
def txt(x,y,t,w,h,c='black',style='Sans',bg='white',bold=1):
 font=ImageFont.truetype('/usr/share/fonts/opentype/noto/Noto'+style+'CJK-Bold.ttc',128,index=1)
 im=Image.new('RGB',(int(font.getlength(t))+18,180),bg)
 ImageDraw.Draw(im).text((8,9),t,font=font,anchor='lt',fill=c,stroke_width=bold)
 im=im.crop(Image.eval(im.convert('L'),lambda a:255-a).getbbox() if bg=='white' else (0,0,im.width,151))
 a.paste(im.resize((w,h)),(x,y))
d.rectangle((4,4,763,251),outline='black',width=5)
d.rectangle((5,196,762,252),fill=blue)
txt(241,11,'COFFEE & MUSIC',374,38,'black','Sans',bold=2)
txt(200,72,'연 리',191,104,blue,'Sans',bold=3)
txt(434,55,'다 방',288,124,wine,'Sans',bold=4)
txt(173,199,'커피 · 홍차 · 쌍화차',423,51,'white','Sans',blue)
d.ellipse((29,20,184,183),fill='#ffee00')
d.ellipse((122,84,165,123),outline='black',width=9)
d.ellipse((41,143,161,163),outline='black',width=6)
d.pieslice((55,38,145,150),0,180,fill='white',outline='black',width=7)
d.ellipse((55,82,145,104),fill='black')
for x in [79,101,123]:d.line([(x,74),(x-5,63),(x+4,50),(x,34)],fill='black',width=6)
txt(43,279,'우 편',680,204,'black','Serif')
txt(180,536,'차 림 표',425,41,'black','Serif')
for i,t in enumerate(['커  피     50전','홍  차     40전','쌍화차    60전']):txt(70,598+i*54,t,628,35,'black','Serif')
b=io.BytesIO();a.save(b,'PNG')
cafe=b
from PIL import Image,ImageFont,ImageDraw
import base64,io,random
random.seed(32)
a=Image.new('RGB',(1024,8*256),'white')
def glyph(i,text,y,size,w,font='Serif',color='#201b27'):
 f=ImageFont.truetype('/usr/share/fonts/opentype/noto/Noto'+font+'CJK-Bold.ttc',size,index=1)
 im=Image.new('RGB',(int(f.getlength(text))+8,size+10),'white')
 ImageDraw.Draw(im).text((4,1),text,anchor='lt',font=f,fill=color,stroke_width=1)
 a.paste(im.resize((w,size+10)),((1024-w)//2,i*256+y))
d=ImageDraw.Draw(a)
for j,t in enumerate(['시계 · 라디오 수리점','전 파 사','라 디 오','동 해 상 회','중 앙 약 국','신 성 포 목','대 한 상 사','시 장']):
 glyph(j,t,26,135,918,'Serif' if j==0 else 'Sans')
 d.rectangle((13,j*256+8,1010,j*256+245),outline='#27232a',width=4)
 d.line((20,j*256+172,1000,j*256+172),'#27232a',4)
 glyph(j,'시계수리  ·  라디오수리  ·  진공관교환' if not j else '종 로  ·  제 일 시 장',187,45,725,'Sans')
# Heavier main lettering stays legible at the reduced resolution.
d.rectangle((16,12,1008,170),'white')
f=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',142,index=1)
for i,c in enumerate('시계라디오수리점'):
 w=115 if i<5 else 99
 im=Image.new('RGB',(150,156),'white')
 ImageDraw.Draw(im).text((4,5),c,anchor='lt',font=f,fill='#1a1525',stroke_width=3)
 a.paste(im.resize((w,163)),(28+i*116+(26 if i>=2 else 0)+(22 if i>=5 else 0),11))
d.ellipse((256,79,277,101),'#1b1422')
for i in range(1000):
 x,y=random.randrange(1024),random.randrange(2048)
 if a.getpixel((x,y))[0]>200:d.rectangle((x,y,x+random.randrange(4,20),y+random.randrange(2,6)),'#eece83')
b=io.BytesIO();a.save(b,'PNG')

shops=b
b=cafe
Path('cafe.png').write_bytes(cafe.getvalue())
Path('shops.png').write_bytes(shops.getvalue())

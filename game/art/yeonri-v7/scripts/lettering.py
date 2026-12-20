from PIL import Image,ImageFont,ImageDraw
import base64,io,sys
from pathlib import Path
a=Image.new('RGB',(768,6*256),'white')
d=ImageDraw.Draw(a)
blue='#001aff'
wine='#ff1112'
def txt(x,y,t,w,h,c='black',style='Sans',bg='white',bold=1):
 font=ImageFont.truetype('/usr/share/fonts/opentype/noto/Noto'+style+'CJK-Bold.ttc',128,index=1)
 im=Image.new('RGB',(int(font.getlength(t))+18,180),bg)
 ImageDraw.Draw(im).text((8,9),t,font=font,anchor='lt',fill=c,stroke_width=bold)
 im=im.crop(Image.eval(im.convert('L'),lambda a:255-a).getbbox() if bg=='white' else (0,0,im.width,151))
 a.paste(im.resize((w,h)),(x,y))

# Each row is sampled independently by the sign shader.
d.rectangle((92,50,238,205),fill='white')
d.rectangle((92,98,238,159),fill=wine)
d.rectangle((139,31,191,225),fill=wine)
for i,c in enumerate('의료원'):txt(295+i*150,47,c,125,164,style='Serif',bold=4)
for j,name in enumerate(['마을자료관','문서보관실']):
 for i,c in enumerate(name):txt(39+143*i,256*(3+j)+48,c,118,163,style='Sans',bold=3)
# Letter strokes on a regular grid for very small signs.
def block(x,y,w,h,lines):
 for p,q,r,s in lines:
  d.rectangle((x+p*w/13,y+q*h/13,x+(r+1)*w/13,y+(s+1)*h/13),fill='black')
d.rectangle((0,256,767,767),fill='white')
for i,lines in enumerate([
 [(0,0,7,1),(3,1,4,3),(2,3,5,4),(1,4,2,5),(5,4,6,5),(0,5,1,6),(6,5,7,6),(10,0,11,8),(2,8,3,12),(3,11,11,12)],
 [(1,0,11,1),(10,1,11,4),(1,3,11,4),(1,4,2,7),(1,6,11,7),(3,7,4,11),(8,7,9,11),(0,11,12,12)],
 [(3,0,4,2),(2,2,5,3),(1,3,2,4),(5,3,6,4),(0,4,1,4),(6,4,7,4),(10,0,11,4),(2,6,11,6),(10,6,11,9),(2,9,11,9),(2,9,3,12),(2,12,11,12)]
]):block(67+234*i,295,167,174,lines)
block(80,539,241,194,[(0,0,7,1),(3,1,4,3),(2,3,5,4),(1,4,2,5),(5,4,6,5),(0,5,1,5),(6,5,7,5),(8,2,11,3),(10,0,11,5),(2,7,3,12),(10,7,11,12),(3,9,10,9),(3,12,10,12)])
block(438,539,241,194,[(5,0,7,2),(4,2,8,3),(2,3,4,4),(8,3,10,4),(0,4,2,5),(10,4,12,5),(0,7,12,8),(5,8,7,12)])
# Leave the counters in 을 and 관 open, even on the receding part of the fascia.
d.rectangle((174,795,309,991),fill='white')
block(186,807,111,182,[(3,0,9,.1),(1.8,.8,3,2.6),(3,3.3,9,3.5),(9,.8,10.2,2.6),(0,5.2,12,5.45),(1.5,7.2,10.5,7.38),(9.3,7.9,10.5,9.6),(1.5,9.55,10.5,9.72),(1.5,9.8,2.5,12),(1.5,12,10.5,12.2)])
for i,j in [(4,3)]:
 x=39+i*143
 y=256*j+46
 d.rectangle((x-4,y-4,x+124,y+170),fill='white')
 block(x,y,118,165,[(.3,.5,6.7,1),(5.8,1,6.7,4.1),(2,3.45,3,6),(0,6,7.7,6.6),(9,0,10,9),(10,3.5,12,4.3),(2,8.4,3,12),(2,11.35,10.3,12)])
for i,c in enumerate('마을사무소'):txt(39+143*i,1328,c,118,163,style='Serif',bold=4)
a.save('clinic.png')

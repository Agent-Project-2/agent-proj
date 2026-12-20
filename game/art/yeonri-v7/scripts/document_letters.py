from PIL import Image,ImageFont,ImageDraw
import json
f=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc',32,index=1)
out={}
for i,s in enumerate(['전화 회신철','실종 사건철','사망자 조회','진료소 회신','추가 감식 기록','공판 진술서','보존 사본','보호기관 회신','근무 일지','','손님 수첩','','자 백 서','사람을 찾습니다']+[str(j) for j in range(13)]+["현장 조사표","신분 서류","출 입 증","윤해원 귀하","이선우"]):
 if not s:continue
 a=Image.new('L',(300,60))
 ImageDraw.Draw(a).text((0,0),s,font=f,fill=255)
 a=a.crop(a.getbbox());runs=[]
 for y in range(a.height):
  start=None
  for x in range(a.width+1):
   if x<a.width and a.getpixel((x,y))>=100:
    if start==None:start=x
   elif start!=None:
    runs.extend([start,y,x]);start=None
 out[i]=[a.width,a.height,runs]
open('type.js','w').write('const printing='+json.dumps(out,separators=(',',':'))+'\n')

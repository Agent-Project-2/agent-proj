from scenes import SCENES
import os,shutil
from playwright.sync_api import sync_playwright
import base64,subprocess,time
from pathlib import Path
src=Path('sample.html').read_text()
start=time.time()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or shutil.which("chromium"),args=['--enable-unsafe-swiftshader'])
 t=b.new_page(viewport={'width':800,'height':480})
 t.on('pageerror',lambda e:print(e,e.stack))
 t.set_content(src)
 t.wait_for_function("!!window.frame",timeout=30000)
 for room,name in enumerate(SCENES):
  folder=Path(name+'Video');folder.mkdir(exist_ok=True)
  for i in range(480):
   f=folder/f'{i:04d}.png'
   if not f.exists():f.write_bytes(base64.b64decode(t.evaluate(f'()=>frame({room},1,{i}/24)')))
   if i%96==0:print(name,i,time.time()-start,flush=True)
  subprocess.run(['ffmpeg','-y','-loglevel','error','-framerate','24','-i',str(folder)+'/%04d.png','-vf','format=yuv420p','-preset','fast','-crf','12','-c:v','libx264','-movflags','+faststart','../'+name+'-3x.mp4'],check=True)
 b.close()

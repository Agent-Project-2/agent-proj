from scenes import SCENES
"""Save additional 3x stage-four views to work/angles after run.py --verify."""
from pathlib import Path
import os,shutil,base64,argparse
from playwright.sync_api import sync_playwright
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('output',type=Path)
opts=ap.parse_args()
work=opts.output/'work'
out=work/'angles'
out.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium'),args=['--enable-unsafe-swiftshader'])
 t=b.new_page(offline=True)
 t.set_content((work/'sample.html').read_text(encoding='utf8'))
 t.wait_for_function('!!window.frame')
 for i,name in enumerate(SCENES):
  for side,sec in zip(['positive','negative'],[5,15]):
   if i in (2,7):sec+=.68*20/(2*3.141592653589793)
   data=t.evaluate('([i,sec])=>frame(i,1,sec,4)',[i,sec])
   (out/f'{name}-{side}.png').write_bytes(base64.b64decode(data))
 b.close()

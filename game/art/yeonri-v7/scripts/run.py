"""Build into a fresh, independent output directory. Run with --help for flags."""
import argparse, os, shutil, subprocess, sys
from pathlib import Path
src=Path(__file__).resolve().parent
args=argparse.ArgumentParser(description=__doc__)
args.add_argument('--out',type=Path,default=Path('output'))
args.add_argument('--verify',action='store_true',help='Check WebGL, PNG export and static fallback')
args.add_argument('--video',action='store_true',help='Also render all scene MP4 files with ffmpeg')
args.add_argument('--letters',action='store_true',help='Regenerate sign textures with Linux Noto CJK fonts')
opts=args.parse_args()
out=opts.out.resolve()
if opts.video and not shutil.which('ffmpeg'):args.error('Install ffmpeg with libx264 first')
if out.exists() and any(out.iterdir()):args.error('Choose an empty directory with --out')
work=out/'work'
if out==src or src in out.parents:args.error('Choose an output outside scripts/')
shutil.copytree(src,work,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
def run(*params):
 subprocess.run([sys.executable,'-u',*params],cwd=work,check=True,env=dict(os.environ,PYTHONUTF8='1'))
if opts.letters:
 run('lettering.py')
 run('document_letters.py')
 subprocess.run([sys.executable,'lettering.py'],cwd=work/'cafe',check=True)
run('make.py')
if opts.verify:
 run('verify.py')
 run('verify.py','static')
 run('verify_light.py')
 run('verify_ui.py','../Yeonri-Village.html','--out','ui')
if opts.video:
 run('clips.py')
print(out/'Yeonri-Village.html')

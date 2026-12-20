"""Compare an unedited rebuild with the supplied baseline. Use --allow for intentional scene edits."""
from pathlib import Path
import argparse
from PIL import Image,ImageChops
root=Path(__file__).resolve().parents[1]
refs=sorted((root/'references').glob('*-3x.png'))
refs+=sorted((root/'references/details').glob('*.png'))
refs+=sorted((root/'references/night').glob('night-*.png'))
def key(f):
 if f.parent.name=='night':return f.stem
 return 'detail-'+f.stem if f.parent.name=='details' else f.name[:-7]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('output',type=Path)
parser.add_argument('--allow',nargs='*',default=[],choices=[key(f) for f in refs])
args=parser.parse_args()
if not refs:parser.error('No reference images found')
errors=[]
for f in refs:
 rel=f.name if f.parent.name=='night' else f.relative_to(root/'references')
 with Image.open(f) as a,Image.open(args.output/'work'/rel) as b:
  if a.size!=b.size:raise SystemExit(f'Size mismatch: {f.name}')
  diff=ImageChops.difference(a.convert('RGB'),b.convert('RGB')).getbbox()
  print(f.name,diff if diff else 'OK')
  if diff and key(f) not in args.allow:errors.append(f.name)
if errors:raise SystemExit('Review changed scenes: '+', '.join(errors))

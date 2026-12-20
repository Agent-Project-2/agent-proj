"""Assemble the live renderer, capture offline views, embed them in one HTML."""
import base64, json, os, re, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from scenes import SCENES

def image(path):
    return 'data:image/png;base64,' + base64.b64encode(Path(path).read_bytes()).decode()

def source(name):
    # Share geometry, color ramps and grading verbatim with the full-size scenes.
    if name.startswith("mini/"):
        f, start, end = {
            "mesh": ("mesh.js","const PI=", "function loft("),
            "roof": ("cafe/market.js","function roof(", "function windowpane("),
            "gl": ("engine.js","function program(", "// Two ink tones"),
            "ramp": ("engine.js","let ramp=[]", "const palette="),
            "grade": ("engine.js","float k=dot(col,vec3(.3,.59,.11));","if(kind==2)col=")
        }[name[5:]]
        src = Path(f).read_text(encoding='utf8')
        a = src.index(start)
        return src[a:src.index(end,a)].replace("Float32Array(42000000)", "Float32Array(550000)")
    if name.endswith(('.woff2','.mp3')):return base64.b64encode(Path(name).read_bytes()).decode()
    if name == 'positions':
        return '@@positions@@'
    if name.endswith('.png'):
        return image(name)
    text = Path('app.js' if name == 'app' else name).read_text(encoding='utf8')
    return re.sub(r'@@([\w./-]+)@@', lambda m: source(m[1]), text)

still = re.compile(r'data:image/png;base64,STILL(\d+)')
hook = """window.frame=(r,l,time,st=4,glow=true,focus=-1,k=1,view=time)=>{
 playing=false;room=r;level=l;shimmer=glow;t=time;zoom.id=focus;zoom.amount=focus<0?0:k
 draw(time,st,0,0,0,view)
 return current().toDataURL().split(',')[1]
}
"""
def assemble(page, positions, frames, details):
    page = page.replace('@@positions@@',json.dumps(positions)).replace('DETAILS',json.dumps([image(p) for p in details]))
    return still.sub(lambda m:image(frames[int(m[1])]),page)

def render():
    page = source('page.html')
    sample = still.sub('data:,',page.replace('HALOPLATES','[]').replace('NIGHTPLATES','[]').replace('@@positions@@','[]').replace('DETAILS','[]'))
    sample = sample.replace('let tween=null',hook+'let tween=null')
    Path('sample.html').write_text(sample,encoding='utf8')
    frames = [Path(f'{name}-{scale}x.png') for scale in range(2,6) for name in SCENES]
    positions = [None]*len(frames)
    details = []
    Path('details').mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),args=['--enable-unsafe-swiftshader'])
        tab = browser.new_page(offline=True,reduced_motion='reduce',viewport={'width':1600,'height':940})
        tab.on('pageerror',lambda e:print(e,e.stack))
        tab.on('console',lambda m:print(m.text[:500]))
        tab.set_content(sample,timeout=90000)
        tab.wait_for_function("!!window.frame && $('poster').hidden",timeout=60000)
        # Keep only the pixels that change in a second scattering pass.
        tab.evaluate("""()=>{
         const canvas=document.createElement('canvas');canvas.width=1600;canvas.height=640
         const ctx=canvas.getContext('2d',{willReadFrequently:true})
         window.glowLayer=(r,l)=>{
          const source=r>=5&&r<=7?$('soft'):screenGL
          function read(){ctx.drawImage(source,0,0);return ctx.getImageData(0,0,1600,640)}
          const a=read()
          restingLight=[1.34,1.34,1.34];frame(r,l,0);restingLight=null
          const b=read()
          const A=new Uint32Array(a.data.buffer),B=new Uint32Array(b.data.buffer)
          for(let i=0;i<A.length;i++)if(A[i]===B[i])B[i]=0
          ctx.putImageData(b,0,0)
          return canvas.toDataURL().split(',')[1]
         }
        }""")
        halos=[]
        def halo(room,level):
            path=Path(f'halo-{len(halos)}.png')
            path.write_bytes(base64.b64decode(tab.evaluate('([r,l])=>glowLayer(r,l)',[room,level])))
            halos.append(path)
        for i,path in enumerate(frames):
            level,room = divmod(i,len(SCENES))
            data,positions[i] = tab.evaluate('([r,l])=>[frame(r,l,0),[points,bounds]]',[room,level])
            halo(room,level)
            path.write_bytes(base64.b64decode(data))
            print(path)
        for i,room in enumerate(tab.evaluate('evidence.map(e=>e[0])')):
            data = tab.evaluate('([r,i])=>frame(r,1,0,4,true,i)',[room,i])
            path = Path(f'details/{i:02}.png')
            path.write_bytes(base64.b64decode(data))
            details.append(path)
            print(path)
        tab.evaluate("night=true")
        nights=[]
        for i in range(len(frames)+19):
            if i<len(frames):
                l,r=divmod(i,len(SCENES))
                data=tab.evaluate('([r,l])=>frame(r,l,0)',[r,l])
                halo(r,l)
            else:
                data=tab.evaluate('i=>frame(evidence[i][0],1,0,4,true,i)',i-len(frames))
            path=Path(f'night-{i}.png')
            path.write_bytes(base64.b64decode(data))
            nights.append(path)
            print(path)
        page=page.replace("HALOPLATES",json.dumps([image(p) for p in halos]))
        page=page.replace("NIGHTPLATES",json.dumps([image(p) for p in nights]))
        Path("positions.json").write_text(json.dumps(positions))
        browser.close()
    Path('../Yeonri-Village.html').write_text(assemble(page,positions,frames,details),encoding='utf8')

if __name__ == '__main__':
    render()

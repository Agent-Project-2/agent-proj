const evidence=[
 [4,'전화 회신철','E04　19시 통화 기록 및 상대 진술'],
 [4,'실종 사건철','E07　과거 실종 수사 기록'],
 [4,'사망자 조회','E06　사망자 신분 서류와 대조 회신'],
 [4,'진료소 회신','E05　진료소 업무 기록','E04'],
 [4,'추가 감식 회신','E12　추가 감식 기록','E02'],
 [4,'공판 진술서','E15　해원의 어린 시절 진술서','E07'],
 [4,'승인된 편지 사본','E08　윤미정의 편지 보존본','E07 + E10'],
 [4,'보호기관 조회','E09　보호기관 한정 회신','E07 + (E08 또는 E06)'],
 [1,'근무 일지 열람본','E05　진료소 업무 기록'],[1,'벽시계'],
 [6,'손님 수첩'],[6,'카운터'],[7,'수사 서류','E01　태석의 자백서'],[3,'실종 전단'],
 [9,'현장 조사표','E02　초동 사망 조사 기록'],[9,'떨어진 출입증','E03　선우의 출입증과 유류품 조사표'],[9,'신분 서류','E06　사망자 신분 서류와 대조 회신'],[9,'접힌 봉투','E10　해원에게 온 협박 편지','E03'],[9,'책상 옆 녹음기','E11　휴대용 녹음기와 공식 녹취','E02'],
 [10,'여진의 20년간 편지','E13'],[10,'강문식의 편지','E14'],[10,'선우의 어린 시절 물건','E16']
]
let bounds={},points={},selected=-1,shown=-1,marks=false
function show(r){
 if(shown===r)return
 clearTimeout(singleClick);shown=r;viewOffset=null;selected=-1
 $('items').replaceChildren();$('info').textContent=''
 highlight(null);layer.replaceChildren();captions=[]
 let n=0
 evidence.forEach(([place,name,desc,needs],i)=>{
 if(place!==r)return
 let item=document.createElement('button'),pin=callout(i,name)
 item.textContent=(++n)+'  '+name;pin.setAttribute('aria-label',name)
 pin.className='pin';pin.dataset.id=i
 item.dataset.id=i
 item.ondblclick=pin.ondblclick=e=>{clearTimeout(singleClick);e.stopPropagation();focusOn(i)}
 item.onclick=pin.onclick=e=>{
  clearTimeout(singleClick)
  if(e.detail>1)return
  if(!e.detail||e.currentTarget===item)choose()
  else singleClick=setTimeout(choose,340)
 }
 function choose(){
 if(zoom.id>=0){focusOn(i);return}
 selected=selected===i?-1:i
 for(const el of document.querySelectorAll('#items button,.pin'))active(el,selected===i&&(el===pin||el===item))
 $('info').textContent=selected<0?'':name+'　·　'+(desc?desc+'　 /　'+(r===4||i===16?'공식 조회':r===1||r===9?'현장 조사':'시작 지급')+(needs?'　 /　선행 조건 '+needs:''):'단서 없음')
 locate()
 }
 $('items').append(item)
 })
 $('inspect').hidden=!n
 $('toggle').textContent='조사 목록  '+n
 $('items').hidden=!marks
}
$('toggle').onclick=()=>{
 marks=!marks;active($('toggle'),marks);$('items').hidden=!marks
 if(!marks){selected=-1;$('info').textContent='';document.querySelectorAll('#items button,.pin').forEach(b=>active(b,false))}
 locate()
}
const layer=document.createElement('div')
layer.id='leaders'
$('art').append(layer)
let captions=[],occluded={},enabled=true,singleClick
function callout(i,name){
 const node=document.createElement('div')
 node.className='callout'
 node.innerHTML='<svg aria-hidden="true"><path class="under"/><path class="wire"/><g><path class="bracket"/><circle r="2.3"/></g></svg><button class="pin"></button>'
 const button=node.querySelector('button')
 button.textContent=name;button.dataset.id=i
 button.title=name+' · 더블 클릭으로 확대'
 layer.append(node)
 const entry={i,node,button,marker:node.querySelector('g'),bracket:node.querySelector('.bracket'),lines:node.querySelectorAll('svg>path')}
 captions.push(entry)
 return button
}
let viewOffset=null,viewDrag=null
function framing(){
 const a=$('art'),w=a.clientWidth,h=a.clientHeight,W=Math.max(w,h*2.5),H=W*.4
 const focal=[.5,.5,.5,.68,w<h?.651:.605,.5,w<h?.796:.711,.6,.5,.43][shown]??.5
 const x=Math.min(W-w,Math.max(0,viewOffset??(W*focal-w/2)))
 const dx=-x+(x-(W-w)/2)*zoom.amount,dy=(h-H)*.5
 a.style.setProperty('--dx',dx+'px')
 a.style.setProperty('--dy',dy+'px')
 return {W,H,dx,dy,x,w}
}
function locate(){
 const {W,H,dx,dy}=framing()
 displayInspection(zoom.id)
 if(!captions.length)return
 const staticView=document.body.classList.contains('static')
 const leaving=zoom.id>=0
 layer.classList.toggle('fading',leaving||!enabled)
 layer.inert=leaving||!enabled
 if(layer.inert)highlight(null)
 if(!enabled||zoom.amount>.32)return
 const area=$('art'),width=area.clientWidth,height=area.clientHeight
 if(!width)return
 const small=width<680,pad=small?5:15
 const ref=points[6]||points[1]||[.64,.7]
 const clamp=(x,a,b)=>Math.max(a,Math.min(x,b))
 const margin=width*.0125+4
 const menu=$('tools'), menuLeft=width-menu.offsetWidth-margin, menuTop=height-menu.offsetHeight-margin
 const status=document.querySelector('#hud .status'), mission=document.querySelector('#hud .mission')
 const rows=[2,3,3,1,2,0,0,1]
 const names=captions.map(c=>[c.button.offsetWidth,c.button.offsetHeight])
 const maxLabel=Math.max(...names.map(n=>n[0]))
 const gap=clamp(height*.124,names[0][1]+3,height*.21)
 const bottom=Math.min(height-names[0][1]/2-pad,Math.max(3*gap+pad+names[0][1]/2,ref[1]*H+dy+gap*1.35))
 const spread=width*.143
 const center=ref[0]*W+dx
 const edgeL=Math.max(maxLabel+pad,center-spread)
 for(let k=0;k<captions.length;k++){
  const {node,i,button,marker,lines,bracket}=captions[k],p=points[i]
  const off=!p||p.some(t=>t<0||t>1)||!pinOpen(i)
  node.style.visibility=off?'hidden':'visible'
  if(off)continue
  node.classList.toggle('veiled',!staticView&&!!occluded[i])
  const [bw,bh]=names[k]
  const x=p[0]*W+dx,y=p[1]*H+dy
  let left,edge,cy
  if(shown===4){
   left=[5,3,0,1].includes(i)
   edge=left?edgeL:Math.min(width-pad-bw,center+spread)
   cy=bottom-(3-rows[i])*gap
   if(!left){
    // Lift the entire right column together when the worktable reaches the screen edge.
    const safe=width-pad-Math.max(names[4][0],names[7][0],names[2][0])
    const pressure=clamp(((points[2]?.[0]||0)*W+dx+12-safe)/16,0,1)
    const roomAbove=bottom-3*gap-bh/2-pad
    cy-=pressure*Math.max(0,roomAbove)
   }
  }else if(shown===9){
   left=i===14||i===18
   edge=x+(left?-1:1)*width*(i===15?.045:.068)
   cy=height*({14:.44,15:.68,16:.30,17:.49,18:.62}[i])
   if(i===18){left=false;edge=x+width*.045;cy=height*.33}
   if(small){left=i===14||i===18||i===15;edge=width*({14:.38,15:.67,16:.44,17:.72,18:.24}[i]);cy=height*({14:.30,15:.84,16:.27,17:.42,18:.47}[i])}
  }else{
   left=[8,10,12,13,15,16].includes(i)
   const space=bw+pad+width*.078
   if((left?x:width-x)<space)left=!left
   edge=x+(left?-1:1)*width*(small?.10:.086)
   cy=y+height*({8:.126,9:-.104,10:-.158,11:.145,12:-.186,13:-.16,14:.153,15:-.17,16:-.165}[i])
  }
  if(shown===4&&width<height){
   edge=left?pad+bw:width-pad-bw
   cy=height*(.22+rows[i]*.095)
  }
  let bx=clamp(left?edge-bw:edge,pad,width-bw-pad)
  cy=clamp(cy,pad+bh/2,height-bh/2-pad)
  // Keep the four archive labels aligned in the space between the HUD bars.
  const top=bx+bw>width-status.offsetWidth-margin?status.offsetHeight+margin:
    bx<mission.offsetWidth+margin?mission.offsetHeight+margin:pad
  if(shown===4){
   const low=!left&&center+spread+maxLabel>menuLeft?menuTop:height-pad
   const high=left?mission.offsetHeight+margin:status.offsetHeight+margin
   const step=Math.min(gap,(low-high-bh)/3)
   if(step>=bh){
    const first=clamp(cy-rows[i]*gap,high+bh/2,low-bh/2-step*3)
    cy=first+rows[i]*step
   }
  }
  cy=Math.max(cy,top+bh/2)
  if(cy+bh/2>menuTop&&bx+bw>menuLeft)bx=menuLeft-bw
  edge=bx+(left?bw:0)
  const entry=captions[k],knee=edge+(x-edge)*.28
  let r=small?2.6:Math.min(6,width*.0047)
  entry.layout={bx:Math.round(bx),by:Math.round(cy-bh/2),bw,bh,edge,cy,knee,x,y}
  moveWire(entry,entry.dx||0,entry.dy||0)
  marker.setAttribute('transform','translate('+x+' '+y+')')
  bracket.setAttribute('d','M-'+r+' '+(-r/3)+'V-'+r+'H-'+r/3+' M'+r+' '+r/3+'V'+r+'H'+r/3)
  marker.querySelector('circle').setAttribute('r',small?1.6:2.4)
 }
}
$('leadersToggle').onclick=()=>{
 enabled=!enabled;active($('leadersToggle'),enabled);locate()
}
const zoom={id:-1,amount:0}
let focusOn=()=>{},backOut=()=>{}
$('back').onclick=()=>backOut()
function hit(e){
 const rect=(document.body.classList.contains('static')?$('poster'):document.querySelector('canvas:not([hidden])')).getBoundingClientRect()
 let x=(e.clientX-rect.left)/rect.width,y=(e.clientY-rect.top)/rect.height,found=-1,best=Infinity
 for(let [id,p] of Object.entries(points)){
  if(!p||!pinOpen(+id))continue
  let poly=bounds[id],within=false
  for(let j=0,k=poly.length-1;j<poly.length;k=j++){
   let [a,b]=poly[j],[c,d]=poly[k]
   if((b>y)!=(d>y)&&x<(c-a)*(y-b)/(d-b)+a)within=!within
  }
  let dist=Math.hypot((x-p[0])*rect.width,(y-p[1])*rect.height)
  if(!within&&dist>16)continue
  let score=dist+(within?0:20)
  if(score<best){best=score;found=+id}
 }
 return found
}
$('art').addEventListener('dblclick',e=>{
 if(e.target.closest('button,#reading'))return
 if(zoom.id>=0){backOut();return}
 let id=hit(e)
 if(id>=0)focusOn(id)
 else if(zoom.id<0&&!document.body.classList.contains('static'))$('reset').click()
})
window.addEventListener('keydown',e=>{if(!$('interview').open&&!$('book').open&&!$('report').open&&!$('atlas').open&&e.key==='Escape'&&zoom.id>=0){e.preventDefault();backOut()}})
new ResizeObserver(locate).observe($('art'))
document.fonts.ready.then(locate)

// The pointer tests the two leader segments without intercepting orbit drags.
let hot=null,driftFrame=0
function moveWire(c,dx=0,dy=0){
 if(!c.layout)return
 const {bx,by,edge,cy,knee,x,y}=c.layout
 c.button.style.transform='translate('+(bx+dx)+'px,'+(by+dy)+'px)'
 const d='M'+(edge+dx)+' '+(cy+dy)+' H'+(knee+dx*.8)+' L'+x+' '+y
 for(const path of c.lines)path.setAttribute('d',d)
}
function settle(now){
 driftFrame=0
 let more=false
 for(const c of captions){
  if(c.since==null)continue
  let f=Math.min(1,Math.max(0,(now-c.since)/1380))
  if(f===1||layer.inert||c.node.style.visibility==='hidden'){
   c.since=null;c.dx=c.dy=0;moveWire(c);continue
  }
  const h=Math.min(1,layer.clientWidth/950),envelope=h*(1-f)**1.65
  c.dx=2.7*envelope*Math.sin(2.9*Math.PI*f)
  c.dy=-6*envelope*Math.sin(4.1*Math.PI*f)
  moveWire(c,c.dx,c.dy);more=true
 }
 if(more)driftFrame=requestAnimationFrame(settle)
}
function highlight(c){
 if(hot===c)return
 if(hot)hot.node.classList.remove('hot')
 hot=c
 if(!hot)return
 hot.node.classList.add('hot')
 if(hot.since==null&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
  hot.since=performance.now()
  if(!driftFrame)driftFrame=requestAnimationFrame(settle)
 }
}
function proximity(px,py,x0,y0,x1,y1){
 const dx=x1-x0,dy=y1-y0
 const t=Math.max(0,Math.min(1,((px-x0)*dx+(py-y0)*dy)/(dx*dx+dy*dy||1)))
 return Math.hypot(px-x0-dx*t,py-y0-dy*t)
}
$('art').addEventListener('pointermove',e=>{
 if(e.pointerType==='touch'||e.buttons||layer.inert||!captions.length)return highlight(null)
 const rect=layer.getBoundingClientRect(),px=e.clientX-rect.left,py=e.clientY-rect.top
 let closest=null,best=Infinity
 for(const c of captions){
  if(!c.layout||c.node.style.visibility==='hidden')continue
  const {bx,by,bw,bh,edge,cy,knee,x,y}=c.layout
  if(e.target===c.button||(px>=bx&&px<=bx+bw&&py>=by&&py<=by+bh)){closest=c;break}
  const d=Math.min(proximity(px,py,edge,cy,knee,cy),proximity(px,py,knee,cy,x,y))
  if(d<best&&d<(hot===c?12:7)){best=d;closest=c}
 }
 highlight(closest)
})
$('art').addEventListener('pointerleave',()=>highlight(null))

// Pan the cropped area on narrow screens. Shift-drag pans on desktops.
$('art').addEventListener('pointerdown',e=>{
 if(!e.isPrimary||zoom.id>=0||e.target.closest('button,#reading'))return
 const {x,W,w}=framing()
 if(W<=w||(!e.shiftKey&&w>innerHeight*1.35&&!document.body.classList.contains('static')&&e.pointerType!=='touch'))return
 e.stopImmediatePropagation()
 viewDrag={id:e.pointerId,start:e.clientX,x,W,w}
 $('art').setPointerCapture(e.pointerId)
},true)
$('art').addEventListener('pointermove',e=>{
 if(viewDrag?.id!==e.pointerId)return
 const {x,start,W,w}=viewDrag
 viewOffset=Math.max(0,Math.min(W-w,x+start-e.clientX))
 locate()
})
$('art').addEventListener('lostpointercapture',()=>viewDrag=null)
window.addEventListener('keydown',e=>{
 if(e.altKey||e.metaKey||e.ctrlKey||document.querySelector('dialog[open]')||zoom.id>=0)return
 const step=e.key==='ArrowLeft'?-1:e.key==='ArrowRight'?1:0
 if(step&&shown>=0&&!live.busy)goScene((shown+step+roomButtons.length)%roomButtons.length)
})

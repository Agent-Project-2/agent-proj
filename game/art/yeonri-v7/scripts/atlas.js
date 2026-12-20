;(()=>{
const map=$('atlas'),paper=$('terrain'),holder=$('destinations'),veil=$('wipe'),fade=veil.firstElementChild
const places=[
 [-325,-155,'연리의료원',0], [312,-162,'마을기록관',3],
 [0,12,'연리시장',7],[-303,197,'연리다방',5],[335,184,'구 마을 사무소',8]
]
let squeeze=1,ctx,base,W,H,scale,unit,dx=0,dy=0,zoom=1,seed=78,drag,busy=false,frame=0
const {sin,cos,PI,abs,min,max}=Math,r=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
const rand=(a,b)=>a+(b-a)*r(),pick=a=>a[Math.floor(r()*a.length)],ink='#453720',objects=[]
function shape(points,fill,stroke=ink,w=1){
 ctx.beginPath();for(let p of points)ctx.lineTo(...p)
 if(fill){ctx.closePath();ctx.fillStyle=fill;ctx.fill()}
 if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=w;ctx.stroke()}
}
const line=(p,c,w)=>shape(p,null,c,w)
function oval(x,y,a,b,c,s=null){
 ctx.beginPath();ctx.ellipse(x,y,a,b,0,0,2*PI);ctx.fillStyle=c;ctx.fill()
 if(s){ctx.strokeStyle=s;ctx.lineWidth=1;ctx.stroke()}
}
const roads=[
 [[-1250,-390],[-716,-365],[-574,-242],[-418,-143],[-322,-120],[-216,-119],[-128,-38],[0,38]],
 [[1180,-530],[818,-305],[576,-225],[390,-141],[302,-124],[171,-86],[103,-16],[0,38]],
 [[-1150,582],[-629,390],[-485,246],[-322,221],[-186,182],[-114,96],[0,38]],
 [[1120,541],[776,370],[539,301],[344,212],[198,166],[119,77],[0,38]],
 [[-85,-920],[-66,-461],[30,-312],[32,-249],[-20,-138],[0,38],[-23,171],[82,312],[120,550],[75,890]],
 [[-870,82],[-495,31],[-333,-9],[-216,-119],[-194,-279],[-66,-461]],
 [[-495,31],[-422,137],[-322,221]],[[171,-86],[253,32],[344,212]],
 [[-418,-143],[-493,-317],[-466,-670]],[[302,-124],[247,-288],[30,-312]]
]
function path(p){
 const a=new Path2D();a.moveTo(...p[0])
 for(let i=1;i<p.length-1;i++)a.quadraticCurveTo(...p[i],(p[i][0]+p[i+1][0])/2,(p[i][1]+p[i+1][1])/2)
 a.lineTo(...p.at(-1));return a
}
function terrain(){
 base=document.createElement('canvas');base.width=3900;base.height=2700
 ctx=base.getContext('2d');ctx.scale(1.5,1.5);ctx.translate(1300,900);ctx.lineJoin=ctx.lineCap='round'
 ctx.fillStyle='#d5d18d';ctx.fillRect(-1300,-900,2600,1800)
 for(let i=0;i<740;i++){
  let x=rand(-1300,1300),y=rand(-900,900),s=rand(45,235),g=ctx.createRadialGradient(x,y,0,x,y,s)
  g.addColorStop(0,pick(['#70904b88','#a4bb61aa','#ffe2a684','#ebba7947','#f1e3a488']));g.addColorStop(1,'#efdd9800')
  ctx.fillStyle=g;ctx.fillRect(x-s,y-s,s*2,s*2)
 }
 for(let i=0;i<13000;i++){
  let x=rand(-1300,1300),y=rand(-900,900)
  for(let j=0;j<4;j++)line([[x+j*2,y],[x+j*2-1.6,y-rand(1,5)]],'#55522558',.65)
 }
 // Engraved ridgelines and shaded slopes
 for(let [cx,cy,n] of [[-704,-258,20],[-758,166,21],[48,-465,33],[-243,490,21],[785,25,30],[450,577,24]]){
  for(let i=0;i<n;i++){
   let x=cx+rand(-245,245),y=cy+i*4,h=rand(32,101),a=[]
   for(let j=-18;j<=18;j++)a.push([x+j*h/12,y-h*(.5+.5*cos(PI*j/18))*(1+.074*sin(.52*j+i)+.034*cos(j*.85))+rand(-.5,.5)])
   shape(a,'#d4bd86',null);line(a,'#765736',1.5)
   for(let j=1;j<35;j++){
    let [u,v]=a[j],l=(y-v)*rand(.25,.92)
    line([[u,v],[u+.15*l,v+.44*l],[u+.49*l,v+l]],'#604a32a4',.9)
    if(j>18)for(let q=3;q<l;q+=4)line([[u+q*.35-4,v+q],[u+q*.35+4,v+q-4]],'#604a328c',.75)
   }
  }
 }
 for(let [x,y] of [[-168,283],[170,-254],[-414,84],[171,253],[-110,-190],[748,-272],[-395,-319],[20,430]]){
  ctx.save();ctx.translate(x,y);ctx.rotate(rand(-.41,.41))
  for(let j=0;j<3;j++){
   let w=rand(25,42),h=rand(39,68)
   shape([[0,0],[w,2],[w-2,h],[0,h+6]],pick(['#d9b765','#c2b758','#d3a666']),'#7f713b',.9)
   for(let k=3;k<h;k+=4)line([[1,k],[w-2,k-2]],'#72552780',.86)
   ctx.translate(w+4,1)
  }ctx.restore()
 }
 roads.forEach((p,i)=>{
  const a=path(p)
  for(let [w,c] of [[20,'#a87949ac'],[17,'#fae6af'],[11,'#f9dca2']]){
   ctx.lineWidth=i<5?w:w*.56;ctx.strokeStyle=c;ctx.stroke(a)
  }
 })
 places.forEach(([x,y])=>oval(x,y+13,83,31,'#e8ce94'))
 for(let i=0;i<2100;i++){
  const x=rand(-710,710),y=rand(-465,465)
  oval(x,y,rand(.5,2),.7,'#593e2659')
 }
 const clear=(x,y)=>places.every(([u,v])=>Math.hypot((x-u)*.78,y-v)>91)
 for(let i=0;i<120;i++){
  const x=rand(-1080,1080),y=rand(-730,730)
  if(!clear(x,y)||abs(x)<490&&abs(y)<260)continue
  for(let j=0;j<17;j++){
   let u=x+rand(-80,80),v=y+rand(-50,50)
   if(clear(u,v))objects.push([u,v,'tree',rand(.55,1.4),r()])
  }
 }
 for(let [x,y] of [[-470,-44],[-226,-203],[129,-155],[327,-60],[142,78],[-120,150],[-400,231],[-98,-76],[-63,-291],[373,303],[280,-320],[-250,60],[-348,304],[62,240],[246,136]]){
  for(let j=0;j<10;j++){
   let u=x+rand(-46,46),v=y+rand(-23,23)
   if(clear(u,v))objects.push([u,v,'tree',rand(.72,1.28),r()])
  }
 }
 objects.sort((a,b)=>a[1]-b[1])
}
@@miniatures.js@@
let renderBuildings
const low=document.createElement('canvas')
function tree([x,y,kind,s,k]){
 ctx.save();ctx.translate(x,y);ctx.scale(s,s)
 const lean=(x+dx)/1850
 oval(5,1,13,4,'#39383760')
 ctx.transform(1,0,-lean,1,0,0)
 ctx.fillStyle='#654333';ctx.fillRect(-2,-16,4,16)
 if(k>.46){
  for(let i=0;i<3;i++){
   let w=13-i*2.7,b=-6-i*9
   shape([[-w,b],[0,b-22],[w,b],[0,b+4]],['#36543d','#45694b','#618351'][i],'#303e38',1.6)
   shape([[-w+2,b-1],[0,b-20],[0,b-2],[-3,b-4]],['#63864a','#81a65b','#a1b956'][i],null)
  }
 }else{
  oval(0,-17,14,14,'#384535')
  oval(0,-18,12,12,k>.2?'#76903e':'#b38b37')
  oval(-3,-21,9,9,k>.2?'#abc452':'#dfb552')
  oval(-6,-24,4,3,k>.2?'#cadb6b':'#f5ce76')
 }
 ctx.restore()
}
function draw(){
 frame=0;if(!map.open)return
 W=map.clientWidth;H=map.clientHeight
 const pitch=3,w=2*Math.ceil(W/6),h=2*Math.ceil(H/6),d=1/pitch
 if(low.width!==w||low.height!==h){
  low.width=w;low.height=h
  paper.width=w;paper.height=h
  Object.assign(paper.style,{position:'absolute',width:w*pitch+'px',height:h*pitch+'px',left:Math.floor((W-w*pitch)/2)+'px',top:Math.floor((H-h*pitch)/2)+'px',imageRendering:'pixelated'})
 }
 unit=max(min(W/1060,H/725),W/2350,H/1750,.44)
 squeeze=min(1,W/1100/unit)
 scale=unit*zoom
 const limit=(a,b)=>max(-b,min(b,a))
 dx=limit(dx,max(0,1295-W/scale/squeeze/2));dy=limit(dy,max(0,895-H/scale/2))
 ctx=low.getContext('2d')
 const ratio=scale*d,cx=w/2+Math.round(dx*ratio*squeeze),cy=h/2+Math.round(dy*ratio)
 ctx.setTransform(ratio*squeeze,0,0,ratio,cx,cy)
 ctx.lineJoin='round';ctx.lineCap='round'
 ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='low'
 ctx.drawImage(base,-1300,-900,2600,1800)
 for(let o of objects)if(abs(o[0]+dx)<W/scale/squeeze/2+65&&abs(o[1]+dy)<H/scale/2+65)tree(o)
 const poses=places.map(([x,y,,code])=>{
  let px=Math.round(cx+x*squeeze*ratio),py=Math.round(cy+y*ratio)
  ctx.save();ctx.setTransform(ratio,0,0,ratio,px,py)
  oval(6,-5,code===7?64:49,code===7?28:17,'#37273946')
  ctx.restore()
  return [px,py,(x+dx)/2050,-.81+(y+dy)/2400]
 })
 const dest=paper.getContext('2d')
 dest.drawImage(low,0,0)
 renderBuildings??=miniatureRenderer()
 dest.drawImage(renderBuildings(w,h,poses,ratio),0,0)
 places.forEach(([x,y,,code],i)=>{
  const el=holder.children[i],w=max(78,(code===7?144:111)*scale),h=max(49,93*scale)
  Object.assign(el.style,{left:W/2+(x+dx)*squeeze*scale+'px',top:H/2+(y+dy+(code===7?39:17))*scale-h/2+'px',width:w+'px',height:h+'px'})
 })
}
function redraw(){if(!frame)frame=requestAnimationFrame(draw)}
function adjust(f,x=W/2,y=H/2){
 let old=zoom
 zoom=min(2.8,max(.8,W/2570/unit/squeeze,H/1770/unit,zoom*f))
 dx+=(x-W/2)*(1/zoom-1/old)/unit/squeeze;dy+=(y-H/2)*(1/zoom-1/old)/unit;redraw()
}
function reset(){zoom=1;dx=dy=0;redraw()}
$('closer').onclick=()=>adjust(1.25)
$('farther').onclick=()=>adjust(.8)
$('homeMap').onclick=reset
$('fold').onclick=()=>map.close()
map.onwheel=e=>{e.preventDefault();adjust(Math.exp(-e.deltaY*.0013),e.clientX,e.clientY)}
map.onpointerdown=e=>{
 if(e.button||e.target.closest('#fold,.atlasKeys,#compass'))return
 drag={x:e.clientX,y:e.clientY,dx,dy,id:e.pointerId}
}
const compass=$('compass')
compass.onclick=()=>{
 night=!night
 map.classList.toggle('night',night)
 active(compass,night)
 compass.title=night?'낮으로 전환':'밤으로 전환'
 compass.setAttribute('aria-label','나침반 · '+compass.title)
 compass.querySelector('b').textContent=night?'낮으로':'밤으로'
 compass.querySelector('div').textContent=night?'☾':'✦'
 hudClock()

 redrawTime()
}
map.onpointermove=e=>{
 $('lantern').style.setProperty('--mx',e.clientX+'px')
 $('lantern').style.setProperty('--my',e.clientY+'px')
 if(!drag||drag.id!==e.pointerId)return
 const x=e.clientX-drag.x,y=e.clientY-drag.y
 if(!drag.moved&&Math.hypot(x,y)<5)return
 drag.moved=true;map.setPointerCapture(e.pointerId);map.classList.add('drag')
 dx=drag.dx+x/scale/squeeze;dy=drag.dy+y/scale;redraw()
}
map.onpointerup=map.onpointercancel=()=>{drag=null;map.classList.remove('drag')}
map.onkeydown=e=>{
 e.stopPropagation()
 if(e.key.startsWith('Arrow')){
  e.preventDefault()
  dx+=({'ArrowLeft':1,'ArrowRight':-1}[e.key]||0)*60/scale
  dy+=({'ArrowUp':1,'ArrowDown':-1}[e.key]||0)*60/scale;redraw()
 }
}
window.addEventListener('resize',()=>{if(map.open)redraw()})
const ranks=[0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5]
async function visit(code){
 if(busy||live.busy)return
 busy=true;veil.showModal();sounds.walk()
 fade.width=Math.ceil(innerWidth/4);fade.height=Math.ceil(innerHeight/4)
 const c=fade.getContext('2d'),tile=document.createElement('canvas')
 tile.width=tile.height=4
 const g=tile.getContext('2d')
 const sweep=out=>new Promise(done=>{
  const start=performance.now()
  function tick(t){
   const f=min(1,(t-start)/380)
   g.clearRect(0,0,4,4);g.fillStyle='#100e0c'
   ranks.forEach((n,i)=>{if(n<Math.round(16*(out?1-f:f)))g.fillRect(i%4,i>>2,1,1)})
   c.clearRect(0,0,fade.width,fade.height);c.fillStyle=c.createPattern(tile,'repeat');c.fillRect(0,0,fade.width,fade.height)
   if(f<1)requestAnimationFrame(tick);else done()
  }
  requestAnimationFrame(tick)
 })
 try{
  await sweep(false)
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
  // 다른 장소면 서버 이동이 승인된 뒤에만 장면을 바꾼다. 거절되면 지금 장면을 유지하고 알림을 띄운다.
  if(live.state&&PLACE_OF_SCENE[code]!==live.state.locationId&&!(await live.travel(PLACE_OF_SCENE[code]))){map.close();await sweep(true);return}
  roomButtons[code].click()
  if(!document.body.classList.contains('static'))steps[4].click()
  else await $('poster').decode().catch(()=>{})
  map.close()
  await sweep(true)
 }finally{sounds.stopWalk();veil.close();busy=false}
}
veil.oncancel=e=>e.preventDefault()
// 출입 버튼도 지도 이동과 같은 디더링 전환과 발소리로 장면을 바꾼다.
$('door').onclick=()=>{if($('door').dataset.to)visit(+$('door').dataset.to)}
function destination(code){
 const current=+map.dataset.scene
 const rooms={0:[0,1,2],3:[3,4],5:[5,6],7:[7],8:[8,9]}[code]
 return rooms[(rooms.indexOf(current)+1)%rooms.length]
}
places.forEach(([x,y,label,code])=>{
 const b=document.createElement('button')
 b.innerHTML='<span>'+label+'<i hidden>현재 위치</i></span>'
 b.onclick=()=>visit(destination(code))
 b.onfocus=()=>{if(b.matches(':focus-visible')&&(abs(x+dx)*scale*squeeze>W*.41||abs(y+dy)*scale>H*.37)){dx=-x;dy=-y;redraw()}}
 holder.append(b)
})
$('tools').children[1].onclick=()=>{
 if(!base)terrain()
 const loc=[0,0,0,3,3,5,5,7,8,8][+map.dataset.scene]
 places.forEach(([,,,code],i)=>{
  let b=holder.children[i];b.classList.toggle('here',code===loc);b.querySelector('i').hidden=code!==loc
  b.querySelector('i').textContent=['외부로','실내로','골목으로','외부로','실내로','외부로','실내로','현재 위치','외부로','실내로'][destination(code)]
 })
 $('guide').textContent=innerWidth<750?'드래그로 이동　·　장소를 눌러 방문':'드래그로 이동　·　휠로 확대　·　장소를 눌러 방문'
 map.showModal();$('fold').focus({preventScroll:true});reset();draw()
}
})()

let locked=null,playing=true,t=0,forced=0,yaw=0,pan=0,rise=0,drag=null,previous=performance.now(),lost=false
const limit=(x,m)=>max(-m,min(m,x))
redrawTime=()=>paint()
function paint(){
 if(lost)return
 const stage=draw(t,forced,yaw,pan,rise,locked??t)
 steps.forEach((el,i)=>active(el,i===stage||(i===0&&!forced)))
 $('seek').value=t
 $('seek').style.setProperty('--p',(t*5)+'%')
 $('time').textContent='00:'+String(floor(t)).padStart(2,'0')
}
function pause(p=!playing){
 if(p&&zoom.id>=0)leaveFocus(false)
 playing=p;previous=performance.now()
 $('state').setAttribute('d',p?'M5 4h5v16H5zM14 4h5v16h-5z':'M6 3v18l15-9Z')
 $('play').title=p?'일시 정지':'재생'
 $('play').setAttribute('aria-label',$('play').title)
}
function change(r){
 leaveFocus();room=r;pan=rise=yaw=0;mark(room,level);paint()
}
function resolution(l){
 if(level===l)return
 level=l;mark(room,level);paint()
}
function lockCamera(lock){
 locked=lock?t:null
 active($('lock'),lock)
}
$('lock').onclick=()=>{
 if(locked===null){
  if(!forced)forced=4
  lockCamera(true)
  pause(true)
 }else{t=locked;lockCamera(false)}
 paint()
}
function reset(){
 leaveFocus(false)
 lockCamera(false)
 t=0;forced=4;pause(false);change(room)
}
let lastGlow=0,lightClock=0
function tick(now){
 const idle=(!playing||locked!==null)&&shimmer&&zoom.id<0&&!drag&&!document.hidden&&!window.frame
 if(!idle)restingLight=null
 else if(!document.querySelector('dialog[open]')&&now-lastGlow>=80){
  lightClock+=Math.min(1000,now-lastGlow)*.001
  lastGlow=now
  restingLight=[0,1,2].map(i=>{
   const a=lightClock+i*2.27
   return .93+.17*Math.sin(a*.92)+.061*Math.sin(a*1.77)+.033*Math.cos(a*2.45)
  })
  if(!playing)paint()
 }
 if(lost)return
 if(tween)moveFocus(now)
 else if(playing&&!$("interview").open&&!$("book").open&&!$("report").open&&!$("atlas").open&&!drag&&!document.hidden){
 t+=max(0,min(.25,(now-previous)*.001))
 if(t>=20){t-=20;if(!forced&&locked===null)change((room+1)%scenes.length)}
 paint()
 }
 previous=now;requestAnimationFrame(tick)
}
$('shimmer').onclick=()=>{shimmer=!shimmer;active($('shimmer'),shimmer);paint()}
$('play').onclick=()=>pause()
$('seek').oninput=e=>{pause(false);t=Number(e.target.value);paint()}
$('reset').onclick=reset
$('save').onclick=()=>{pause(false);paint();saveFile(current().toDataURL('image/png'),room,level)}
roomButtons.forEach((el,i)=>el.onclick=()=>change(i))
modes.forEach((el,i)=>el.onclick=()=>resolution(i))
steps.forEach((el,i)=>el.onclick=()=>{
 leaveFocus();forced=i
 if(!i){lockCamera(false);t=yaw=pan=rise=0;pause(true)}
 paint()
})
$('art').onpointerdown=e=>{
 if(zoom.id>=0)return
 if(!e.isPrimary||e.target.closest('button'))return
 $('art').setPointerCapture(e.pointerId)
 drag={x:e.clientX,y:e.clientY,yaw,pan,rise}
}
$('art').onpointermove=e=>{
 if(!drag||!e.isPrimary)return
 let dx=(e.clientX-drag.x)/current().clientWidth,dy=(e.clientY-drag.y)/current().clientHeight
 if(e.shiftKey)pan=limit(drag.pan+dx*3,(room===1||room===4||room===6||room===9)?.57:.88)
 else yaw=limit(drag.yaw+dx*.761,(room===1||room===4||room===6||room===9)?.187:.299)
 rise=limit(drag.rise-dy*57,(room===0||room===3||room===5)?9:11)
 paint()
}
$('art').onlostpointercapture=()=>{drag=null}
let tween=null,resumePlaying=false
function leaveFocus(resume=true){
 if(zoom.id<0)return
 tween=null;zoom.slide=null;zoom.id=-1;zoom.amount=0
 $('back').hidden=true;document.body.classList.remove('zooming')
 if(resume)pause(resumePlaying)
 locate()
}
function animateFocus(end){
 const from=zoom.amount
 tween={from,end,start:performance.now(),duration:Math.max(120,Math.abs(end-from)*(room===1?1080:780))}
}
focusOn=i=>{
 if(evidence[i][0]!==room)return
 if(zoom.id===i)return
 if(zoom.id>=0&&zoom.camera){
  sounds.effect('inspectIn')
  zoom.slide={origin:zoom.camera,f:0}
  zoom.id=i
  tween={from:zoom.amount,end:1,start:performance.now(),duration:620}
  locate();return
 }
 sounds.effect('inspectIn')
 resumePlaying=playing
 pause(false);drag=null
 zoom.camera=null;zoom.id=i;zoom.amount=0
 $('back').hidden=false;document.body.classList.add('zooming')
 locate();animateFocus(1)
}
backOut=()=>{if(zoom.id>=0&&tween?.end!==0){sounds.effect('inspectOut');zoom.slide=null;animateFocus(0)}}
function moveFocus(now){
 let {from,end,start,duration}=tween
 let f=limit(Math.max(0,(now-start)/duration),1)
 zoom.amount=from+(end-from)*f*f*(3-2*f)
 if(zoom.slide)zoom.slide.f=f*f*(3-2*f)
 if(f>=1){
  zoom.slide=null
  tween=null
  if(!end)leaveFocus()
 }
 paint()
}

mark(room,level)
reset()
paint();$('poster').hidden=true;requestAnimationFrame(tick)
sceneReady=true;syncScene()

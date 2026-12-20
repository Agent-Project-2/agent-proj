const sounds=(()=>{
 const music=$('score'),control=$('musicSwitch'),source=music.getAttribute('src')
 let ctx,bus,clips,stopped=false,localURL,stepsTimer,walking
 function level(slider){
  const value=slider.valueAsNumber
  slider.style.setProperty('--p',value+'%')
  slider.nextElementSibling.textContent=value+'%'
  if(slider.id==='musicLevel')music.volume=value/100
  else if(bus)bus.gain.value=value/100
 }
 for(const slider of [$('musicLevel'),$('fxLevel')]){
  slider.oninput=()=>level(slider);level(slider)
 }
 function play(){
  if(!stopped&&music.paused)music.play().catch(()=>{})
 }
 music.onplaying=()=>control.textContent='음악 정지'
 music.onpause=()=>control.textContent='음악 재생'
 control.onclick=()=>{
  stopped=!music.paused
  if(stopped)music.pause();else play()
 }
 function choose(file){
  if(localURL)URL.revokeObjectURL(localURL)
  localURL=file?URL.createObjectURL(file):null
  music.src=localURL||source
  $('songName').textContent=file?file.name:'연리마을 · 마지막 당직'
  $('defaultScore').hidden=!file;stopped=false;play()
 }
 $('selectScore').onclick=()=>$('localScore').click()
 $('localScore').onchange=e=>{if(e.target.files.length)choose(e.target.files[0]);e.target.value=''}
 $('defaultScore').onclick=()=>choose(null)
 music.onerror=()=>{$('songName').textContent='이 음원을 재생할 수 없습니다.';control.textContent='음악 재생'}
 $('soundPanel').onkeydown=e=>e.stopPropagation()
 // Synthesize the foley once, then replay the same short buffers for matching actions.
 function render(seconds,mix){
  const rate=24000,clip=ctx.createBuffer(1,Math.round(seconds*rate),rate),a=clip.getChannelData(0)
  let seed=1978
  const noise=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/2147483648-1)
  function brush(start,len,vol,cut,attack=.07){
   let low=0,bass=0
   for(let j=0;j<len*rate;j++){
    const x=j/(len*rate),n=noise()
    low+=cut*(n-low);bass+=cut*.22*(low-bass)
    a[Math.floor(start*rate)+j]+=vol*(low-bass)*Math.min(1,x/attack)*(1-x)**1.55
   }
  }
  function tone(start,len,hz,end,vol,pixel=false){
   let phase=0
   for(let j=0;j<len*rate;j++){
    const x=j/(len*rate)
    phase+=(hz+(end-hz)*Math.sqrt(x))/rate
    const s=pixel?Math.round(5*(1-4*Math.abs(phase%1-.5)))/5:Math.sin(phase*Math.PI*2)
    a[Math.floor(start*rate)+j]+=vol*s*(1-x)**3*Math.min(1,j/30)
   }
  }
  mix(brush,tone)
  return clip
 }
 function start(){
  play()
  if(!window.AudioContext)return
  if(!ctx){
   ctx=new AudioContext();bus=ctx.createGain();bus.connect(ctx.destination);level($('fxLevel'))
   clips={
    inspectIn:render(.48,(b,t)=>{
     b(0,.32,.36,.26,.45);t(.012,.24,196,523,.17)
     t(.144,.19,523,523,.18,true);t(.22,.25,784,784,.12,true)
    }),
    inspectOut:render(.39,(b,t)=>{
     t(0,.15,587,493,.18,true);t(.075,.23,392,196,.21)
     b(.038,.31,.32,.19,.28);t(.22,.16,164,82,.28)
    }),
    click:render(.125,(b,t)=>{b(0,.024,.33,.74);t(0,.073,820,392,.28,true);t(.024,.095,1245,981,.117,true)}),
    page:render(.65,(b,t)=>{
     for(let j=0;j<16;j++)b(.018*j,.17,.13+.051*Math.sin(j*.8),.23+.037*j,.38)
     b(.08,.38,.34,.12,.3);b(.296,.213,.41,.46);b(.365,.21,.3,.24);t(.34,.18,198,65,.11)
    }),
    book:render(.51,(b,t)=>{b(0,.23,.32,.34,.58);b(.118,.17,.59,.62);t(.118,.34,162,54,.58);t(.125,.15,370,108,.24);b(.18,.3,.29,.21)}),
    left:render(.17,(b,t)=>{t(0,.132,216,72,.4,true);b(0,.067,.48,.31);b(.046,.117,.29,.62)}),
    right:render(.17,(b,t)=>{t(0,.15,184,61,.41,true);b(.01,.096,.43,.27);b(.055,.1,.23,.54)})
   }
  }
  if(ctx.state==='suspended')ctx.resume().catch(()=>{})
 }
 function effect(name,target=bus){
  if(!ctx||!clips[name])return
  const voice=ctx.createBufferSource()
  voice.buffer=clips[name];voice.connect(target);voice.start()
 }
 function stopWalk(){
  clearInterval(stepsTimer)
  if(walking)walking.disconnect()
  walking=null
 }
 function walk(){
  stopWalk()
  if(!ctx)return
  walking=ctx.createGain();walking.connect(bus)
  let k=0
  function step(){effect(k++%2?'right':'left',walking)}
  step();stepsTimer=setInterval(step,196)
 }
 for(const name of ['pointerdown','keydown','click'])document.addEventListener(name,e=>{
  if(e.isTrusted&&!e.repeat&&e.target!==control)start()
 },true)
 document.addEventListener('click',e=>{
  const btn=e.target.closest('button')
  if(!btn)return
  if(btn===$('tools').children[1])effect('page')
  else if(btn.id==='shut')effect('book')
  else if(btn.closest('#tools,#sections,.actions')||['play','leadersToggle','toggle'].includes(btn.id))effect('click')
 },true)
 $('atlas').addEventListener('close',()=>{if(!walking)effect('page')})
 $('fxLevel').onchange=()=>effect('click')
 document.addEventListener('keydown',e=>{
  if(e.code==='KeyM'&&!e.repeat&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!document.querySelector('dialog[open]')){
   music.muted=!music.muted
   if(bus)bus.gain.value=music.muted?0:Number($('fxLevel').value)/100
  }
 })
 return {walk,stopWalk,effect}
})()

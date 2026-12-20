 const details=caseImages
 const halo=new Image()
 halo.id='idleHalo';halo.alt='';halo.setAttribute('aria-hidden','true')
 $('poster').after(halo)
 function refreshHalo(){
  halo.src=haloFrames[(night?40:0)+l*10+r]
  halo.hidden=false
 }
 $('shimmer').onclick=()=>{
  active($('shimmer'),$('shimmer').getAttribute('aria-pressed')!=='true')
  halo.classList.toggle('off',$('shimmer').getAttribute('aria-pressed')!=='true')
 }
 redrawTime=()=>{if(zoom.id<0)display();else posterSwap(night?nightFrames[40+zoom.id]:details[zoom.id])}
 function dissolve(update){
  const poster=$('poster'),old=poster.cloneNode(false)
  old.removeAttribute('id');old.alt='';old.className='plateFade'
  $('art').querySelectorAll('.plateFade').forEach(p=>p.remove())
  poster.after(old);update()
  const anim=old.animate([{opacity:1},{opacity:0}],{duration:420,easing:'ease-in-out',fill:'forwards'})
  anim.onfinish=()=>old.remove()
 }
 focusOn=i=>{
  if(!details[i]||zoom.id===i)return
  // 확대한 채 다른 조사 대상으로 넘어갈 때도 확대할 때와 같은 효과음을 낸다.
  sounds.effect('inspectIn')
  halo.hidden=true;zoom.id=i;zoom.amount=1;locate()
  dissolve(()=>posterSwap(night?nightFrames[40+i]:details[i]))
  // 실시간 모드와 같이 확대한 동안에는 출입 버튼을 숨긴다.
  $('back').hidden=false;document.body.classList.add('zooming')
 }
 function posterSwap(src){$('poster').src=src}
 backOut=()=>{if(zoom.id>=0){sounds.effect('inspectOut');dissolve(display)}}

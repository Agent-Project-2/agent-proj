let inspectFacts=[],inspectionId=-1
const panelInfo=document.createElement('section')
panelInfo.id='reading'
panelInfo.setAttribute('aria-label','조사 대상 상세')
panelInfo.innerHTML='<div class="readIndex"><span></span><button aria-label="이전 조사 대상">‹</button><button aria-label="다음 조사 대상">›</button></div><strong></strong><p></p>'
$('hud').append(panelInfo)
function typeLine(node,txt,delay=0,scroll=null){
 const chars=Array.from(txt),duration=Math.min(chars.length*36,1500),start=performance.now()+delay
 const token=node.typing={}
 node.textContent=''
 function update(now){
  if(!node.isConnected||token!==node.typing)return
  const f=duration?Math.min(1,Math.max(0,(now-start)/duration)):1
  const follow=scroll&&scroll.scrollHeight-scroll.clientHeight-scroll.scrollTop<18
  node.textContent=chars.slice(0,Math.ceil(f*chars.length)).join('')
  if(follow)scroll.scrollTop=scroll.scrollHeight
  if(f<1)requestAnimationFrame(update)
 }
 requestAnimationFrame(update)
 return duration+delay
}
function displayInspection(id){
 if(id===inspectionId)return
 inspectionId=id
 panelInfo.classList.toggle('visible',id>=0)
 panelInfo.inert=id<0
 if(id<0)return
 const group=evidence.map((_,j)=>j).filter(j=>evidence[j][0]===evidence[id][0]),k=group.indexOf(id)
 panelInfo.querySelector('span').textContent='현장 조사　'+(k+1)+' / '+group.length
 panelInfo.querySelectorAll('button').forEach((b,j)=>{
  b.hidden=group.length===1
  b.onclick=()=>focusOn(group[(k+group.length+(j?1:-1))%group.length])
 })
 const time=typeLine(panelInfo.querySelector('strong'),evidence[id][1],120)
 typeLine(panelInfo.querySelector('p'),inspectFacts[id],time+60)
 panelInfo.scrollTop=0
}
panelInfo.inert=true
$('art').addEventListener('click',e=>{
 if(zoom.id<0||e.target.closest('button,#reading')||document.body.classList.contains('static'))return
 const id=hit(e)
 if(id>=0&&id!==zoom.id)focusOn(id)
})

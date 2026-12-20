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
 const group=evidence.map((_,j)=>j).filter(j=>evidence[j][0]===evidence[id][0]&&pinOpen(j)),k=Math.max(0,group.indexOf(id))
 panelInfo.querySelector('span').textContent='현장 조사　'+(k+1)+' / '+group.length
 panelInfo.querySelectorAll('button').forEach((b,j)=>{
  b.hidden=group.length<2
  b.onclick=()=>focusOn(group[(k+group.length+(j?1:-1))%group.length])
 })
 panelInfo.querySelectorAll('.found').forEach(n=>n.remove())
 const text=panelInfo.querySelector('p')
 const time=typeLine(panelInfo.querySelector('strong'),evidence[id][1],120)
 text.typing=null;text.textContent='살펴보는 중…'
 panelInfo.scrollTop=0
 // 확대한 대상은 서버에 조사를 요청한다. 이미 조사한 대상은 시간을 쓰지 않고 같은 결과를 다시 받는다.
 live.inspect(PIN_OBJECTS[id]).then(found=>{
  if(inspectionId!==id)return
  if(!found){text.textContent='조사 결과를 받지 못했습니다.';return}
  const end=typeLine(text,found.message,time+60)
  const notes=[]
  if(found.evidence){
   const e=found.evidence
   notes.push(['found',(found.isNew?'증거 확보 · ':'수첩 보관 · ')+e.id+'　'+e.title])
   notes.push(['found detail',e.detail])
  }
  if(found.unlocked?.length)notes.push(['found','새로 살펴볼 대상 · '+found.unlocked.join(', ')])
  for(const [cls,txt] of notes){
   const p=document.createElement('p');p.className=cls;panelInfo.append(p);typeLine(p,txt,end+120)
  }
 })
}
panelInfo.inert=true
$('art').addEventListener('click',e=>{
 if(zoom.id<0||e.target.closest('button,#reading')||document.body.classList.contains('static'))return
 const id=hit(e)
 if(id>=0&&id!==zoom.id)focusOn(id)
})

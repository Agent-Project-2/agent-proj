;(()=>{
 // 주민 면담. 주민별로 서버에 저장된 하나의 대화를 보이고, 위 탭은 다음 말의 방식(질문·설득·약속·증거 제시)만 고른다.
 const panel=$('interview'), log=$('mLog'), message=$('mMessage'), proof=$('mProof')
 const topics=['질문','설득','약속','증거 제시']
 const prompts=['질문을 입력하세요','설득할 내용을 입력하세요','약속할 내용을 입력하세요']
 const drafts=RESIDENT_ORDER.map(()=>topics.map(()=>({draft:'',id:''})))
 const talked=new Set()
 let person=0, mode=0, pending=null
 const current=()=>drafts[person][mode]
 const npcOf=i=>residentAt(i)
 const nameOf=i=>npcOf(i)?.name??'주민'
 function tabs(group,labels,change){
  group.replaceChildren()
  labels.forEach((label,i)=>{
   const b=document.createElement('button')
   b.type='button';b.textContent=label
   b.onclick=()=>{if(change(i)!==false)render()}
   group.append(b)
  })
 }
 tabs($('mTopics'),topics,i=>{mode=i})
 function people(){
  tabs($('mPeople'),RESIDENT_ORDER.map((_,i)=>nameOf(i)),i=>{if(pending)return false;finish(person);person=i})
 }
 people()
 function fillProof(){
  const keep=proof.value
  proof.replaceChildren(new Option(mode===2?'약속할 증거 (선택)':'확보 증거 선택',''))
  for(const e of live.state?.evidence??[])proof.add(new Option(e.id+'　'+e.title,e.id))
  proof.value=[...proof.options].some(o=>o.value===keep)?keep:''
 }
 proof.onchange=()=>current().id=proof.value
 message.oninput=()=>{current().draft=message.value;message.setCustomValidity('')}
 const evidenceTitle=id=>live.state?.evidence.find(e=>e.id===id)?.title??id
 const turnsOf=i=>live.state?.interviews?.[RESIDENT_ORDER[i]]??[]
 // 수첩의 면담 기록 상세. 면담 기록 유형(전체·질문·설득·약속·증거 제시)으로 거른다.
 fillTranscript=(sheet,i)=>{
  const layout=document.createElement('div'),entries=document.createElement('div')
  layout.className='transcript';entries.className='chronicle';entries.tabIndex=0
  sheet.querySelector('p')?.remove()
  const frame=sheet.querySelector('.polaroid'),canvas=document.createElement('canvas')
  canvas.width=canvas.height=128;drawPortrait(i,canvas);frame.replaceChildren(canvas,nameOf(i))
  const transcript=document.createElement('div'),filters=document.createElement('div')
  transcript.className='transcriptBody';filters.className='transcriptTabs'
  filters.setAttribute('role','group');filters.setAttribute('aria-label','면담 기록 유형')
  entries.setAttribute('aria-label',nameOf(i)+' 면담 기록')
  const turns=turnsOf(i)
  const empty=document.createElement('p');empty.textContent='아직 이 유형의 면담 기록이 없습니다.';empty.hidden=turns.length>0
  tabs(filters,['전체',...topics],n=>{
   Array.from(filters.children).forEach((btn,j)=>active(btn,n===j))
   const rows=Array.from(entries.children)
   rows.forEach((row,j)=>row.hidden=!!n&&turns[j].intent!==INTENTS[n-1])
   empty.hidden=rows.some(row=>!row.hidden)
   entries.scrollTop=entries.scrollHeight
   return false
  })
  active(filters.firstChild,true)
  transcript.append(filters,entries,empty)
  layout.append(frame,transcript);sheet.append(layout)
  turns.forEach((turn,j)=>{
   const section=document.createElement('article'),heading=document.createElement('b')
   heading.textContent=String(j+1).padStart(2,'0')+'　'+topics[INTENTS.indexOf(turn.intent)]+'　'+stamp(turn.gameMinute)
   section.append(heading)
   const id=turn.presentedEvidenceId
   if(id){
    const img=new Image;img.width=1600;img.height=640;img.src=plateOf(id);img.alt=evidenceTitle(id);section.append(img)
   }
   for(const value of ['수사관　'+(id?'「'+evidenceTitle(id)+'」 제시':turn.question??''),nameOf(i)+'　'+(turn.text??'')]){
    const p=document.createElement('p');p.textContent=value;section.append(p)
   }
   const official=live.official(turn.eventId)
   if(official){
    const p=document.createElement('p');p.className='official'
    p.textContent='공식 진술로 기록됨'+(official.text.trim()===String(turn.text??'').trim()?'':'　'+official.text)
    section.append(p)
   }
   entries.append(section)
  })
  requestAnimationFrame(()=>{entries.scrollTop=entries.scrollHeight})
 }
 function line([txt,npc,id,tag],animate=false,delay=0){
  const row=document.createElement('div'), label=document.createElement('b')
  row.className=npc===null?'scene':npc?'reply':'ask'
  label.textContent=npc===null?'':npc?nameOf(person):'수사관'+(tag?'　·　'+tag:'')
  if(npc!==null)row.append(label)
  if(id){
   const card=document.createElement('div'), img=new Image
   card.className='mCard';img.src=plateOf(id);img.alt=evidenceTitle(id)
   card.append(img,document.createTextNode(img.alt));row.append(card)
  }
  const body=document.createElement('span')
  row.append(body);log.append(row)
  if(animate===true)return typeLine(body,txt,delay,log)
  body.textContent=txt
  return row
 }
 function history(animate=false){
  log.replaceChildren()
  const npc=npcOf(person),turns=turnsOf(person)
  if(npc?.opening)line([npc.opening,null])
  turns.forEach((turn,j)=>{
   const last=animate&&j===turns.length-1
   const tag=turn.intent==='question'?'':topics[INTENTS.indexOf(turn.intent)]
   line([turn.presentedEvidenceId?'「'+evidenceTitle(turn.presentedEvidenceId)+'」를 제시했다.':turn.question??'',false,turn.presentedEvidenceId,tag])
   const reply=turn.text??''
   if(last)line([reply,true],true)
   else line([reply,true])
   const official=live.official(turn.eventId)
   if(official){
    const row=line(['공식 진술로 기록됨'+(official.text.trim()===reply.trim()?'':'　'+official.text),null])
    row.classList.add('official')
   }
  })
  if(pending&&pending.person===person){
   line([pending.text,false,pending.id,pending.tag])
   line(['…',true]).classList.add('waiting')
  }
  log.scrollTop=log.scrollHeight
 }
 function where(npc){
  if(!npc||!live.state)return ''
  return npc.locationId===live.state.locationId?'':'　·　'+(PLACE_LABELS[npc.locationId]??npc.locationId)
 }
 function render(){
  for(const [group,index] of [[$('mTopics'),mode],[$('mPeople'),person]])
   Array.from(group.children).forEach((b,i)=>active(b,i===index))
  Array.from($('mPeople').children).forEach((b,i)=>b.textContent=nameOf(i))
  message.hidden=message.disabled=mode===3
  proof.hidden=proof.disabled=mode<2
  proof.required=mode===3
  fillProof()
  message.value=current().draft;message.setCustomValidity('')
  message.placeholder=prompts[mode]||'';message.setAttribute('aria-label',topics[mode]+' 내용')
  message.maxLength=240
  proof.value=current().id
  $('mSubmit').textContent=mode===3?'제시':'전송'
  $('mSubmit').disabled=!!pending
  const npc=npcOf(person)
  $('mCaption').textContent=(npc?npc.name+'  ·  '+npc.occupation:'')+where(npc)
  const turns=turnsOf(person),last=turns.findLast(t=>t.text)
  $('mQuote').textContent=last?'“'+last.text+'”':npc?.attitude??''
  drawPortrait(person,$('mPhoto'));history()
 }
 // 면담을 마친 주민에게만 면담 종료를 알린다(이전 화면과 같은 규칙).
 function finish(i){
  const id=RESIDENT_ORDER[i]
  if(talked.delete(id))live.endInterview(id)
 }
 $('mSend').onsubmit=async e=>{
  e.preventDefault()
  if(pending||live.busy)return
  const rec=current(),id=mode>=2?proof.value:'',txt=mode===3?'':message.value.trim()
  if(!txt&&mode!==3){message.setCustomValidity('내용을 입력하세요.');message.reportValidity();return}
  if(mode===3&&!id){proof.reportValidity();return}
  const data=mode===3?{evidenceId:id}:{text:txt}
  if(mode===2&&id)data.promisedEvidenceId=id
  const who=person,npcId=RESIDENT_ORDER[who]
  pending={person:who,text:mode===3?'「'+evidenceTitle(id)+'」를 제시했다.':txt,id:mode===3?id:'',tag:mode?topics[mode]:''}
  render()
  const ok=await live.talk(npcId,INTENTS[mode],data)
  pending=null
  if(ok){
   talked.add(npcId)
   rec.draft='';rec.id=''
  }
  if(!panel.open)return
  render()
  if(ok&&who===person)history(true)
  ;(mode===3?proof:message).focus()
 }
 document.addEventListener('live:state',()=>{if(panel.open&&!pending)render()})
 document.addEventListener('live:records',()=>{if(panel.open&&!pending)history()})
 $('mLeft').onwheel=e=>{
  if(!log.contains(e.target)&&e.target!==proof){e.preventDefault();log.scrollTop+=e.deltaY*(e.deltaMode?16:1)}
 }
 panel.onkeydown=e=>e.stopPropagation()
 panel.onclose=()=>finish(person)
 panel.oncancel=e=>{if(pending)e.preventDefault()}
 $('mClose').onclick=()=>{if(!pending)panel.close()}
 panel.onclick=e=>{if(e.target===panel&&!pending)panel.close()}
 $('meet').onclick=()=>{
  if(!live.state)return
  surfaces();panel.style.setProperty('--grain',book.style.getPropertyValue('--grain'))
  // 지금 장소에 있는 주민을 먼저 보인다.
  const here=RESIDENT_ORDER.findIndex(id=>live.state.residents.find(n=>n.id===id)?.locationId===live.state.locationId)
  if(here>=0)person=here
  people();panel.showModal();render();live.loadRecords()
 }
})()

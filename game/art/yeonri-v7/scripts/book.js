;(()=>{
 // 사건 수첩. 서버 공개 상태(증거·면담·활동)와 수첩 기록(연결·모순·추론, 타임라인), 인물 관계를 그린다.
 const book=$('book'), content=$('entries'), detail=$('inspectFile'), tabs=$('sections')
 const categories=['확보 증거','면담 기록','활동 기록','연결-모순','타임라인','인물 관계']
 const colors=['#51463e','#384343','#674a3d','#494639']
 // 조사 대상 확대 화면의 설명은 서버 조사 결과로 채운다(extras.js). 수첩 첫 장 사진만 v7 그대로 쓴다.
 const nodes=[[22,13,-8],[73,10,7],[80,59,-5],[33,63,6]]
 const EVENT_LABELS={arrival:'도착',travelled:'장소 이동',inspected:'현장 조사',interview_turn:'주민 면담',interview_ended:'면담 종료',npc_action_applied:'주민 행동'}
 const KIND_NOTES={link:'연결',contradiction:'모순',inference:'추론'}
 let current=0,pair=-1,observer,lastFocus,texture=false
 let draft={kind:'contradiction',refs:[],summary:''}
 function surfaces(){
  if(texture)return
  texture=true
  let seed=78
  const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  for(let cork of [false,true]){
   let tile=document.createElement('canvas');tile.width=tile.height=384
   let ctx=tile.getContext('2d')
   for(let i=0;i<99000;i++){
    ctx.fillStyle=(rand()<.49?'rgba(18,8,1,':'rgba(255,229,178,')+rand()*(cork?.39:.18)+')'
    ctx.fillRect(rand()*384,rand()*384,cork?rand()*5:1,cork?rand()*3:1)
   }
   book.style.setProperty(cork?'--cork':'--grain','url('+tile.toDataURL()+')')
  }
 }
 let fillTranscript
 @@interview.js@@
 const people=()=>RESIDENT_ORDER.map((_,i)=>residentAt(i)).filter(Boolean)
 function portrait(i){
  const npc=residentAt(i)
  return '<div class="polaroid"><img src="'+esc(portraitImage(i).src)+'" alt="" width="128" height="128">'+esc(npc?.name??'')+'</div>'
 }
 const print=id=>'<div class="print" style="background-image:url('+plateOf(id)+')"></div>'
 const evidenceList=()=>live.state?.evidence??[]
 const firstFact=text=>live.detailParts(text).facts[0]??text
 function lastWords(i){
  const turns=live.state?.interviews?.[RESIDENT_ORDER[i]]??[],last=turns.findLast(t=>t.text)
  return last?'“'+last.text+'”':residentAt(i)?.opening??''
 }
 function acquisition(e){
  const s=live.state,at=s.places.find(p=>p.id===e.acquired.locationId),who=s.residents.find(n=>n.id===e.acquired.sourceId)
  const how=who?who.name+'의 자발적 제공':({dispatch:'파견 서류 인계',inspection:'현장 자료 확인',official_record:'공식 기록 조회'})[e.acquired.method]??'현장 자료 확인'
  return (at?PLACE_LABELS[at.id]??at.name:'')+'　·　'+stamp(e.acquired.gameMinute)+'　·　'+how
 }
 function sheet(kicker,title,body){
  lastFocus=document.activeElement
  detail.innerHTML='<div class="sheet"><button class="dismiss" aria-label="상세 닫기">×</button><small>'+kicker+'</small><h2>'+title+'</h2>'+body+'</div>'
  detail.hidden=false
  book.querySelector('.binder').inert=true
  detail.querySelector('button').focus()
 }
 function read(i){
  if(current===1){
   sheet('CASE 01　 /　면담 기록　'+String(i+1).padStart(3,'0'),esc(residentAt(i)?.name+' · '+residentAt(i)?.occupation),portrait(i)+'<p></p>')
   fillTranscript(detail.firstElementChild,i)
   return
  }
  const e=evidenceList().find(x=>x.id===i)
  if(!e)return
  const {facts,limits}=live.detailParts(e.detail)
  sheet('CASE 01　 /　확보 증거　'+esc(e.id)+'　·　'+esc(e.kind),esc(e.title),print(e.id)+
   '<p class="facts"><b>확인된 사실</b>'+esc(facts.join(' '))+'</p>'+
   (limits.length?'<p class="limits"><b>이 자료만으로 알 수 없는 점</b>'+esc(limits.join(' '))+'</p>':'')+
   '<dl class="specs"><dt>출처</dt><dd>'+esc(e.source)+'</dd><dt>사건 시각</dt><dd>'+esc(e.eventTime)+'</dd><dt>확보</dt><dd>'+esc(acquisition(e))+'</dd></dl>')
 }
 // 사건 개요와 새 조사(이전 화면의 부가 기능)는 수첩 표지 아래 작은 서류 버튼으로 연다.
 function brief(){
  const goal=live.goal(),list=items=>'<ul>'+items.map(t=>'<li>'+esc(t)+'</li>').join('')+'</ul>'
  sheet('CASE 01　 /　사건 개요',esc(live.state.caseTitle),
   '<div class="brief"><h3>사건 배경</h3>'+list(live.caseText.background)+'<h3>수사 목적</h3>'+list(live.caseText.purpose)+
   '<h3>지금 할 일　·　'+esc(goal.title)+'</h3><p>'+esc(goal.text)+'</p><p class="meta">확보한 증거 '+evidenceList().length+'개'+(live.records?'　·　공식 진술 '+live.officialCount()+'개':'')+'</p>'+
   '<h3>수사 방법</h3>'+list(live.caseText.method)+'</div>')
 }
 function restart(){
  sheet('CASE 01　 /　새 조사','새 조사를 시작할까요?',
   '<p>이 브라우저의 수첩과 면담 기록을 비우고 무연리 광장에 다시 도착합니다. 지금까지의 조사는 되돌릴 수 없습니다.</p><div class="sheetActions"><button type="button" class="paperBtn" data-act="keep">계속 수사</button><button type="button" class="paperBtn seal" data-act="restart">새 조사 시작</button></div>')
 }
 function wall(){
  const relations=live.relations
  content.innerHTML='<div class="tip">'+(relations===null?'인물 관계를 불러오는 중…':'붉은 실을 눌러 두 사람의 관계와 조사로 확인한 사실을 보세요. 마을에 알려진 관계와, 확보한 증거·공식 진술로 드러난 사실만 적습니다.')+'</div><div class="cork"></div>'
  const board=content.lastChild,links=relations??[]
  const index=id=>RESIDENT_ORDER.indexOf(id)
  board.innerHTML=nodes.map((n,i)=>'<button class="photo" data-person="'+i+'" style="--a:'+n[2]+'deg;--c:'+colors[i]+'" aria-label="'+esc(residentAt(i)?.name)+'"><span style="background-image:url('+esc(portraitImage(i).src)+')"></span>'+esc(residentAt(i)?.name??'')+'</button>').join('')+
   links.map((r,k)=>'<button class="strand" data-pair="'+k+'" aria-label="'+esc(r.between.map(id=>residentAt(index(id))?.name).join('와 ')+' 관계 · '+r.label)+'"></button>').join('')+'<div class="note" hidden></div>'
  const pics=board.querySelectorAll('.photo'),lines=board.querySelectorAll('.strand')
  function place(){
   const w=board.clientWidth,h=board.clientHeight,chosen=pair>=0?links[pair].between.map(index):[]
   const points=nodes.map(([x,y],i)=>{
    const pick=chosen.includes(i)
    if(pick){x=chosen[0]===i?27:73;y=10}
    let p=pics[i]
    p.style.left=x+'%';p.style.top=y+'%'
    p.classList.toggle('chosen',pick)
    p.disabled=pair>=0
    return [x*w/100,y*h/100]
   })
   lines.forEach((l,k)=>{
    let [a,b]=links[k].between.map(index),[x,y]=points[a],[u,v]=points[b]
    Object.assign(l.style,{left:x+'px',top:y+'px',width:Math.hypot(u-x,v-y)+'px',transform:'rotate('+Math.atan2(v-y,u-x)+'rad)'})
    l.classList.toggle('on',pair===k)
    l.disabled=pair>=0
   })
  }
  observer=new ResizeObserver(place);observer.observe(board);place()
  board.update=()=>{
   board.classList.toggle('selected',pair>=0)
   const note=board.lastChild
   note.hidden=pair<0
   place()
   if(pair>=0){
    const r=links[pair],names=r.between.map(id=>residentAt(index(id))?.name).join(' — ')
    const facts=r.facts.length?r.facts.map(f=>'<p><b>'+esc(f.title)+'</b>　'+esc(f.text)+'<small class="refs">근거 · '+f.basisRefs.map(ref=>esc(live.refLabel(ref))).join(', ')+'</small></p>').join(''):'<p>조사로 확인한 사실이 아직 없습니다. 관계를 뒷받침하는 증거와 공식 진술이 모두 확보되면 사실로 정리됩니다.</p>'
    note.innerHTML='<strong>'+esc(names)+'　'+esc(r.label)+'</strong>'+facts+'<button>보드로 돌아가기 ↩</button>'
    note.querySelector('button').onclick=back
    note.querySelector('button').focus({preventScroll:true})
   }
  }
 }
 // 연결·모순·추론 기록. 근거를 골라 수첩에 남기면 서버가 검증해 저장한다.
 function notes(){
  const records=live.records
  if(records===null){content.innerHTML='<div class="tip">수첩 기록을 불러오는 중…</div>';return}
  const mine=records.filter(r=>r.kind in KIND_NOTES).toReversed()
  const kinds=live.recordKinds,need=kinds[draft.kind].min,items=live.basisItems()
  content.innerHTML='<form class="noteForm" id="noteForm"><div class="tip">근거 두 개를 골라 같은 사실을 가리키면 연결, 서로 맞지 않으면 모순으로 남깁니다. 근거 하나로 이끌어 낸 생각은 추론입니다.</div>'+
   '<div class="transcriptTabs" role="radiogroup" aria-label="기록 종류">'+Object.entries(kinds).map(([id,k])=>'<button type="button" data-kind="'+id+'" aria-pressed="'+(draft.kind===id)+'">'+k.label+'</button>').join('')+'</div>'+
   '<fieldset><legend>근거 선택　·　최소 '+need+'개　·　'+esc(kinds[draft.kind].hint)+'</legend>'+(items.length?items.map(it=>'<label><input type="checkbox" name="basis" value="'+esc(it.key)+'"'+(draft.refs.includes(it.key)?' checked':'')+'><span>'+esc(it.label)+'</span></label>').join(''):'<p>아직 확보한 근거가 없습니다.</p>')+'</fieldset>'+
   '<label class="summary">기록 내용<textarea name="summary" maxlength="400" rows="2" required placeholder="두 근거가 무엇을 말해 주는지 적어 주세요.">'+esc(draft.summary)+'</textarea></label>'+
   '<button class="paperBtn">수첩에 기록</button></form>'+
   '<div class="log">'+(mine.map(r=>'<article><div class="stamp">'+KIND_NOTES[r.kind]+'　'+stamp(r.gameMinute)+'</div><div><h3>'+esc(r.summary)+'</h3><p>'+r.basisRefs.map(ref=>esc(live.refLabel(ref))).join('　/　')+'</p></div></article>').join('')||'<p class="tip">아직 남긴 연결·모순 기록이 없습니다.</p>')+'</div>'
 }
 function timeline(){
  const records=live.records
  if(records===null){content.innerHTML='<div class="tip">수첩 기록을 불러오는 중…</div>';return}
  const rows=live.timeline()
  content.innerHTML='<div class="log trace">'+(rows.map(r=>'<article><div class="stamp">'+stamp(r.gameMinute)+'</div><div><h3>'+esc(r.label)+'</h3><p>'+esc(r.summary)+'</p>'+(r.eventTime?'<small>사건 시각 · '+esc(r.eventTime)+'</small>':'')+'</div></article>').join('')||'<p class="tip">아직 기록이 없습니다.</p>')+'</div>'
 }
 function counts(){
  const s=live.state,turns=Object.values(s.interviews).flat().length
  return [evidenceList().length+'건',people().length+'명 · 면담 '+turns+'건',s.events.length+'건',live.records?live.records.filter(r=>r.kind in KIND_NOTES).length+'건':'',live.records?live.timeline().length+'건':'',live.relations?live.relations.length+'쌍':'']
 }
 function select(k,keep=false){
  observer?.disconnect();if(!keep)pair=-1;current=k
  Array.from(tabs.children).forEach((el,i)=>el.setAttribute('aria-current',String(i===k)))
  $('chapter').textContent=categories[k]
  if(!live.state)return
  $('count').textContent=counts()[k]
  content.className=''
  const scroll=content.scrollTop
  if(k===0){
   const list=evidenceList()
   content.innerHTML=list.length?'<div class="files">'+list.map(e=>'<button class="file" data-read="'+esc(e.id)+'"><article><span class="index">'+esc(e.id)+'</span><div class="face">'+print(e.id)+'<div><h3>'+esc(e.title)+'</h3><p>'+esc(firstFact(e.detail))+'</p></div></div></article></button>').join('')+'</div>':'<p class="tip">아직 확보한 증거가 없습니다.</p>'
  }else if(k===1){
   content.innerHTML='<div class="files portraits">'+RESIDENT_ORDER.map((_,i)=>'<button class="file" data-read="'+i+'"><article><span class="index">'+String(i+1).padStart(3,'0')+'</span><div class="face">'+portrait(i)+'<div><h3>'+esc(residentAt(i)?.name+' · '+residentAt(i)?.occupation)+'</h3><p>'+esc(lastWords(i))+'</p></div></div></article></button>').join('')+'</div>'
  }else if(k===2){
   content.innerHTML='<div class="log">'+live.state.events.toReversed().map(ev=>'<article><div class="stamp">'+stamp(ev.gameMinute)+'</div><div><h3>'+esc(EVENT_LABELS[ev.type]??'수사 기록')+'</h3><p>'+esc(ev.text)+'</p></div></article>').join('')+'</div>'
  }else if(k===3)notes()
  else if(k===4)timeline()
  else{content.className='wall';wall();if(pair>=0)content.querySelector('.cork').update()}
  content.scrollTop=keep?scroll:0
 }
 function back(){
  if(!detail.hidden){detail.hidden=true;book.querySelector('.binder').inert=false;lastFocus?.focus()}
  else if(pair>=0){pair=-1;content.querySelector('.cork').update();content.querySelector('.photo')?.focus({preventScroll:true})}
  else book.close()
 }
 categories.forEach((label,i)=>{
  const btn=document.createElement('button')
  btn.innerHTML='<i>0'+(i+1)+'</i>'+label;btn.onclick=()=>select(i);tabs.append(btn)
 })
 const extra=document.createElement('div')
 extra.className='casefile';extra.setAttribute('role','group');extra.setAttribute('aria-label','사건 서류')
 extra.innerHTML='<button type="button" data-act="brief">사건 개요</button><button type="button" data-act="new">새 조사</button>'
 tabs.after(extra)
 extra.onclick=e=>{
  const act=e.target.closest('button')?.dataset.act
  if(act==='brief')brief()
  if(act==='new')restart()
 }
 content.onclick=e=>{
  const btn=e.target.closest('button');if(!btn)return
  if(btn.hasAttribute('data-read'))read(current===1?+btn.dataset.read:btn.dataset.read)
  if(btn.dataset.kind){draft={...draft,kind:btn.dataset.kind};notes()}
  if(btn.hasAttribute('data-pair')){pair=+btn.dataset.pair;content.querySelector('.cork').update()}
  if(btn.hasAttribute('data-person')){
   const id=RESIDENT_ORDER[+btn.dataset.person],k=(live.relations??[]).findIndex(r=>r.between.includes(id))
   if(k>=0){pair=k;content.querySelector('.cork').update()}
  }
 }
 content.oninput=e=>{
  const form=e.target.form
  if(form?.id!=='noteForm')return
  draft={...draft,refs:[...form.querySelectorAll('[name=basis]:checked')].map(x=>x.value),summary:form.elements.summary.value}
 }
 content.onsubmit=async e=>{
  e.preventDefault()
  if(e.target.id!=='noteForm'||live.busy)return
  const need=live.recordKinds[draft.kind].min
  if(draft.refs.length<need){live.notice('근거를 더 골라 주세요',live.recordKinds[draft.kind].label+' 기록에는 근거가 '+need+'개 이상 필요합니다.');return}
  if(!draft.summary.trim()){e.target.elements.summary.focus();return}
  if(await live.saveRecord(draft))draft={kind:draft.kind,refs:[],summary:''}
  if(current===3)select(3,true)
 }
 detail.onclick=async e=>{
  const act=e.target.closest('button')?.dataset.act
  if(act==='keep')return back()
  if(act==='restart'){
   if(await live.restart()){back();book.close()}
   return
  }
  if(e.target===detail||e.target.closest('.dismiss'))back()
 }
 // 기록을 쓰는 중이면 입력을 지우지 않도록 다시 그리지 않는다(초안은 draft에 남아 있다).
 const refresh=()=>{if(book.open&&detail.hidden&&document.activeElement?.form?.id!=='noteForm')select(current,true)}
 document.addEventListener('live:state',refresh)
 document.addEventListener('live:records',refresh)
 $('shut').onclick=()=>book.close()
 book.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();if(!e.repeat)back()}}
 book.oncancel=e=>{e.preventDefault();back()}
 live.openBook=(k=0,then)=>{if(!live.state)return;surfaces();if(!book.open)book.showModal();select(k);tabs.children[k].focus();if(then==='brief')brief();if(then==='restart')restart()}
 $('tools').firstElementChild.onclick=()=>{live.openBook(0);live.loadRecords()}
})()

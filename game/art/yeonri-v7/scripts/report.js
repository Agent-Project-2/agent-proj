;(()=>{
 // 최종 수사 보고서. 주장·선택지는 서버(/api/deduction)에서 받고, 주장마다 근거를 골라 한 번만 제출한다.
 // 고르지 않은 주장은 제출하지 않으며(선택적 제출), 제출 전에 주장별 답과 근거를 한 번 더 보여 준다.
 // 제출 뒤에는 서버 판정(입증·입증 부족)과 엔딩, 주민들의 마지막 한마디를 같은 보고서 아래에 붙인다.
 const report=$('report'), form=$('reportForm'), fields=$('reportFields')
 const groups=[['범인',['culprit']],['범행 방법',['method']],['동기',['motive']],['피해자 신원과 20년 전 실종 사건',['victim','pastIncident']],['실제 한지우',['actualIdentity']],['태석의 자백',['protectionMotive']]]
 const verdictBox=document.createElement('section')
 verdictBox.id='verdict';verdictBox.hidden=true
 form.append(verdictBox)
 const confirmBar=document.createElement('div')
 confirmBar.className='confirmBar';confirmBar.hidden=true
 confirmBar.innerHTML='<div class="confirmText"><p role="alert"></p><div class="summary"></div></div><div class="confirmActions"><button type="button" data-act="review">더 검토하기</button><button type="button" data-act="send">제출 확정</button></div>'
 form.querySelector('.signoff').after(confirmBar)
 let choices=[],claims=[],built=false
 const draft={}
 function build(){
  const options=live.report?.options
  if(!options)return
  built=true
  fields.children[0].replaceChildren();fields.children[1].replaceChildren()
  choices=[];claims=[]
  const known=new Set(groups.flatMap(g=>g[1]))
  const all=[...groups.map(([h,ids])=>[h,ids.map(id=>options.find(c=>c.claimType===id)).filter(Boolean)]),...options.filter(c=>!known.has(c.claimType)).map(c=>[c.label,[c]])].filter(g=>g[1].length)
  const items=live.basisItems()
  all.forEach(([heading,list],i)=>{
   const group=document.createElement('section')
   group.innerHTML='<h2>'+(i+1)+'. '+esc(heading)+'</h2>'
   fields.children[i<3?0:1].append(group)
   for(const claim of list){
    const label=document.createElement('label'),select=document.createElement('select')
    label.textContent=claim.question
    select.name='value-'+claim.claimType
    select.add(new Option('선택하지 않음',''))
    claim.options.forEach(o=>select.add(new Option(o.label,o.id)))
    select.value=draft[claim.claimType]?.valueId??''
    choices.push(select);claims.push(claim)
    label.append(select);group.append(label)
    const refs=draft[claim.claimType]?.refs??[]
    const basis=document.createElement('details')
    basis.className='basis';basis.dataset.claim=claim.claimType;basis.open=refs.length>0
    basis.innerHTML='<summary>'+live.basisSummary(refs.length)+'</summary>'+(claim.basisHint?'<p class="hint">필요한 근거 · '+esc(claim.basisHint)+'</p>':'')+
     (items.length?items.map(it=>'<label><input type="checkbox" name="basis-'+esc(claim.claimType)+'" value="'+esc(it.key)+'"'+(refs.includes(it.key)?' checked':'')+'><span>'+esc(it.label)+'</span></label>').join(''):'<p class="hint">아직 확보한 근거가 없습니다.</p>')
    group.append(basis)
   }
  })
 }
 function read(){
  claims.forEach((claim,i)=>{
   draft[claim.claimType]={valueId:choices[i].value,refs:[...form.querySelectorAll('input[name="basis-'+claim.claimType+'"]:checked')].map(x=>x.value)}
   const summary=form.querySelector('details[data-claim="'+claim.claimType+'"] summary')
   if(summary)summary.textContent=live.basisSummary(draft[claim.claimType].refs.length)
  })
 }
 function sync(){
  const sent=!!live.report?.verdict,total=choices.length,n=choices.filter(s=>s.value).length
  choices.forEach(s=>{s.disabled=sent})
  form.querySelectorAll('.basis input').forEach(x=>x.disabled=sent)
  report.classList.toggle('sent',sent)
  $('ticks').innerHTML=choices.map(s=>s.value?'<i class="filled"></i>':'<i></i>').join('')
  $('progressLabel').textContent=!live.report?.options?'보고서 양식을 불러오는 중…':sent?'보고서 제출 완료':'작성 현황　'+n+' / '+total+(n<total?'　· 고르지 않은 주장은 제출하지 않습니다':'')
  $('fileReport').hidden=sent
  $('fileReport').disabled=!total||live.busy
  $('amend').hidden=true
  if(sent)confirmBar.hidden=true
  verdict()
 }
 // 서버 판정만 보인다. 입증 부족 주장의 정답은 알려 주지 않고 규칙상 확인할 수 있는 이유만 적는다.
 function verdict(){
  const r=live.report,v=r?.verdict
  verdictBox.hidden=!v
  if(!v)return
  const options=Object.fromEntries(r.options.map(c=>[c.claimType,c]))
  const labels=Object.fromEntries(r.options.map(c=>[c.claimType,c.label]))
  const rows=v.claims.map(c=>{
   const why=c.status==='proven'?['제출한 근거로 인정되었습니다.']:live.unprovenNotes(c,options[c.claimType],{...v,labels})
   return '<li class="claim-'+esc(c.status)+'"><strong>'+esc(labels[c.claimType]??c.claimType)+'</strong><span>'+esc(live.statusLabels[c.status])+'</span>'+
    '<small>'+(c.basisRefs.length?'근거 · '+c.basisRefs.map(ref=>esc(live.refLabel(ref))).join(', '):'근거 없음')+'</small><p>'+why.map(esc).join(' ')+'</p></li>'
  }).join('')||'<li>제출한 주장이 없습니다.</li>'
  const reactions=r.reactions
  let lines
  if(!reactions||reactions.phase==='loading')lines='<p role="status">주민들이 마지막으로 남길 말을 고르는 중…</p>'
  else if(reactions.phase==='failed')lines='<p role="alert">마지막 대사를 불러오지 못했습니다. 판정 결과는 그대로 남아 있습니다.</p><button type="button" data-act="reactions">다시 불러오기</button>'
  else lines=reactions.items.map(item=>{
   const i=RESIDENT_ORDER.indexOf(item.npcId),npc=residentAt(i)
   return npc?'<article><div class="polaroid"><img src="'+esc(portraitImage(i).src)+'" alt="" width="128" height="128">'+esc(npc.name)+'</div><div><b>'+esc(npc.name)+(item.status==='fallback'?'　<small>기본 대사</small>':'')+'</b><p>'+esc(item.text)+'</p></div></article>':''
  }).join('')||'<p>이번 조사에서 면담한 주민이 없어 남긴 말이 없습니다.</p>'
  verdictBox.innerHTML='<div class="verdictHead"><small>판정　·　'+esc(live.endingLabels[v.ending]??v.ending)+' 엔딩　·　'+(v.caseSolved?'사건 해결':'사건 미해결')+'</small><h2>'+esc(r.ending?.title??'')+'</h2></div><p class="endingText">'+esc(r.ending?.text??'')+'</p>'+
   '<h3>주장별 판정</h3><ul class="claimResults">'+rows+'</ul><h3>주민들의 마지막 한마디</h3><div class="lastWords">'+lines+'</div>'+
   '<div class="verdictActions"><button type="button" data-act="notes">수첩 다시 보기</button><button type="button" data-act="restart">새 조사</button></div>'
 }
 form.onchange=()=>{read();sync();confirmBar.hidden=true}
 form.onsubmit=e=>{
  e.preventDefault()
  if(live.report?.verdict||live.busy)return
  read();sync()
  const count=live.deductionClaims(draft).length
  confirmBar.querySelector('p').textContent='주장 '+count+'개를 제출합니다. 제출한 뒤에는 수정하거나 다시 제출할 수 없습니다. 이대로 제출할까요?'
  confirmBar.querySelector('.summary').innerHTML=live.reportSummary(draft)
  confirmBar.hidden=false
  confirmBar.querySelector('[data-act=send]').focus()
 }
 form.onclick=async e=>{
  const act=e.target.closest('button')?.dataset.act
  if(!act)return
  if(act==='review'){confirmBar.hidden=true;choices[0]?.focus()}
  if(act==='send'){
   confirmBar.hidden=true
   const sent=live.deductionClaims(draft)
   await live.submitReport(sent)
   sync();if(live.report?.verdict)verdictBox.scrollIntoView({block:'start',behavior:'smooth'})
  }
  if(act==='reactions')live.loadReactions()
  if(act==='notes'){report.close();live.openBook(0)}
  if(act==='restart'){report.close();live.openBook(0,'restart')}
 }
 $('amend').onclick=()=>{}
 $('exitReport').onclick=()=>report.close()
 report.onkeydown=e=>e.stopPropagation()
 document.addEventListener('live:report',()=>{if(!built||!report.open)build();sync()})
 document.addEventListener('live:state',()=>{if(report.open&&!live.report?.verdict){read();build();sync()}})
 document.addEventListener('live:records',()=>{if(report.open&&!live.report?.verdict){read();build();sync()}})
 $('tools').lastElementChild.onclick=()=>{
  if(!live.state)return
  if(!report.style.getPropertyValue('--fibers')){
   const c=document.createElement('canvas');c.width=c.height=320
   const ctx=c.getContext('2d')
   for(let i=0;i<82000;i++){
    ctx.fillStyle=i%2?'#62361516':'#fffce623'
    ctx.fillRect(Math.random()*320,Math.random()*320,Math.random()*2.3,1)
   }
   report.style.setProperty('--fibers','url('+c.toDataURL()+')')
  }
  build();sync();report.showModal();report.scrollTop=0
  live.loadRecords();live.loadReport()
 }
 live.resetReport=()=>{for(const k of Object.keys(draft))delete draft[k];built=false;choices=[];claims=[];fields.children[0].replaceChildren();fields.children[1].replaceChildren();sync()}
})()

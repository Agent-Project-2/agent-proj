;(()=>{
 const panel=$('interview'), log=$('mLog'), message=$('mMessage'), proof=$('mProof')
 const topics=['질문','설득','약속','증거 제시']
 const prompts=['질문을 입력하세요','설득할 내용을 입력하세요','약속할 내용을 입력하세요']
 const follow=['시계를 보진 못했지만, 단골손님이 막 저녁 신문을 접던 참이었어요.','접수대 옆 벽시계가 일곱 번 울렸던 건 기억합니다.','라디오를 건네고 나서야 가게 불을 껐지요.','문을 잠그기 전에 방문 대장을 한 번 더 확인했어요.']
 const extra=['수화기 너머로 누가 급하게 문을 닫는 소리도 들렸어요.','사실 당직 일지에 시간을 적은 건 다음 날 아침이었어요.','그날은 평소보다 일찍 셔터를 내렸어요. 비가 왔거든요.','뒷문 열쇠를 빌려 간 사람이 한 명 더 있었어요.']
 const records=people.map((_,i)=>topics.map((_,j)=>({
  draft:'',id:'',rows:j?[]:[['그날 저녁, 무슨 일이 있었나요?'],[speech[i].slice(1,-1),true],['정확히 몇 시쯤이었는지 기억나세요?'],[follow[i],true]]
 })))
 let person=0, mode=0
 const current=()=>records[person][mode]
 function tabs(group,labels,change){
  labels.forEach((label,i)=>{
   const b=document.createElement('button')
   b.textContent=label
   b.onclick=()=>{change(i);render()}
   group.append(b)
  })
 }
 tabs($('mTopics'),topics,i=>mode=i)
 tabs($('mPeople'),people.map((_,i)=>'주민 '+letters[i]),i=>person=i)
 proof.add(new Option('확보 증거 선택',''))
 evidence.forEach((item,i)=>{if(item[2]!=="E14")proof.add(new Option(item[1],i))})
 proof.onchange=()=>current().id=proof.value
 message.oninput=()=>{current().draft=message.value;message.setCustomValidity('')}
 const journals=records.map(entry=>[0,2].map(j=>[0,entry[0].rows[j][0],entry[0].rows[j+1][0],null]))
 fillTranscript=(sheet,i)=>{
  const layout=document.createElement('div'),entries=document.createElement('div')
  layout.className='transcript';entries.className='chronicle';entries.tabIndex=0
  sheet.querySelector('p').remove()
  const frame=sheet.querySelector('.polaroid'),canvas=document.createElement('canvas')
  canvas.width=canvas.height=96;photo(i,canvas);frame.replaceChildren(canvas,letters[i])
  const transcript=document.createElement('div'),filters=document.createElement('div')
  transcript.className='transcriptBody';filters.className='transcriptTabs'
  filters.setAttribute('role','group');filters.setAttribute('aria-label','면담 기록 유형')
  entries.setAttribute('aria-label','주민 '+letters[i]+' 면담 기록')
  const empty=document.createElement('p');empty.textContent='아직 이 유형의 면담 기록이 없습니다.';empty.hidden=true
  tabs(filters,['전체',...topics],n=>{
   Array.from(filters.children).forEach((btn,j)=>active(btn,n===j))
   const rows=Array.from(entries.children)
   rows.forEach((row,j)=>row.hidden=!!n&&journals[i][j][0]!==n-1)
   empty.hidden=rows.some(row=>!row.hidden)
   entries.scrollTop=entries.scrollHeight
  })
  active(filters.firstChild,true)
  transcript.append(filters,entries,empty)
  layout.append(frame,transcript);sheet.append(layout)
  journals[i].forEach(([type,txt,reply,id],j)=>{
   const section=document.createElement('article'),heading=document.createElement('b')
   heading.textContent=String(j+1).padStart(2,'0')+'　'+topics[type]
   section.append(heading)
   if(id!=null){
    const img=new Image;img.width=1600;img.height=640;img.src=caseImages[id];img.alt=evidence[id][1];section.append(img)
   }
   for(const value of ['수사관　'+(id==null?'':'「'+evidence[id][1]+'」 ')+txt,'주민 '+letters[i]+'　'+reply]){
    const p=document.createElement('p');p.textContent=value;section.append(p)
   }
   entries.append(section)
  })
  requestAnimationFrame(()=>{entries.scrollTop=entries.scrollHeight})
 }
 function line([txt,npc,id],animate=false,delay=0){
  const row=document.createElement('div'), label=document.createElement('b')
  row.className=npc?'reply':'ask'
  label.textContent=npc?'주민 '+letters[person]:'수사관'
  row.append(label)
  if(id!=null){
   const card=document.createElement('div'), img=new Image
   card.className='mCard';img.src=caseImages[id];img.alt=evidence[id][1]
   card.append(img,document.createTextNode(img.alt));row.append(card)
  }
  const body=document.createElement('span')
  row.append(body);log.append(row)
  if(animate===true)return typeLine(body,txt,delay,log)
  body.textContent=txt
 }
 function history(animate=false){
  log.replaceChildren()
  if(mode)line([['','제가 아는 건 이미 다 말씀드렸는데요.','어떤 자료를 보여 주실 수 있나요?','확인할 게 있다면 보여 주세요.'][mode],true])
  const rows=current().rows
  rows.slice(0,animate?-2:rows.length).forEach(r=>line(r))
  if(animate){
   const delay=line(rows.at(-2),true)
   line(rows.at(-1),true,delay+190)
  }
  log.scrollTop=log.scrollHeight
 }
 function render(){
  for(const [group,index] of [[$('mTopics'),mode],[$('mPeople'),person]])
   Array.from(group.children).forEach((b,i)=>active(b,i===index))
  message.hidden=message.disabled=mode===3
  proof.hidden=proof.disabled=mode<2
  message.value=current().draft;message.setCustomValidity('')
  message.placeholder=prompts[mode]||'';message.setAttribute('aria-label',topics[mode]+' 내용')
  proof.value=current().id
  $('mSubmit').textContent=mode===3?'제시':'전송'
  $('mCaption').textContent='주민 '+letters[person]+'  ·  '+people[person]
  $('mQuote').textContent=speech[person]
  photo(person);history()
 }
 $('mSend').onsubmit=e=>{
  e.preventDefault()
  const rec=current(),id=mode>=2?proof.value:null,txt=mode===3?'':message.value.trim()
  if(!txt&&mode!==3){message.setCustomValidity('내용을 입력하세요.');message.reportValidity();return}
  const name=evidence[id]?.[1]
  const reply=[
   /시간|몇 시|언제/.test(txt)?follow[person]:[extra[person],speech[person].slice(1,-1),follow[person]][(rec.rows.length/2+1)%3],
   '그렇게 말씀하시니… '+extra[person],
   '그럼 다음에 「'+name+'」도 꼭 보여 주세요. 저도 그날 일을 더 떠올려 볼게요.',
   '「'+name+'」… 이걸 보니 생각나는 게 있네요. '+extra[person]
  ][mode]
  rec.rows.push([txt,false,id],[reply,true])
  rec.draft=message.value='';rec.id=proof.value=''
  journals[person].push([mode,txt,reply,id])
  history(true);(mode===3?proof:message).focus()
 }
 $('mLeft').onwheel=e=>{
  if(!log.contains(e.target)&&e.target!==proof){e.preventDefault();log.scrollTop+=e.deltaY*(e.deltaMode?16:1)}
 }
 panel.onkeydown=e=>e.stopPropagation()
 $('mClose').onclick=()=>panel.close()
 panel.onclick=e=>{if(e.target===panel)panel.close()}
 $('meet').onclick=()=>{
  surfaces();panel.style.setProperty('--grain',book.style.getPropertyValue('--grain'))
  panel.showModal();render()
 }
 @@resident.js@@
})()

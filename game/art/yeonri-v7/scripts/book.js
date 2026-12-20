;(()=>{
 const book=$('book'), content=$('entries'), detail=$('inspectFile'), tabs=$('sections')
 const categories=['확보 증거','면담 기록','활동 기록','연결-모순','타임라인','인물 관계']
 const facts=[
 '오후 7시 통화 내역과 상대방의 진술을 기록한 회신철이다.',
 '당시 실종 신고와 초동 수사 경위를 정리한 사건철이다.',
 '사망자의 신분 서류를 대조한 뒤 받은 조회 결과다.',
 '실종 당일 진료소의 업무 기록에 관한 회신이다.',
 '기존 감식 결과를 재검토한 뒤 도착한 추가 회신이다.',
 '해원이 어린 시절의 일을 법정에서 진술한 기록이다.',
 '열람 승인을 받은 윤미정의 편지 사본이다.',
 '보호기관이 공개 범위를 제한해 보내온 조회 결과다.',
 '의료원 접수대에서 열람한 당직자 근무 일지다.',
 '접수대 위 벽시계다. 일지의 기록 시각과 대조할 수 있다.',
 '다방을 찾은 손님들의 이름을 적어 둔 수첩이다.',
 '다방 출입구와 좌석이 한눈에 보이는 카운터다.',
 '시장 라디오 수리점 앞에서 확인한 태석의 자백서다.',
 '자료관 입구 게시판에 붙은 실종자 수색 전단이다.',
 'E02 · 현장 조사에서 확보한 초동 사망 조사 기록이다. 발견 시각과 현장 상황이 항목별로 적혀 있다.',
 'E03 · 책상 아래에 떨어진 이선우의 출입증이다. 유류품 조사표에 기재된 이름과 대조할 수 있다.',
 'E06 · 사망자의 신분 서류와 대조 회신이다. 공식 조회로 자료관에서도 같은 기록을 확인할 수 있다.',
 'E10 · 윤해원에게 온 협박 편지가 들어 있다. 출입증과 유류품 조사표(E03)를 먼저 확인한다.',
 'E11 · 휴대용 녹음기와 공식 녹취다. 초동 사망 조사 기록(E02)을 확인한 뒤 녹취와 대조한다.',
 'E13 · 한여진이 20년 동안 간직한 편지 묶음이다. 여진이 직접 건넬 때만 받을 수 있다.',
 'E14 · 강태석에게서만 받을 수 있는 강문식의 편지다. 다른 주민에게 보여 줄 수 없다.',
 'E16 · 이선우가 어린 시절 가지고 놀던 물건이다. 이것만으로 같은 사람임을 증명할 수는 없다.'
 ]
 inspectFacts=facts
 const people=['다방 주인','의료원 직원','수리점 주인','자료관 직원'],letters='ABCD',colors=['#51463e','#384343','#674a3d','#494639']
 const speech=['“해가 질 무렵, 의료원에서 전화가 왔어요. 수첩을 펼쳐 둔 채로 받았죠.”','“일곱 시가 조금 지나서야 접수대를 비웠습니다. 그 전에는 계속 혼자였어요.”','“가게 문을 닫을 때쯤 의료원 직원이 라디오를 찾으러 왔습니다.”','“자료관에 마지막으로 온 사람은 수리점 주인이었어요. 그 뒤로는 아무도 없었죠.”']
 const links=[
 ['통화 시각의 모순','A는 해 질 무렵 전화를 받았다고 했다. B가 적은 발신 시각은 오후 7시다. 같은 통화였을까?'],
 ['엇갈린 알리바이','B는 7시까지 접수대에 있었다고 했다. C는 6시 반에 B에게 라디오를 돌려줬다고 진술했다.'],
 ['마지막 방문자','D는 문을 닫기 직전 C가 들렀다고 기억한다. C가 수리점에서 자료관까지 걸린 시간을 확인해야 한다.'],
 ['수첩에 없는 이름','D는 자료관을 나와 다방에 들렀다고 했다. A의 손님 수첩에는 그날 D의 이름이 없다.']]
 const logs=[
 [[1,'09:10','시장 현장 조사','라디오 수리점 앞에서 수사 서류를 확인했다.'],[1,'11:25','다방 주인 면담','통화 당시의 상황을 묻고 손님 수첩을 살펴봤다.'],[1,'15:40','의료원 방문','접수대에서 근무 일지 열람을 마쳤다.'],[2,'10:20','자료관 기록 조회','실종 사건철과 전화 회신철을 대조했다.'],[2,'16:30','진술 대조','의료원에서 전화한 시각을 다시 확인하기로 했다.']],
 [[1,'17:45','자료관 폐관 직전','자료관 직원은 수리점 주인이 마지막 방문자였다고 진술했다.'],[1,'18:10','다방의 전화','다방 주인이 기억하는 의료원 전화 시각이다.'],[1,'18:30','라디오 인계','수리점 주인의 진술에 따르면 의료원 직원이 라디오를 찾아갔다.'],[1,'19:00','통화 기록','전화 회신철에 발신 기록이 남았다.'],[2,'08:40','실종 신고 접수','사건철 첫 장에 실종 신고가 접수된 시각이 적혀 있다.']]]
 let current=0,pair=-1,observer,lastFocus,texture=false
 const next=i=>(i+1)%4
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
 function portrait(i){
  const hair=['M5 29V10H7V6H10V3H21V5H25V9H27V29H22V14H19V11H16V9H14V12H9V29Z','M7 14V5H10V3H21V5H25V14H22V9H18V8H13V10H9V14Z','M7 19V9H25V19H22V12H10V19ZM4 10V8H8V4H22V6H25V9H27V11H4Z','M6 22V8H9V5H12V2H20V4H23V7H26V22H22V11H18V9H14V11H10V22Z']
  return '<div class="polaroid"><svg viewBox="0 0 32 36" aria-hidden="true"><path fill="'+colors[i]+'" d="M0 0h32v36H0z"/><path fill="#261d19" d="M1 36v-5h3v-2h5v-2h14v2h5v2h3v5z"/><path fill="#b08a65" d="M9 8h14v13h-2v3h-2v4l-3 4-3-4v-4h-2v-3H9Z"/><path fill="#e0bf91" d="M10 10h6v8h-1v2h2v4h-4v-2h-2v-3h-1Z"/><path fill="#241b16" d="'+hair[i]+'M11 15h3v2h-3zm7 0h3v2h-3zm-4 6h4v1h-4Z"/><path fill="#e6d3b5" d="M8 28l4-2 4 6 4-6 4 2-5 7-3-3-3 3Z"/>'+(i===1||i===3?'<path fill="none" stroke="#38281b" style="stroke:#38281b;stroke-width:1" d="M10 14h5v4h-5zM17 14h5v4h-5zm-2 1h2"/>':'')+'</svg>'+letters[i]+'</div>'
 }
 const print=i=>'<div class="print" style="background-image:url('+caseImages[i]+')"></div>'
 function read(i){
  lastFocus=document.activeElement
  detail.innerHTML='<div class="sheet"><button class="dismiss" aria-label="상세 닫기">×</button><small>CASE 01　 /　'+categories[current]+'　'+String(i+1).padStart(3,'0')+'</small><h2>'+(current?letters[i]+' · '+people[i]:evidence[i][1])+'</h2>'+(current?portrait(i):print(i))+'<p>'+(current?speech[i]:facts[i])+'</p></div>'
  if(current)fillTranscript(detail.firstElementChild,i)
  detail.hidden=false
  book.querySelector('.binder').inert=true
  detail.querySelector('button').focus()
 }
 function wall(){
  content.innerHTML='<div class="tip">사진이나 붉은 실을 눌러 두 사람의 진술을 대조하세요.</div><div class="cork"></div>'
  const board=content.lastChild
  const nodes=[[22,13,-8],[73,10,7],[80,59,-5],[33,63,6]]
  board.innerHTML=nodes.map((n,i)=>'<button class="photo" data-pair="'+i+'" style="--a:'+n[2]+'deg;--c:'+colors[i]+'" aria-label="인물 '+letters[i]+'"><span></span>'+letters[i]+'</button><button class="strand" data-pair="'+i+'" aria-label="'+letters[i]+'와 '+letters[next(i)]+' 연결"></button>').join('')+'<div class="note" hidden></div>'
  const pics=board.querySelectorAll('.photo'),lines=board.querySelectorAll('.strand')
  function place(){
   const w=board.clientWidth,h=board.clientHeight
   const points=nodes.map(([x,y],i)=>{
    const pick=pair>=0&&(pair===i||next(pair)===i)
    if(pick){x=pair===i?27:73;y=10}
    let p=pics[i]
    p.style.left=x+'%';p.style.top=y+'%'
    p.classList.toggle('chosen',pick)
    p.disabled=pair>=0
    return [x*w/100,y*h/100]
   })
   lines.forEach((l,i)=>{
    let [x,y]=points[i],[a,b]=points[next(i)]
    Object.assign(l.style,{left:x+'px',top:y+'px',width:Math.hypot(a-x,b-y)+'px',transform:'rotate('+Math.atan2(b-y,a-x)+'rad)'})
    l.classList.toggle('on',pair===i)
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
    note.innerHTML='<strong>'+letters[pair]+' — '+letters[next(pair)]+'　'+links[pair][0]+'</strong><p>'+links[pair][1]+'</p><button>보드로 돌아가기 ↩</button>'
    note.querySelector('button').onclick=back
    note.querySelector('button').focus({preventScroll:true})
   }
  }
 }
 function select(k){
  observer?.disconnect();pair=-1;current=k
  Array.from(tabs.children).forEach((el,i)=>el.setAttribute('aria-current',String(i===k)))
  $('chapter').textContent=categories[k]
  $('count').textContent=[facts.length+'건','4명','5건','4명 · 연결 4건','5건','4쌍'][k]
  content.className=''
  if(k<2){
   content.innerHTML='<div class="files '+(k?'portraits':'')+'">'+(k?people:facts).map((_,i)=>'<button class="file" data-read="'+i+'"><article><span class="index">'+String(i+1).padStart(3,'0')+'</span><div class="face">'+(k?portrait(i):print(i))+'<div><h3>'+(k?letters[i]+' · '+people[i]:evidence[i][1])+'</h3><p>'+(k?speech[i]:facts[i])+'</p></div></div></article></button>').join('')+'</div>'
  }else if(k===3){content.className='wall';wall()}
  else if(k===5){
   content.innerHTML='<div class="log">'+links.map(([title,txt],i)=>'<button class="links" data-pair="'+i+'">'+portrait(i)+portrait(next(i))+'<div><h3>'+letters[i]+' — '+letters[next(i)]+'　'+title+'</h3><p>'+txt+'</p></div></button>').join('')+'</div>'
  }else{
   content.innerHTML='<div class="log '+(k===4?'trace':'')+'">'+logs[k===2?0:1].map(([d,t,title,txt])=>'<article><div class="stamp">'+d+'일차　'+t+'</div><div><h3>'+title+'</h3><p>'+txt+'</p></div></article>').join('')+'</div>'
  }
  content.scrollTop=0
 }
 function back(){
  if(!detail.hidden){detail.hidden=true;book.querySelector('.binder').inert=false;lastFocus?.focus()}
  else if(pair>=0){let i=pair;pair=-1;content.querySelector('.cork').update();content.querySelectorAll('.photo')[i].focus({preventScroll:true})}
  else book.close()
 }
 categories.forEach((label,i)=>{
  const btn=document.createElement('button')
  btn.innerHTML='<i>0'+(i+1)+'</i>'+label;btn.onclick=()=>select(i);tabs.append(btn)
 })
 content.onclick=e=>{
  const btn=e.target.closest('button');if(!btn)return
  if(btn.hasAttribute('data-read'))read(+btn.dataset.read)
  if(btn.hasAttribute('data-pair')){
   if(current!==3){select(3);void content.offsetWidth}
   pair=+btn.dataset.pair;content.querySelector('.cork').update()
  }
 }
 detail.onclick=e=>{if(e.target===detail||e.target.closest('.dismiss'))back()}
 $('shut').onclick=()=>book.close()
 book.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();if(!e.repeat)back()}}
 book.oncancel=e=>{e.preventDefault();back()}
 $('tools').firstElementChild.onclick=()=>{surfaces();book.showModal();select(0);tabs.firstChild.focus()}
})()

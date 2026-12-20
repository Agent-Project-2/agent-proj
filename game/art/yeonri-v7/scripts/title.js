;(()=>{
 // 시작 화면. 첫 화면에서 "조사 시작"을 눌러야 마을 화면으로 넘어간다. 조사 서버 연결은 뒤에서 미리 시작하고,
 // 도착 안내는 시작 화면을 닫은 뒤에 보인다(live.entered). 시작 버튼 클릭은 배경음 재생의 첫 사용자 동작이 된다.
 const title=$('title'),begin=$('begin'),status=$('titleStatus')
 let enter
 live.entered=new Promise(resolve=>enter=resolve)
 // 수첩과 같은 종이 결을 만든다(book.js의 질감과 같은 방식).
 let seed=31
 const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
 const tile=document.createElement('canvas');tile.width=tile.height=384
 const ctx=tile.getContext('2d')
 for(let i=0;i<99000;i++){
  ctx.fillStyle=(rand()<.49?'rgba(18,8,1,':'rgba(255,229,178,')+rand()*.18+')'
  ctx.fillRect(rand()*384,rand()*384,1,1)
 }
 title.style.setProperty('--grain','url('+tile.toDataURL()+')')
 function update(){
  if(live.state){
   $('titleCase').textContent=live.state.caseTitle||$('titleCase').textContent
   const fresh=live.state.events.length<=1&&live.state.stateVersion<=1
   status.textContent=fresh?'조사 준비 완료':'이전 조사 기록이 있습니다 · 이어서 조사합니다'
   begin.textContent=fresh?'조사 시작':'조사 이어하기'
  }
 }
 document.addEventListener('live:state',update)
 title.addEventListener('cancel',e=>e.preventDefault())
 title.onkeydown=e=>{if(e.key!=='Tab'&&e.key!=='Enter'&&e.key!==' ')e.stopPropagation()}
 begin.onclick=()=>{
  title.classList.add('leaving')
  setTimeout(()=>{title.close();title.classList.remove('leaving');enter()},420)
 }
 title.showModal()
 begin.focus()
})()

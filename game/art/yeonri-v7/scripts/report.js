;(()=>{
 const report=$('report'), form=$('reportForm'), fields=$('reportFields')
 const questions=[
  ['범인',['박윤재의 마지막 낙상을 일으킨 사람은 누구인가?','강태석','한여진','윤해원','이선우']],
  ['범행 방법',['사망에 이른 경위는 무엇인가?','밀침에 의한 낙상','둔기에 의한 가격','목을 조름','스스로 낙상함']],
  ['동기',['범인은 왜 그렇게 행동했는가?','협박 자료 공개를 막으려 함','금품에 의한 우발적 범죄','오래된 개인적 다툼','사적 원한에 의한 보복 살인']],
  ['피해자 신원과 20년 전 실종 사건',['구 마을 사무소에서 숨진 사람은 누구인가?','한지우','박윤재'],['스무 해 전 한지우에게 무슨 일이 있었는가?','실종 당일 살해되었다','살아서 보호 인계되었다','스스로 마을을 떠났다']],
  ['실제 한지우',['지금 한지우는 누구인가?','사망자 박윤재','강태석','이선우','마을 밖의 사람']],
  ['태석의 자백',['강태석은 왜 자백했는가?','실제로 범행했기 때문','이선우를 보호하려고','윤해원을 보호하려고','누군가의 강요로']]
 ]
 const choices=[]
 questions.forEach(([heading,...items],i)=>{
  const group=document.createElement('section')
  group.innerHTML='<h2>'+(i+1)+'. '+heading+'</h2>'
  fields.children[i<3?0:1].append(group)
  for(const [question,...options] of items){
   const label=document.createElement('label'),select=document.createElement('select')
   label.textContent=question
   select.required=true
   select.name='answer'+choices.length
   select.add(new Option('선택하세요',''))
   options.forEach(s=>select.add(new Option(s,s)))
   choices.push(select)
   label.append(select);group.append(label)
  }
 })
 let sent=false,check=false
 function sync(){
  const n=choices.filter(s=>s.value).length
  choices.forEach(s=>{
   s.disabled=sent
   s.setAttribute('aria-invalid',String(check&&!s.value))
  })
  report.classList.toggle('sent',sent)
  $('ticks').innerHTML=choices.map(s=>s.value?'<i class="filled"></i>':'<i></i>').join('')
  $('progressLabel').textContent=sent?'보고서 제출 완료':check&&n<7?'미선택 문항 '+(7-n)+'개를 확인하세요.':'작성 현황　'+n+' / 7'
  $('fileReport').hidden=sent
  $('amend').hidden=!sent
 }
 form.onchange=sync
 form.onsubmit=e=>{
  e.preventDefault()
  if(sent)return
  const first=choices.find(s=>!s.value)
  check=true;sent=!first;sync()
  if(first){first.focus();first.scrollIntoView({block:'center'})}
  else $('amend').focus()
 }
 $('amend').onclick=()=>{sent=check=false;sync();choices[0].focus()}
 $('exitReport').onclick=()=>report.close()
 report.onkeydown=e=>e.stopPropagation()
 $('tools').lastElementChild.onclick=()=>{
  if(!report.style.getPropertyValue('--fibers')){
   const c=document.createElement('canvas');c.width=c.height=320
   const ctx=c.getContext('2d')
   for(let i=0;i<82000;i++){
    ctx.fillStyle=i%2?'#62361516':'#fffce623'
    ctx.fillRect(Math.random()*320,Math.random()*320,Math.random()*2.3,1)
   }
   report.style.setProperty('--fibers','url('+c.toDataURL()+')')
  }
  sync();report.showModal();report.scrollTop=0
 }
})()

// 실제 게임 데이터 연결. v7 장면 번호·조사 위치 번호를 서버의 장소·조사 대상·증거·주민 ID와 잇는다.
// 서버 상태와 요청은 /src/yeonri/live.js(모듈)가 live 객체에 채운다. 이 파일은 v7 화면 쪽에서 쓰는 표와 도우미만 둔다.
// info.js의 evidence 배열 순서(조사 좌표·상세 이미지 번호)는 그대로 두고, 아래 표로 서버 ID와 따로 대응한다.
const PLACE_OF_SCENE=['clinic','clinic','clinic','archive','archive','cafe','cafe','square','office','office']
const ENTRY_SCENE={clinic:0,archive:3,cafe:5,square:7,office:8}
const PLACE_LABELS={clinic:'연리의료원',archive:'마을기록관',cafe:'연리다방',square:'연리시장',office:'구 마을 사무소'}
// evidence[i] 조사 위치 → 서버 조사 대상 ID. 19~21번은 주민이 건네는 자료라 조사 위치가 없다.
const PIN_OBJECTS=['call','old-file','death-inquiry','clinic-copy','forensic-reply','trial-statement','letter-copy','protection-inquiry','duty','clock','guestbook','counter','dispatch','poster','scene-report','pass','id-papers','envelope','tape']
// 증거 ID → 상세 이미지(caseImages) 번호
const EVIDENCE_PLATES={E01:12,E02:14,E03:15,E04:0,E05:8,E06:2,E07:1,E08:6,E09:7,E10:17,E11:18,E12:4,E13:19,E14:20,E15:5,E16:21}
// v7 면담·수첩의 주민 순서(A~D). 초상화는 기존 화면의 주민 초상화를 쓴다.
const RESIDENT_ORDER=['haewon','seonwoo','taeseok','yeojin']
const PORTRAIT_ROOT='/assets/case-01/characters/portraits/'
const INTENTS=['question','persuade','promise','present_evidence']
const live={state:null,records:null,relations:null,report:null,busy:false}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c])
const plateOf=id=>caseImages[EVIDENCE_PLATES[id]]||''
const residentAt=i=>live.state?.residents.find(n=>n.id===RESIDENT_ORDER[i])
const dayClock=m=>{const d=((m%1440)+1440)%1440;return String(Math.floor(d/60)).padStart(2,'0')+':'+String(d%60).padStart(2,'0')}
const stamp=m=>(Math.floor(m/1440)+1)+'일차　'+dayClock(m)
const portraits={}
function portraitImage(i){
 const npc=residentAt(i),id=npc?.portrait||RESIDENT_ORDER[i]
 if(!portraits[id]){portraits[id]=new Image();portraits[id].src=PORTRAIT_ROOT+id+'.png'}
 return portraits[id]
}
// 조사 위치 i가 지금 서버에서 열려 있는 조사 대상인지. 조사관이 있는 장소의 대상만 서버가 알려 준다.
function pinOpen(i){
 const s=live.state,place=PLACE_OF_SCENE[evidence[i]?.[0]]
 if(!s||!place||place!==s.locationId)return false
 return !!s.places.find(p=>p.id===place)?.objects.some(o=>o.id===PIN_OBJECTS[i])
}
let sceneReady=false
function currentScene(){return +$('hud').dataset.scene}
// 서버의 조사관 위치와 보고 있는 장면의 장소를 맞춘다. 같은 장소 안의 실내·외부 전환은 그대로 둔다.
function syncScene(){
 if(!sceneReady||!live.state)return
 if(PLACE_OF_SCENE[currentScene()]!==live.state.locationId)roomButtons[ENTRY_SCENE[live.state.locationId]].click()
 else locate()
}
// 같은 장소의 외부·실내를 잇는 출입 버튼. 시장과 의료원 골목은 출입구가 없어 버튼을 숨긴다.
function syncDoor(r){
 const to={0:1,1:0,3:4,4:3,5:6,6:5,8:9,9:8}[r],door=$('door')
 door.hidden=to===undefined
 if(to===undefined){delete door.dataset.to;return}
 const label={0:'연리의료원',3:'마을기록관',5:'연리다방',8:'구 마을 사무소'}[r]?.concat(' 들어가기')??'밖으로 나가기'
 door.querySelector('span').textContent=label
 door.setAttribute('aria-label',label)
 door.dataset.to=to
}
// 장면 전환. 다른 장소면 먼저 서버에 이동을 요청하고, 승인되면 장면을 바꾼다.
async function goScene(i){
 if(live.state&&PLACE_OF_SCENE[i]!==live.state.locationId&&!(await live.travel(PLACE_OF_SCENE[i])))return false
 roomButtons[i].click()
 return true
}
function hudClock(){
 const time=document.querySelector('#hud time')
 if(live.state)time.textContent='19XX년 X월 X일　'+dayClock(live.state.gameMinute)
}
function hudMission(){
 if(live.goal)document.querySelector('#hud .mission span').textContent='수사 목표 : '+live.goal().title
}
document.addEventListener('live:state',()=>{hudClock();hudMission();syncScene()})
document.addEventListener('live:records',hudMission)

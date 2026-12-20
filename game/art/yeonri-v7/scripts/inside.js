function phone(x,y,z){
 at(x,y,z,.154,()=>{
 box(0,.041,0,.302,.081,.232,bamboo)
 prism(cream,P(-.113,.142,.06),P(.113,.142,.06),P(.148,.061,-.116),P(-.148,.061,-.116),P(-.112,.145,.104),P(.112,.145,.104),P(.142,.053,.11),P(-.142,.053,.11))
 rod([0,.103,-.025],[0,.118,-.033],.078,oak,.075,18)
 seq(10,i=>{let a=T*i/10;oval(.055*sin(a),.124+.022*cos(a),-.035+.05*cos(a),.012,.007,.009,cream,6,3)})
 for(let s of sides){
 cyl(.144*s,.143,.038,.052,.071,cream,.037)
 rod([.149*s,.17,.043],[.082*s,.201,.043],.035,peach)
 }
 rod([-.1,.201,.043],[.1,.201,.043],.028,cream)
 sag([-.147,.15,.042],[-.224,.021,.108],.09,bean,1.11)
 },1.442)
}
function streetWindow(x,y,w,h,n,shop){
 box(x,y,-.066,w+.15,h+.15,.16,walnut)
 for(let j=0;j<n;j++){
  const u=x-w/2+w*(j+.5)/n
  box(u,y,-.159,w/n-.028,h,.041,pick(shop?[navy,indigo,glass,'566879']:['71838f',glass,'9ba3a1']))
  box(u,y+.188*h,-.191,w/n,.045,.034,cedar)
  if(!shop)box(u,y-.24*h,-.191,w/n,.036,.026,oak)
  if(shop&&j%2===1)box(u,y-.362*h,-.194,.148,.16,.026,latte)
 }
 for(let t of sides)board(x,y+t*h*.512,-.174,w+.213,.071,.157,t===1?cedar:wood)
}
function opposite(z,setback,w,h,wall,shop){
 at(-setback,0,z,-PI/2,()=>{
  box(0,h/2,1.57,w,h,3.14,wall)
  board(0,.169,-.055,w,.329,.113,steel)
  for(let t of sides)board(t*(w/2-.118),h/2,-.064,.143,h,.168,cedar)
  let side=shop?-1:1
  const dx=side*(w/2-.949)
  board(dx,1.006,-.079,1.247,2.012,.106,oak)
  for(let t of sides){
   board(dx+t*.29,.99,-.14,.565,1.872,.034,shop?walnut:sienna)
   box(dx+t*.29,1.417,-.17,.465,.926,.027,glass)
   box(dx+t*.29,1.411,-.195,.041,.936,.021,cedar)
   box(dx+t*.29,1.384,-.197,.461,.045,.024,cedar)
   disk(dx+t*.076,.92,-.191,.038,.056,bamboo,6)
  }
  box(dx,.073,-.26,1.54,.146,.552,tin)
  streetWindow(-side*.764,1.34,w-2.467,shop?1.232:1.014,shop?5:4,shop)
  board(0,h-.133,-.12,w,.193,.253,bean)
  if(shop){
   const x=-side*.764,ww=w-2.152
   seq(8,i=>{
    let a=x+ww*(i/8-.5),b=a+ww/8,c=i%2?'96544a':'d0a080'
    q(c,[a,2.18,-.1],[b,2.18,-.1],[b,1.976,-.642],[a,1.976,-.642])
    box((a+b)/2,1.897,-.641,b-a,.158,.029,c)
   })
   board(x,.506,-.242,ww-.17,.502,.312,oak)
   board(x,.766,-.271,ww,.074,.401,wood)
   for(let j=0;j<5;j++)board(x+ww*(j-2)/6,.536,-.405,.04,.444,.044,cedar)
  }
  const e=w/2-.28
  rod([e,.026,-.21],[e,h,-.21],.038,iron,.036,6)
  roofTiles(0,h,-.452,w+.196,.752,1.931,Math.ceil(w/.33))
  for(let t of sides)q(slate,[t*w/2,h,0],[t*w/2,h+.763,1.463],[t*w/2,h,3.12])
 })
}
function bottle(x,y,z,k=1,i=0){
 at(x,y,z,0,()=>{
 let c=[bean,'a25927','673524',teal,glass][abs(i)%5]
 loft(c,[[0,0,0,.065],[0,.149,0,.067],[0,.18,0,.036],[0,.22,0,.035]],8)
 cyl(0,.086,0,.069,.071,i%3?chalk:white,.069,8)
 box(0,.088,-.069,.058,.015,.005,i%2?claret:teal)
 cyl(0,.23,0,.043,.038,i%2?iron:oak)
 box(-.03,.154,-.055,.013,.028,.012,white)
 },k)
}
function papers(x,y,z,k=1){
 at(x,y,z,rand(-.15,.12),()=>{
 box(0,.013,0,.353,.026,.252,pick([cedar,teal,latte]))
 box(0,.038,0,.34,.027,.24,linen)
 box(0,.061,0,.355,.016,.248,pick([honey,latte,wood]))
 box(-.027,.063,-.127,.165,.038,.009,cream)
 },k)
}
function ledger(x,y,z,reverse=false){
 at(x,y,z,-.14+(reverse?PI:0),()=>{
 box(0,.017,0,.626,.025,.381,bean)
 for(let s of sides){
 let p=(a,b,t=0)=>[s*a,.046+t+.039*sin(PI*a/.36),b]
 for(let j=0;j<6;j++){
 let a=j*.05,b=a+.05
 q(white,p(a,.182),p(b,.182),p(b,-.182),p(a,-.182))
 q(putty,p(a,-.182),p(b,-.182),[s*b,.025,-.182],[s*a,.025,-.182])
 if(j&&j<5)seq(6,i=>{let v=i*.047-.128;q(tin,p(a,v,.002),p(b,v,.002),p(b,v+.009,.002),p(a,v+.009,.002))})
 }}
 rod([.07,.092,-.157],[.224,.091,.073],.012,navy)
 },1.187)
}
function reception(){
 at(-1.681,0,5.11,-.164,()=>{
 board(0,.492,0,2.337,.942,.744,bean)
 seq(17,i=>plank((i-8)*.135,.508,-.377,.132,.846,.061,pick([oak,mahogany,'a9613d','a66042']),true))
 for(let s of sides){
 board(1.139*s,.496,-.413,.073,.852,.066,wood)
 board(0,.494+s*.409,-.431,2.347,.092,.068,cedar)
 }
 board(0,.076,0,2.384,.117,.928,walnut)
 board(0,.983,0,2.499,.094,.968,wood)
 board(0,1.034,0,2.514,.029,.98,honey)
 board(0,.722,-.445,.653,.299,.035,bean)
 sign(0,.722,-.468,.618,.254,2,cream)
refine(()=>{
 phone(.842,1.052,-.169)
},()=>{rotary(.842,1.052,-.169,1.442)})
 box(.144,1.142,.012,.511,.18,.055,cedar)
refine(()=>{
 at(.144,1.174,-.12,0,()=>tilt(-.53,()=>ledger(0,0,0,true)))
},()=>{at(.144,1.174,-.12,-.14,()=>tilt(.53,()=>openVolume(false)))})
 pin(8,.144,1.245,-.16,.75,.31,true)
 box(.062,1.093,-.37,.043,.012,.195,claret)
 box(.062,1.045,-.496,.043,.085,.013,claret)
 box(.144,1.084,-.493,.644,.052,.019,teal)
refine(()=>{
 cyl(-.389,1.149,-.182,.081,.197,steel)
 cyl(-.389,1.244,-.182,.087,.016,tin)
 for(let j=0;j<5;j++)rod([-.392,1.173,-.182],[-.387+.041*(j-2),rand(1.342,1.436),-.18+rand(-.036,.032)],.012,pick([red,navy,brass]))
},()=>{pencilPot()})
 for(let s of sides)board(-.856+s*.268,1.314,0,.033,.527,.426,cedar)
 seq(4,j=>{
 board(-.856,1.079+j*.163,0,.561,.041,.438,oak)
 if(j<3)papers(-.867,1.1+j*.163,-.048,1.22)
 })
 box(-.86,1.329,.209,.535,.517,.028,walnut)
 })
 chair(-1.4,5.786,.17)
}
function chair(x,z,a){
 at(x,0,z,a,()=>{
 for(let s of sides){
 for(let t of sides)board(s*.232,.234,t*.217,.051,.458,.05,oak)
 board(s*.232,.179,0,.04,.047,.432,wood)
 board(s*.231,.748,.218,.054,.635,.066,oak)
 }
 board(0,.456,0,.542,.058,.544,wood)
 board(0,1.032,.224,.518,.117,.071,wood)
 for(let i=-1;i<=1;i++)board(.11*i,.74,.228,.031,.542,.045,oak)
 board(0,.558,.217,.501,.053,.051,mahogany)
 })
}
function doctor(){
 at(1.26,0,5.027,-.217,()=>{
 table(0,0,0,1.718,.807,.864)
 for(let s of sides){
 board(s*.432,.655,-.35,.819,.199,.116,bean)
 board(s*.432,.656,-.42,.771,.166,.052,oak)
 disk(s*.432,.661,-.466,.038,.049,brass,9)
 }
 // Mercury column, pressure cuff, rubber bulb and hose
 box(-.492,.841,.136,.332,.064,.426,iron)
 box(-.492,1.145,.288,.222,.682,.054,black)
 box(-.492,1.161,.255,.166,.605,.021,steel)
 box(-.492,1.161,.24,.055,.581,.022,black)
 box(-.492,1.101,.219,.019,.431,.025,brass)
 seq(10,i=>box(-.538,.928+.054*i,.226,.044,.016,.021,cream))
 cyl(-.492,1.504,.28,.031,.036,brass)
 box(-.496,.923,.03,.249,.13,.182,navy)
 path([[-.442,.892,0],[-.282,.83,-.114],[-.226,.83,-.307],[-.463,.83,-.337]],.015,black)
 oval(-.521,.849,-.326,.096,.039,.048,iron)
 bottle(.269,.811,.06,1.42,1);bottle(.478,.811,-.038,1.079,4)
 for(let j=0;j<3;j++)papers(.497,.813+j*.074,.247,1.072)
 // Stethoscope, with a Y in steel and a dark rubber loop
 let pts=[]
 for(let j=0;j<20;j++)pts.push([.143+.163*cos(j*.198),.833,-.202+.129*sin(j*.198)])
 path(pts,.016,black)
 for(let s of sides)path([pts[19],[-.086,.845,-.203+s*.079],[-.144,.858,-.21+s*.057]],.014,tin)
 cyl(.323,.837,-.215,.064,.043,tin)
 })
 chair(1.418,4.153,PI-.403)
}
function drugCase(x,z){
 at(x,0,z,0,()=>{
 box(0,1.174,.18,1.498,2.337,.133,navy)
 for(let s of sides){
 box(s*.742,1.158,-.027,.072,2.315,.531,enamel)
 box(s*.357,.443,-.219,.693,.771,.098,putty)
 box(s*.362,.443,-.274,.59,.664,.021,enamel)
 rod([s*.086,.421,-.31],[s*.086,.614,-.31],.019,walnut)
 }
 for(let y of [.073,.852,1.246,1.752,2.289])box(0,y,-.026,1.558,.067,.542,enamel)
 for(let j=-1;j<=1;j++)box(.718*j,1.568,-.268,.054,1.46,.074,putty)
 for(let j=0;j<4;j++)for(let i=0;i<3;i++)box((j-1.5)*.334,.933+i*.099,-.059,.304,.086,.328,i%2?putty:white)
 for(let j=0;j<2;j++)for(let i=0;i<8;i++){
 let u=(i-3.5)*.163+(i<4?-.047:.047)
 bottle(u,1.281+j*.506,-.105,rand(1.09,1.47),j?i%3:i+2)
 }
 for(let s of sides){
 box(s*.072,1.627,-.323,.03,.142,.054,iron)
 cyl(s*.414,2.431,0,.167,.224,steel)
 cyl(s*.414,2.558,0,.178,.045,tin)
 cyl(s*.414,2.602,0,.043,.045,iron)
 }
 })
}
function infirmary(){
 at(.155,0,7.803,0,()=>{
 for(let s of sides)for(let t of sides){
 cyl(s*.439,.361,t*.91,.025,.719,tin)
 cyl(s*.439,.053,t*.91,.043,.097,iron)
 }
 box(0,.629,0,1.029,.117,2.116,glass)
 box(0,.737,0,1.065,.134,2.125,linen)
 box(0,.673,-1.064,1.076,.18,.023,enamel)
 for(let i=0;i<11;i++){
 let x=i*.097-.533
 q(i%3?linen:putty,[x,.759,-1.079],[x+.097,.759,-1.079],[x+.097,.563+.029*sin(i),-1.097],[x,.563+.029*sin(i-1),-1.097])
 }
 oval(0,.838,.694,.411,.094,.291,white,10,5)
 box(0,.814,-.267,1.077,.038,.627,'d4d6c9')
 box(0,.84,.046,1.078,.029,.076,white)
 })
 at(-.977,0,6.958,.192,()=>{
 for(let s of sides){
 cyl(s*.576,1.078,0,.023,2.031,tin)
 rod([s*.576,.106,-.226],[s*.576,.106,.207],.027,steel)
 for(let t of sides)disk(s*.576,.054,.184*t,.049,.039,iron)
 }
 rod([-.58,2.086,0],[.58,2.086,0],.028,tin)
 seq(10,i=>ring((i-4.5)*.113,2.032,0,.049,.012,latte,9,1.482))
 linenMesh(60,32,19,(u,v)=>[(u-.5)*(1.067+.041*v),1.987-1.737*v+.019*sin(30*u),-.047*cos(T*(4.72*u+.14*sin(7.6*u)*sin(PI*v)))])
 })
 drugCase(2.117,8.777)
 at(1.085,0,8.203,0,()=>{
 for(let s of sides)cyl(s*.274,.496,0,.018,.948,tin)
 box(0,.297,0,.548,.031,.363,tin)
 cyl(0,.897,0,.179,.151,white,.319,14)
 cyl(0,.98,0,.336,.035,tin)
 cyl(0,1.002,0,.302,.012,glass)
 silverpot(-.041,.314,0,1.48)
 box(.221,.741,-.133,.164,.287,.044,linen)
 })
}
function wallPlaque(x,y,z,w,h,id){
 board(x,y,z,w+.065,h+.06,.061,walnut)
 sign(x,y,z-.036,w,h,id,linen)
}
function clinicClock(x,y,z){
 disk(x,y,z,.238,.103,walnut,28)
 disk(x,y,z-.059,.213,.035,latte,28)
 special(1,()=>disk(x,y,z-.083,.195,.019,cream,28))
 seq(12,i=>{
 let a=T*i/12
 rod([x+.179*sin(a),y+.179*cos(a),z-.099],[x+.147*sin(a),y+.147*cos(a),z-.099],.009,iron)
 })
 rod([x,y,z-.113],[x-.084,y+.065,z-.113],.016,black)
 rod([x,y,z-.113],[x+.119,y+.086,z-.113],.013,black)
 disk(x,y,z-.121,.019,.023,claret)
 refine(()=>{},()=>{
  for(let i=1;i<=12;i++){
   let a=i*T/12
   at(x+.123*sin(a),y+.123*cos(a),z-.105,0,()=>tilt(PI/2,()=>printed(14+i,0,0,0,i<10?.017:.04,bean)))
  }
  for(let i=0;i<60;i++){
   let a=i*T/60
   if(i%5)rod([x+.184*sin(a),y+.184*cos(a),z-.097],[x+.173*sin(a),y+.173*cos(a),z-.097],.0018,bean)
  }
  for(let r of [.197,.207,.228]){
   let path=[]
   for(let j=0;j<=80;j++)path.push([x+sin(j*T/80)*r,y+cos(j*T/80)*r,z-(r>.22?.055:.089)])
   arcLine(path,.003,r>.22?oak:brass)
  }
  disk(x,y,z-.135,.01,.006,brass,16)
  for(let j=0;j<5;j++)box(x+(j-2)*.008,y+.073,z-.102,.005,.008,.002,cedar)
 })
}
function tube(x,y,z){
 lampPoints.push(...P(x,y,z))
 special(21,()=>{
 for(let t of sides)cyl(x+t*.572,(2.956+y)/2,z,.014,2.956-y,steel)
 box(x,y+.104,z,1.588,.071,.202,iron)
 box(x,y+.076,z,1.619,.037,.216,tin)
 for(let s of sides)box(x+s*.767,y+.015,z,.086,.11,.142,latte)
 })
 special(6,()=>rod([x-.739,y,z],[x+.739,y,z],.038,white,.038,10))
}
const clinicParts={}
function inside(){
 seed=197604
 const shellStart=head/11
 box(0,3.08,5,7.6,.16,12,'c4ae91')
 box(0,-.084,5.319,7.06,.161,11.26,'938371')
 for(let i=-6;i<=6;i++)for(let j=0;j<18;j++){
 let x=i*.579,z=j*.589
 const tile=(y,c)=>q(c,[x-.283,y,z-.288],[x+.283,y,z-.288],[x+.283,y,z+.288],[x-.283,y,z+.288])
 tile(0,pick(['b7a08d','ad9885','b09c89','baa590']))
 tile(2.983,pick([putty,'d7c4a5','e0c9a5']))
 }
 box(3.412,1.5,5.02,.188,3.044,10.66,plaster)
 box(3.302,.544,5.02,.096,1.087,10.66,sage)
 const shellEnd=head/11
 at(-3.32,0,0,-PI/2,()=>{
 function band(l,r,b=0,t=3){
 box((l+r)/2,(b+t)/2,0,r-l,t-b,.142,plaster)
 if(!b)box((l+r)/2,min(t,1.1)/2,-.064,r-l,min(t,1.1),.037,sage)
 }
 band(-.84,1.65);band(1.65,3.38,2.44);band(3.38,3.62);band(3.62,6,.0,.88);band(3.62,6,2.62)
 band(6,7.134);band(7.134,9.079,0,1.11);band(7.134,9.079,2.552);band(9.079,10.4)
 at(2.515,0,-.041,0,()=>entry(1.73,false))
 for(let [u,w,y,h] of [[4.81,2.38,1.75,1.74],[8.108,1.95,1.832,1.443]]){
 panes(u,y,-.077,w,h)
 curtains(u,-.191,w,y+h/2-.012,h-.022)
 }
 board(6.572,2.926,0,6.6,.092,.234,cedar)
 board(6.572,.102,-.082,6.6,.179,.069,walnut)
 bench(4.724,0,-.469,2.457,true)
 })
 const wall=(l,r,z,t=3)=>{
 box((l+r)/2,t/2,z,r-l,t,.179,plaster)
 box((l+r)/2,.556,z-.095,r-l,1.112,.046,sage)
 board((l+r)/2,.084,z-.124,r-l,.156,.059,walnut)
 board((l+r)/2,1.11,z-.123,r-l,.041,.047,'788474')
 }
 const left=-1.078,right=2.864,center=(left+right)/2,width=right-left
 const plasterStart=head/11
 wall(-3.33,left,6.267);const plasterEnd=head/11;wall(right,3.45,6.267)
 box(center,2.743,6.267,width+.037,.58,.205,plaster)
 for(let x of [left,right])board(x,1.245,6.232,.128,2.517,.268,walnut)
 board(center,2.458,6.232,width+.166,.126,.281,cedar)
 board(center,2.397,6.162,width-.077,.037,.156,wood)
 board(0,2.945,6.149,6.7,.083,.096,cedar)
 wallPlaque(.717,2.707,6.086,1.24,.329,1)
 const clockStart=head/11
 clinicClock(-1.844,2.565,6.049)
 clinicParts[9]=[clockStart,head/11,plasterStart,clockStart,shellStart,shellEnd]
 pin(9,-1.844,2.565,5.928,.48,.48,true)
 wall(-3.41,-.994,9.596);wall(1.192,3.424,9.596)
 wall(-.994,1.192,9.596,1.153)
 box(.099,2.808,9.596,2.186,.413,.171,plaster)
 panes(.099,1.874,9.472,2.186,1.456)
 curtains(.099,9.298,2.112,2.591,1.434)
 tube(-1.421,2.637,4.427)
 globe(.558,2.116,7.197,3,.726)
 globe(-.919,2.241,4.734,3,.711)
 const deskStart=head/11
 reception();clinicParts[8]=[deskStart,head/11,plasterStart,clockStart,shellStart,shellEnd];doctor();infirmary()
}
function beyond(){
 box(-9.663,-.091,13.54,12.86,.166,39.66,'c2ad93')
 opposite(3.139,8.911,5.023,2.762,plaster,false)
 opposite(8.107,8.666,4.739,2.59,putty,false)
 opposite(13.129,9.158,5.265,2.49,'e4c39e',false)
 opposite(18.372,8.754,5.147,2.73,plaster,false)
 tree(-6.34,-.15,3.856,1.275);tree(-6.753,0,8.855,1.07)
 tree(1.076,-.26,13.617,1.046)
 special(3,()=>hill(0,86,17,42,['647d89','687898','698791']))
}
let scenes=[]
function model(fn,far){
 lampPoints=[]
 let start=head/11;fn();let near=head/11-start
 far();scenes.push({start,near,count:head/11-start,lamps:new Float32Array(lampPoints)})
}

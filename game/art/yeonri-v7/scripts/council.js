@@council-items.js@@
// Local desk and records counter under the village office rafters.
function counter(x,z,w){
 at(x,0,z,0,()=>{
  board(0,.78,0,w,.084,.91,oak)
  board(0,.728,0,w+.014,.036,.94,walnut)
  board(0,.395,-.377,w-.08,.65,.057,cedar)
  for(let i=0;i<w/.145;i++)board(-w/2+.08+i*.145,.395,-.409,.133,.592,.023,i%3?warmOak:oak)
  for(let s of sides)for(let t of sides)board(s*(w/2-.071),.36,t*.375,.096,.72,.09,walnut)
  board(0,.087,-.42,w,.087,.05,walnut)
 })
}
function council(){
 seed=19781024
 at(0,0,0,-.302,()=>{
  box(0,-.08,3,9,.15,8,walnut)
  for(let i=0;i<38;i++)for(let j=0;j<4;j++)board(-4.4+i*.24,0,-.37+2.36*j+i%2*.7,.236,.02,2.35,pick([warmOak,wood,oak,honey]))
  box(0,3.12,3,9,.19,8,putty)
  for(let z=1;z<7;z+=1.65)board(0,2.975,z,8.8,.14,.15,cedar)
  function wall(w){
   box(0,1.5,0,w,3,.12,plaster)
   box(0,.55,-.09,w,1.1,.07,doorPaint)
   for(let y of [.10,1.105,2.86])board(0,y,-.144,w,.104,.11,walnut)
   for(let j=-3;j<=3;j++)board(j*1.37,1.48,-.125,.058,2.96,.057,cedar)
  }
  at(0,0,6.22,0,()=>wall(8.85))
  for(let s of sides)at(s*4.35,0,3.15,s*PI/2,()=>{wall(7);streetWindow(0,1.87,-.01+3.35,1.43,6,false)})
  greenDoor(-3.28,.017,6.02,1.41,false)
  wallPlaque(-3.28,2.74,5.87,1.24,.24,5)
  survey(-1.38,1.91,5.96)
  mapChest(-1.44,5.53)
  stacks(3.17,5.66,1.71,0,true)
  drawerUnit(2,5.54)
  // framed national flag and calendar
  at(.71,2.16,5.97,0,()=>{
   board(0,0,0,1.27,.872,.078,walnut)
   box(0,0,-.047,1.19,.794,.024,white)
   disk(0,0,-.068,.203,.013,navy,40)
   for(let j=0;j<40;j++){
    let x=(j-19.5)*.01,t=sqrt(.04-x*x),b=-.63*x+.07*sin(20*x)
    b=max(-t,min(t,b));if(t>b)box(x,(t+b)/2,-.078,.011,t-b,.003,red)
   }
   for(let s of sides)for(let t of sides)for(let k=-1;k<=1;k++){
    let a=.398*s+.041*k*s,b=.253*t+.025*k*t
    let gap=(s<0&&t>0)?false:(s>0&&t<0)?true:(s>0?k!==0:k===0)
    for(let h of sides)rod([a+h*.054,b-s*t*h*.085,-.072],[a+(gap?.008:0)*h,b-(gap?.013:0)*s*t*h,-.072],.014,black,.014,4)
   }
  })
  box(1.87,1.93,5.96,.5,.82,.03,linen);box(1.87,2.29,5.935,.502,.11,.015,red)
  for(let j=0;j<5;j++)for(let i=0;i<7;i++)box(1.69+i*.06,2.08-j*.11,5.931,.03,.052,.01,i?iron:red)
  counter(.63,4.76,2.15);chair(.37,5.28,PI);typewriter(.32,.822,4.65);binders(1.26,.822,4.86,.53,7,teal)
  counter(-.58,2.92,2.98)
  phone(-1.54,.822,2.91)
  officeItems()
  chair(-.7,3.77,PI);chair(2.32,5.02,-1.1)
  stacks(-3.87,4.33,1.67,-PI/2)
  // iron stove with a kettle and wall flue
  at(2.63,0,3.82,0,()=>{
   box(0,.028,0,1.16,.04,1.05,steel)
   cyl(0,.46,0,.338,.78,iron,.298,20)
   for(let y of [.12,.57,.85])cyl(0,y,0,.358,.047,black,.358,22)
   box(0,.34,-.32,.29,.259,.04,black)
   for(let j=0;j<5;j++)box(-.1+j*.05,.32,-.345,.02,.148,.015,clay)
   cyl(.21,1.71,.1,.083,1.82,iron)
   rod([.21,2.61,.1],[1.78,2.73,.1],.084,iron)
   for(let y of [1,1.87,2.59])cyl(.21,y,.1,.095,.055,black)
   oval(-.088,.98,0,.179,.135,.165,brass);cyl(-.09,1.095,0,.12,.026,honey)
   rod([-.2,.97,0],[-.36,1.106,0],.063,brass,.038)
   for(let s of sides)rod([-.09+s*.135,1.04,0],[-.09+s*.08,1.24,0],.018,black)
   rod([-.17,1.24,0],[-.01,1.24,0],.018,black)
  })
  tube(.04,2.71,4.24);globe(-2.34,2.37,3.99,3,.68);globe(1.69,2.41,2.67,3,.69)
 })
}
model(council,()=>{})
// A separate photo table is only rendered by the offline evidence exporter.
function exhibit(){
 board(0,.74,4,8,.13,3,walnut)
 for(let i=0;i<3;i++)at((i-1)*2,.81,4,.08,()=>{
  pin(19+i,0,.063,0,.55,.42)
  if(i===2){
   // hand-painted wooden spinning top, string and glass marbles
   cyl(0,.036,0,.008,.072,steel,.024)
   cyl(0,.108,0,.025,.119,honey,.119,32)
   for(let j=0;j<6;j++)cyl(0,.174+j*.012,0,.119,.012,[red,claret,cream,teal,navy,oak][j],.119,32)
   cyl(0,.213,0,.085,.014,honey,.084,32);cyl(0,.223,0,.031,.01,red)
   for(let j=0;j<4;j++)ringY(.22,.009+j*.011,-.058,.086,.006,linen)
   for(let j=0;j<3;j++){oval(-.186-j*.04,.043,.101-j*.089,.043,.043,.043,[teal,red,glass][j],16,10);oval(-.199-j*.04,.081,.1-j*.089,.009,.006,.009,white)}
  }else{
   for(let j=0;j<(i?1:15);j++)at(0,.01*j,0,rand(-.116,.116),()=>{
    box(0,.005,0,.39,.009,.236,j%2?chalk:linen)
    q(white,[-.195,.011,.118],[.195,.011,.118],[0,.011,-.035])
    for(let s of sides)rod([s*.195,.012,.118],[0,.012,-.035],.002,oak)
    if(i){cyl(0,.014,-.029,.029,.007,claret,.029,24);ringY(0,.019,-.029,.021,.002,red)}
   })
   if(!i){box(0,.158,0,.013,.006,.267,cedar);box(0,.162,0,.423,.006,.013,cedar);for(let s of sides){ringY(s*.032,.169,0,.031,.005,cedar);box(s*.204,.08,0,.009,.16,.013,cedar)}}
  }
  globe(0,2.23,0,3,.6)
 })
}
model(exhibit,()=>{})

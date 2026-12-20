function interiorWindow(u,w,door=false){
 at(u,0,0,0,()=>{
 let lower=door?.753:.948
 if(!door){
 box(0,lower/2,0,w,lower,.124,oak)
 seq(12,i=>board(w*((i+.5)/12-.5),.432,-.082,w/12-.007,.843,.085,pick([sienna,wood,oak])))
 board(0,.91,-.069,w,.088,.32,wood)
 }else{
 for(let s of sides){
 board(s*w*.25,.378,0,w*.477,.759,.103,'925c50')
 for(let i=-2;i<3;i++)board(s*w*.25+i*w*.085,.382,-.062,w*.08,.633,.04,'9c6a5d')
 board(s*.039,1.285,-.022,.079,2.552,.152,'9c6351')
 disk(s*.087,1.116,-.13,.034,.069,brass)
 rod([s*.087,1.122,-.154],[s*.087,1.432,-.154],.022,bean)
 }}
 for(let s of sides)board(s*w/2,1.47,-.036,.154,2.938,.22,walnut)
 for(let y of [lower,2.311,2.656])board(0,y,-.034,w,.082,.137,walnut)
 for(let i=-1;i<=1;i++)board(w*i/4,(2.312+lower)/2,0,.045,2.312-lower,.079,oak)
 for(let i=0;i<2;i++)board(0,lower+(i+1)*(2.315-lower)/3,0,w,.037,.062,oak)
 box(0,2.822,0,w,.338,.152,plaster)
 seq(8,i=>{
 let x=w*((i+.5)/8-.5),y=2.488
 box(x,y,0,w/8-.021,.258,.042,pick([leaf,teal,willow]))
 q(i%2?peach:tile,[x-w/16,y,-.026],[x,y+.133,-.026],[x+w/16,y,-.026],[x,y-.133,-.026])
 })
 if(!door)curtains(0,-.111,w-.12,2.227,1.293)
 })
}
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
 },1.35)
}
function bar(){
 // Rounded, vertically panelled counter
 const barRing=(y,r)=>{let points=[[.363-r,y,7.414]]
 for(let j=0;j<=10;j++)points.push([.363-r*cos(j*PI/20),y,5.698-r*sin(j*PI/20)])
 points.push([3.919,y,5.698-r]);return points}
 function layer(y,t,r,c){
 let a=barRing(y,r),b=barRing(t,r)
 for(let i=1;i<a.length;i++)q(c,a[i-1],a[i],b[i],b[i-1])
 for(let j=1;j<b.length-1;j++)q(c,b[0],b[j],b[j+1])
 }
 layer(.016,.159,.336,bean);layer(.14,1.021,.319,latte)
 seq(23,i=>board(.443+i*.158,.599,5.37,.151,.873,.046,pick([chalk,latte,bamboo,'dfab73'])))
 layer(1.009,1.112,.378,'e9b692')
 board(2.061,1.033,5.304,3.453,.016,.021,cream)
refine(()=>{
 phone(.957,1.118,5.596)
},()=>{rotary(.957,1.118,5.596,1.35)})
 board(1.656,1.232,5.622,.487,.222,.326,bean)
 board(1.656,1.354,5.622,.463,.052,.299,walnut)
 box(1.656,1.269,5.447,.049,.068,.024,brass)
 for(let s of sides)box(1.656+s*.17,1.242,5.448,.021,.208,.024,oak)
 refine(()=>{},()=>{
 for(let j=0;j<23;j++){
  let x=.443+j*.158
  for(let y of [.233,.968])disk(x,y,5.344,.007,.007,cedar)
  box(x-.064,.61,5.344,.006,.754,.003,honey)
 }
 for(let s of [-1,1])for(let t of [-1,1])disk(1.656+s*.17,1.242+t*.077,5.43,.009,.008,brass)
 box(1.656,1.238,5.431,.091,.016,.016,brass)
 })
 vase(2.103,1.114,5.559,1.313,brass)
}
function cabinet(){
 board(1.161,.406,8.928,4.55,.807,.613,walnut)
 board(1.161,.848,8.911,4.711,.084,.711,oak)
 for(let i=0;i<9;i++){
 let x=-.812+i*.49
 board(x,.43,8.603,.462,.692,.055,pick([wood,oak,cedar]))
 disk(x+.151,.496,8.552,.022,.037,brass)
 }
 board(.36,1.452,9.091,2.792,.051,.406,wood)
 radio(-.54,1.482,8.991,.947,.053)
 // Turntable with its lid up and a row of records
 board(-.479,.953,8.918,.737,.113,.475,cedar)
 cyl(-.541,1.019,8.905,.194,.032,black,.194,18)
 cyl(-.541,1.039,8.905,.053,.014,red)
 box(-.479,1.22,9.127,.733,.426,.037,oak)
 box(-.479,1.222,9.099,.653,.352,.017,bean)
 rod([-.198,1.089,9.014],[-.433,1.066,8.811],.011,tin)
 for(let j=0;j<9;j++){
 let u=.175+j*.065
 box(u,1.117,8.961-j*.036,.446,.453,.033,pick([teal,red,honey,cream]))
 disk(u,1.117,8.941-j*.036,.144,.015,j%2?claret:iron)
 disk(u,1.117,8.928-j*.036,.042,.014,brass)
 }
 box(.648,2.124,9.324,.939,1.033,.093,cedar)
 sign(.648,2.124,9.268,.883,.964,2,peach)
 // Recessed arched cabinet
 at(2.206,0,9.079,0,()=>{
 box(0,1.807,.206,1.843,2.215,.194,bean)
 for(let s of sides)board(.875*s,1.85,-.003,.16,2.264,.602,latte)
 for(let i=0;i<18;i++){
 let a=i*PI/18,b=(i+1)*PI/18
 q(honey,[.801*cos(a),2.122+.62*sin(a),-.322],[.801*cos(b),2.122+.62*sin(b),-.322],[.801*cos(b),2.969,-.322],[.801*cos(a),2.969,-.322])
 }
 for(let j=0;j<4;j++){
 let y=.941+j*.368
 board(0,y,-.03,1.651,.041,.553,cedar)
 for(let i=-3;i<=3;i++){
 if(j==0||j==3&&i%2==0)silverpot(i*.221,y+.022,-.156,rand(.73,1.089))
 else cup(i*.221,y+.022,-.188,.925,pick([tin,white,cream]))
 }}
 })
 plant(3.204,1.997,8.712,1.307)
}
function television(){
 at(-2.681,0,8.723,-.211,()=>{
 board(0,.468,0,.891,.902,.512,oak)
 board(0,.922,0,.926,.061,.604,wood)
 box(0,1.226,0,.831,.554,.439,cedar)
 box(0,1.233,-.228,.774,.512,.071,iron)
 box(-.064,1.229,-.271,.583,.453,.045,black)
 box(-.064,1.229,-.296,.542,.416,.021,glass)
 for(let y of [1.164,1.351])disk(.301,y,-.286,.048,.031,latte,9)
 plant(-.066,1.506,.033,.809,null,teal)
 })
}
function inside(){
 // Oak floor and tongue-and-groove ceiling
 box(0,-.059,4.717,7.16,.1,10.52,bean)
 for(let i=-14;i<15;i++){
 for(let j=0;j<6;j++)board(i*.247,-.027,j*1.922+(i%2)*.66,.243,.054,1.917,pick([oak,wood,sienna,cedar,'945838']))
 board(i*.247,3.006,4.722,.244,.083,9.663,pick([wood,oak,honey,'c08352']))
 }
 box(.203,1.514,9.439,7.162,3.057,.177,plaster)
 box(3.476,1.492,4.624,.186,3.051,9.552,latte)
 seq(33,i=>board(-3.155+i*.203,.427,9.315,.196,.852,.114,pick([oak,wood,sienna])))
 board(0,.887,9.276,6.769,.085,.14,wood)
 for(let x of [-3.162,-1.275,1.304,3.192])board(x,1.498,9.212,.159,2.996,.18,cedar)
 for(let x of [-3.153,-.807,1.767])board(x,2.863,4.7,.191,.201,9.447,walnut)
 for(let z of [1.114,3.104,5.572,6.298,9.196])board(0,2.803,z,6.79,.177,.157,walnut)
 board(-.807,1.423,5.572,.292,2.854,.287,walnut)
 board(-.807,.081,5.572,.347,.162,.353,bean)
 board(-.807,2.635,5.572,.336,.164,.331,cedar)
 at(-3.247,0,0,-PI/2,()=>{
 interiorWindow(1.98,2.152,true)
 interiorWindow(4.387,2.64)
 interiorWindow(7.779,2.931)
 box(6.009,1.496,0,.626,3,.117,plaster)
 picture(6.009,1.687,-.096,.466,.69)
 box(.398,1.499,0,1.03,3,.162,oak)
 plant(4.062,.957,-.125,.746,null,white);plant(4.713,.956,-.091,.685,null,tin)
 })
 for(let i=0;i<3;i++){
 let z=3.333+i*2.124
 if(i)booth(-2.167,z-.679,1.531,PI);else at(-2.465,0,2.35,-.04,()=>booth(0,0,1.296,PI),.821)
 booth(-2.125,z+.683,1.531,0)
 teaTable(-2.156,z,1.481,.749)
 silverpot(-2.34,.788,z+.036,1.071)
 cup(-1.796,.788,z-.134,1.021)
 if(!i)vase(-2.134,.788,z+.147,.974)
 else cup(-1.881,.788,z+.106)
 lantern(-1.608,2.351,z+.206,2.948,.85)
 }
 picture(-1.834,1.724,9.263,.896,.711)
 television();cabinet();bar()
 cafeGuests()
 guestBook()
}
// Opposite side of the street. Each house has its own setback and roofline.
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
function beyond(){
 box(-9.663,-.091,13.54,12.86,.166,39.66,'c2ad93')
 // Upper floors beyond the tiled row
 for(let i=0;i<8;i++){
  let h=4.26+(i%3)*.46
  at(-14.44,0,2.31+i*5.45,-PI/2,()=>{
   box(0,h/2,1.413,5.377,h,2.85,pick([latte,'cda585','d2c9b4']))
   board(0,h,-.097,5.431,.13,.386,slate)
   for(let j=-1;j<=1;j++)streetWindow(1.633*j,h-.831,1.103,.953,3,false)
  })
 }
 opposite(1.98,8.911,4.51,2.742,latte,true)
 opposite(6.507,8.666,4.339,2.29,plaster,false)
 opposite(11.529,9.158,5.265,2.49,'e4c39e',true)
 opposite(16.352,8.721,4.019,2.363,'d5b090',false)
 opposite(21.646,8.912,5.777,2.606,plaster,true)
 opposite(27.886,9.338,6.11,2.311,latte,false)
 opposite(34.212,9.017,5.992,2.569,cream,true)
}
let scenes=[]
function model(fn,far){
 let start=head/11;fn();let near=head/11-start
 far();scenes.push({start,near,count:head/11-start})
}
model(outside,backdrop);model(inside,beyond)
console.log('meshes',scenes,inks.length)
function guestBook(){
 box(.351,1.181,5.68,.341,.134,.062,cedar)
 at(.378,1.201,5.571,-.19,()=>tilt(.47,()=>{
refine(()=>{
 box(0,.029,0,.495,.058,.362,teal)
 box(0,.066,0,.471,.032,.342,cream)
 for(let s of [-1,1]){
  let p=(x,z)=>[s*x,.086+.035*sin(x*11),z]
  for(let j=0;j<5;j++){
   let a=j*.046,b=a+.046
   q(white,p(a,-.166),p(b,-.166),p(b,.166),p(a,.166))
   q(chalk,p(a,-.166),p(b,-.166),[s*b,.064,-.166],[s*a,.064,-.166])
  }
  for(let j=0;j<5;j++)rod([s*.045,.116,.112-j*.047],[s*.184,.124,.112-j*.047],.006,steel)
 }
 rod([.06,.14,-.137],[.182,.14,.129],.013,navy)
 box(-.067,.122,-.16,.027,.011,.139,red)
},()=>{openVolume(true)})
 pin(10,0,.125,0,.495,.362)
 }))
 pin(11,1.414,.76,5.331,2.69,.806,true)
}

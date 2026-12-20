function buildStreet(){
seed=838
function plank(x,y,z,w,h,d,col,vert=false){
 box(x,y,z,w,h,d,col)
 seq(vert?4:3,()=>{
 let a=rand(-.4,.4),b=rand(-.39,.39)
 box(x+a*w,y+b*h,z-d/2-.001,vert?.009:rand(.04,.2)*w,vert?rand(.03,.2)*h:.009,.002,pick([cedar,pine,wood,honey]))
 })
}
function crate(x,y,z,w=.68,h=.4,d=.5){
 box(x,y+h*.46,z,w-.04,h*.9,d-.04,pine)
 seq(3,i=>{for(let s of [-1,1]){
 box(x,y+h*(i+.5)/3,z+s*d/2,w,h*.29,.025,pick([oak,wood,honey]))
 box(x+s*w/2,y+h*(i+.5)/3,z,.025,h*.29,d,pick([oak,wood,cedar]))}})
 for(let s of [-1,1])for(let t of [-1,1])box(x+s*(w/2-.04),y+h*.5,z+t*(d/2+.016),.055,h+.02,.025,cedar)
}
function table(x,y,z,w,h,d,col=oak){
 for(let s of [-1,1])for(let t of [-1,1])box(x+s*(w*.5-.07),y+h/2,z+t*(d*.5-.07),.082,h,.082,col)
 box(x,y+h-.087,z,w-.06,.105,d-.06,cedar);box(x,y+.21,z,w-.06,.05,d-.06,wood)
 seq(5,i=>box(x,y+h-.03,z+(i-2)*d/5,w,.06,d/5-.005,pick([col,wood,oak])))
}
function jug(x,y,z,col,k=1){
 at(x,y,z,0,()=>{loft(col,[[0,0,0,.062],[0,.04,0,.08],[0,.15,0,.085],[0,.19,0,.037],[0,.245,0,.032],[0,.25,0,.041]],7);cyl(0,.256,0,.04,.022,brass,.04,7);box(-.033,.134,-.074,.02,.045,.007,chalk)},k)
}
function radio(x,y,z,k=1,a=0,col=cedar){
 at(x,y,z,a,()=>{
 box(0,.245,0,.69,.49,.32,pine);box(0,.245,-.028,.65,.46,.32,col)
 box(0,.284,-.194,.588,.31,.024,brass);box(0,.285,-.21,.525,.255,.015,black)
 seq(5,i=>box(0,.183+i*.05,-.221,.51,.019,.01,honey))
 seq(8,i=>box((i-3.5)*.064,.29,-.222,.009,.24,.005,cedar))
 box(0,.097,-.197,.276,.065,.026,dark);box(0,.104,-.214,.26,.016,.01,brass)
 box(.03,.096,-.222,.01,.046,.01,white)
 for(let s of [-1,1]){
 disk(.205*s,.089,-.224,.048,.03,black,10);disk(.205*s,.089,-.247,.034,.025,brass,10)
 box(.128*s,.513,0,.02,.06,.026,dark)}
 box(0,.542,0,.275,.02,.026,iron);box(0,.345,-.231,.105,.036,.015,brass)
 },k)
}
function clock(x,y,z){
 at(x,y,z,-.4,()=>{
 rod([0,.18,0],[0,.88,0],.018,iron);disk(0,.216,0,.05,.03,brass)
 disk(0,0,0,.214,.112,pine,32);disk(0,0,-.067,.198,.03,honey,32);disk(0,0,-.09,.184,.023,black,32)
 special(6,()=>disk(0,0,-.105,.175,.014,cream,32))
 for(let i=0;i<12;i++){let a=T*i/12
 rod([.153*sin(a),.153*cos(a),-.115],[.133*sin(a),.133*cos(a),-.115],.005,black,.005,4)}
 rod([0,0,-.12],[-.075,.113,-.12],.012,black);rod([0,0,-.12],[.092,-.044,-.12],.013,black)
 disk(0,0,-.128,.016,.013,red)
 })
}
function awning(x,y,z,w,d,col,accent=col){
 const n=Math.ceil(w/.24),steps=5
 rod([x-w/2-.06,y-.29,z-d],[x+w/2+.06,y-.29,z-d],.032,cedar)
 for(let i=0;i<n;i++){
  let s=i%3==0?accent:col
  function pt(j,k){let t=j/steps
   return [x+w*((i+k)/n-.5),y-.3*t-.085*sin(PI*t)-.034*(k%1?1:0)-.055*sin(PI*(i+k)/n),z-t*d]}
  for(let j=0;j<steps;j++)for(let a of [0,.5])q(s,pt(j,a),pt(j,a+.5),pt(j+1,a+.5),pt(j+1,a))
  let l=pt(steps,0),m=pt(steps,.5),r=pt(steps,1),f=rand(.128,.18)
  let B=add(l,[0,-f,.014]),D=add(r,[0,-f,.014]),E=add(m,[0,-f-.02,.006])
  q(s,l,m,E,B);q(s,m,r,D,E)
  wire(B,E,accent);wire(E,D,accent)
 }
 for(let i of [-1,1]){let u=x+i*(w/2-.045);rod([u,y-.96,z],[u,y-.32,z-d],.023,wood)}
}
function roof(w,y,d,rich=false){
 const base='535569'
 for(let side of [-1,1]){
 let r=(x,t)=>[x,y+t*d*.31-.105*sin(t*PI),side<0?-.46+t*d:d-.46+(1-t)*d]
 q(base,r(-w/2,0),r(w/2,0),r(w/2,1),r(-w/2,1))
 if(side>0)continue
 let n=Math.ceil(w/.172)
 for(let i=0;i<n;i++){
 let x=(i/n-.5)*w,col=pick([base,'5c6070','737079','666678','807876'])
 for(let j=0;j<3;j++){
 let a=j/3,b=(j+1)/3
 rod(r(x,a),r(x,b),.045,col,.042,5)
 q(col,r(x,a),r(x+w/n,a),r(x+w/n,b),r(x,b))
 }
 if(rich){rod([x,y-.08,-.46],[x,y-.006,.08],.053,cedar,.05,6);disk(x,y-.082,-.475,.041,.01,wood,7)}
 }}
 box(0,y-.075,-.23,w,.125,.18,pine)
 box(0,y-.16,-.14,w,.067,.126,cedar)
 rod([-w/2,y+.31*d,d-.46],[w/2,y+.31*d,d-.46],.114,iron)
}
function windowpane(x,y,z,w,h,details){
 box(x,y,z,w,h,.07,pine)
 const nx=details?3:2,ny=details?4:2
 seq(nx,i=>seq(ny,j=>{
 const a=x+w*((i+.5)/nx-.5),b=y+h*((j+.5)/ny-.5)
 box(a,b,z-.044,w/nx-.024,h/ny-.028,.024,pick([glass,'435265','475565','343646','545969']))
 if(details&&rand()<.34)box(a-.056,b,z-.062,.016,h/ny*.8,.01,'909299')
 }))
 for(let s of [-1,1]){
 box(x+w/2*s,y,z-.05,.055,h+.035,.095,oak)
 box(x,y+h/2*s,z-.05,w+.06,.055,.095,wood)}
}
function repair(){
 at(4.55,0,5.55,PI/2,()=>{
 let w=6.45
 box(0,.055,1.44,w,.11,3.2,wood);box(0,1.5,1.9,w,3,.16,black);box(0,2.52,.78,w,.96,1.78,pine)
 for(let s of [-1,1])box(s*3.18,1.48,1.05,.12,2.94,2.15,cedar)
 for(let i=-3;i<=3;i++){
 if(i==1)continue
 let u=i*.928-.18
 seq(7,j=>plank(u+(j-3)*.13,.46,0,.125,.72,.105,pick([oak,wood,cedar,'93503b']),true))
 box(u,.166,-.06,.92,.1,.07,pine);box(u,.81,-.071,.943,.129,.071,wood)
 windowpane(u,1.448,.008,.907,1.155,true)
 box(u-.465,1.16,-.066,.074,2.2,.118,cedar)
 }
 for(let i=-1;i<=2;i++)box(.3,1.01+i*.375,.714,2.76,.066,.42,oak)
 seq(15,i=>jug(rand(.18,1.7),.674+.375*(i%3),.494,pick([iron,cedar,teal,oak]),rand(.6,1.2)))
 radio(.659,1.421,.476,.61,.29)
 box(.27,2.063,-.046,6.4,.137,.18,cedar)
 seq(7,i=>box(1.208,.64+i*.232,.48,.055,.053,1.18,wood))
 for(let i=0;i<4;i++){box(1.28,.54+.29*i,.175,.211,.246,.234,oak);disk(1.28,.54+.29*i,.04,.018,.034,brass)}
 // notices on the sliding panes
 sign(-.313,1.578,-.09,.241,.345,1);sign(-.074,1.174,-.09,.198,.286,2,white)
 sign(-1.205,1.436,-.092,.24,.37,2,cream)
 roof(6.78,2.67,2.37,true)
 for(let s of [-1,1])box(.4+s*1.44,2.645,-.34,.078,1.04,.077,cedar)
 box(0,2.771,-.515,4.11,.712,.108,pine)
 sign(0,2.774,-.575,4.05,.667,0)
 for(let s of [-1,1]){
 box(0,2.771+s*.344,-.58,4.125,.025,.045,oak)
 box(s*2.04,2.771,-.58,.026,.702,.045,wood)}
 awning(-.14,2.496,-.13,5.04,.886,'eeb782','ffd69b')
 clock(2.421,1.668,-.408)
 special(21,()=>{
rod([.689,2.12,.066],[.689,1.727,.066],.01,dark)
 cyl(.689,1.766,.066,.043,.095,brass);cyl(.689,1.697,.066,.14,.081,honey,.045,14)
 })
 special(2,()=>{cyl(.689,1.657,.066,.14,.014,gold);oval(.689,1.637,.066,.044,.06,.044,'fff7bb')})
 table(-.51,0,-.657,1.96,.774,.73,wood)
 radio(-1.098,.774,-.598,1.14,.244);radio(-1.44,1.448,-.216,.81,.222,oak)
 box(-1.45,1.42,-.193,.763,.067,.441,oak)
 crate(-.607,.241,-.718,.936,.274,.57)
 seq(8,i=>jug(rand(-1,-.24),.525,rand(-.9,-.61),pick([teal,cedar,iron]),rand(.55,.99)))
 // vacuum tube receiver and gauge
 box(-.316,.846,-.778,.662,.134,.344,iron)
 for(let i=0;i<5;i++){
 let x=-.57+i*.123
 cyl(x,.948,-.794,.05,.103,cedar);cyl(x,1.013,-.794,.044,.123,pick([tin,steel,brass]));oval(x,1.077,-.794,.042,.03,.042,tin)
 disk(x,.843,-.963,.028,.04,brass,8)}
 sag([-.613,1.052,-.765],[-.152,1.057,-.757],-.154,pine,1.5)
 box(.145,.907,-.552,.326,.263,.303,iron)
 box(.145,.94,-.711,.24,.138,.017,cream)
 rod([.146,.89,-.728],[.105,.992,-.728],.009,red)
 for(let s of [-1,1])disk(.142+s*.075,.831,-.72,.025,.034,black)
 seq(6,i=>box(rand(-1.24,.3),.801,-.967,.176,.024,.044,pick([chalk,black,red,teal])))
 refine(()=>{},()=>{
  for(let n=0;n<4;n++)ringY(.923,.511+.011*n,-.553,.207,.002,n%2?cedar:honey)
  for(let n=0;n<12;n++){
   let z=(n-5.5)*.028
   box(.923,.5626,-.553+z,2*sqrt(.203**2-z*z),.0006,.002,oak)
  }
 })
 // stool, ladder and storage
 at(.923,.563,-.553,-.68,()=>sheet(12),.85)
 cyl(.923,.53,-.553,.209,.065,wood,.207,14)
 for(let s of [-1,1])for(let t of [-1,1]){
 rod([.923+s*.163,0,-.553+t*.163],[.923+s*.103,.53,-.553+t*.103],.026,oak)
 rod([.923+s*.134,.21,-.553+t*.134],[.923-s*.134,.21,-.553+t*.134],.014,cedar)}
 for(let s of [-1,1])rod([-2.02+s*.222,0,-.924],[-2.02+s*.222,1.924,-.13],.039,oak)
 seq(6,i=>box(-2.02,.194+i*.279,-.842+i*.115,.45,.044,.048,wood))
 crate(-1.879,0,-.803,.5,.44,.45);crate(2.31,0,-.425,.889,.51,.575)
 cyl(-1.705,.19,-1.037,.173,.38,steel,.203);cyl(-1.705,.387,-1.037,.208,.024,iron)
 sag([-1.892,.375,-1.037],[-1.515,.375,-1.037],-.195,iron,2)
 })
}
function basket(x,y,z,r,i){
 const fruit=[['f59432','ffbd39','f66727'],['98bc51','d5dc63','609744'],['d5432e','ed6a29','ff883b'],['fff1ba','ffce76','f9a74c'],['4d8654','89b453','bbcf62']][i%5]
 at(x,y,z,0,()=>{
 cyl(0,.11,0,.235,.22,oak,.314)
 for(let j=0;j<6;j++)cyl(0,.022+j*.039,0,.252+.014*j,.021,bamboo,.252+.014*j,12)
 for(let j=0;j<10;j++){let a=j*T/10;rod([.243*cos(a),0,.243*sin(a)],[.32*cos(a),.22,.32*sin(a)],.011,honey,.01,4)}
 const b=i%5==4
 seq(b?7:22,j=>{let a=j*2.4,t=sqrt((j+.2)/(b?7:22))*.266,k=rand(.047,.069)*(b?1.72:1)
 let u=t*sin(a),v=t*cos(a),h=.363-t*.42+rand(-.018,.018)
 oval(u,h,v,k,k,k,pick(fruit),6,3)
 if(j%4==1)q(moss,[u,h+k,v],[u+.024,h+k+.026,v-.024],[u+.043,h+k+.02,v+.01])
 })
 },r/.32)
}
function shop(x,z,w,s,i){
 at(x,0,z,s*PI/2,()=>{
 let h=pick([2.8,3.2,3.32,4.5,4.66]),col=pick([chalk,wood,oak,'d0895f','d58c64'])
 if(i<2&&s>0)h=2.86;box(0,h/2,1.776,w,h,3.46,col);roof(w+.09,h,2.13)
 box(0,1.14,0,w-.25,2.28,.138,shadow)
 seq(6,j=>{let u=(j-2.5)*w/6
 box(u,.595,-.085,w/6-.032,1.19,.084,pick([oak,cedar,pine]))
 box(u,1.65,-.085,w/6-.144,.852,.052,pick([iron,glass,dark]))
 if(h>4)windowpane(u,3.456,-.066,.69,1.277,false)})
 for(let a of [-1,1])box(a*w*.471,1.19,-.17,.144,2.38,.164,cedar)
 box(0,2.42,-.12,w,.17,.33,oak)
 if(i%3===1||i===0&&s<0){
 box(.42,2.827,-.152,2.64,.58,.157,pine)
 sign(.42,2.827,-.234,2.56,.531,3+(i%4),pick([chalk,cream,bamboo]))}
 let colA=pick([cream,'e7a259','ce5b41','548a8a','ffcb86','d98d56'])
 if(i==0)colA=s>0?'83a49b':chalk
 awning(0,2.466,-.16,w-.127,1.633,colA,pick([cream,colA,chalk]))
 for(let a of [-1,1])rod([a*w*.454,0,-1.81],[a*w*.463,2.227,-1.783],.033,oak)
 box(0,.356,-.899,w*.876,.712,.923,oak)
 seq(6,j=>box(0,.08+j*.117,-1.371,w*.89,.095,.026,pick([wood,honey,cedar])))
 box(0,.708,-.946,w*.922,.051,1.164,bamboo)
 if(i<2){
 seq(7,j=>basket((j-3)*w*.122,.735,-1.176,w*.059,j+i*2))
 seq(4,j=>basket((j*1.77-2.84)*w*.129,0,-1.797,w*.062,j+3))
 seq(2,j=>crate(w*(j?.3:-.357),0,-1.77,.6,.52,.57))
 if(s==1&&i==0){
 seq(7,j=>{
 let t=j*.202+.637,g=rand(1.17,1.46)
 wire([t,2.158,-1.365],[t,g+.202,-1.365],honey)
 loft(pick([clay,wood,honey]),[[t,g-.195,-1.365,.01],[t-.02,g,-1.365,.062],[t,g+.137,-1.365,.034],[t,g+.247,-1.365,.055]],6)
 })
 }
 }else{
 seq(9,j=>oval((j-4)*w/10,.777,-1.13,.291,.222,.27,pick([moss,red,brass,honey]),6,3))}
 if(i%2==1){
 box(-w*.436,2.89,-.636,.556,1.622,.11,red)
 sign(-w*.436,2.89,-.696,.488,1.544,7,cream)}
 })
}
function pole(x,z,h,big){
 contact(x,z,.336,.294);let r=big?.151:.098
 cyl(x,h/2,z,r,h,oak,r*.821,10)
 if(big){
 seq(22,i=>{let a=rand(0,T),k=rand(.28,h-.6),b=r*(1-.178*k/h)
 rod([x+b*sin(a),k,z+b*cos(a)],[x+(b-.003)*sin(a),k+rand(.11,.56),z+(b-.003)*cos(a)],.007,pick([cedar,honey]),.004,4)})
 cyl(x,.121,z,.207,.242,tin,.18);cyl(x,1.293,z,.159,.055,iron)
 sign(x,1.08,z-.153,.192,.26,1)}
 for(let j=0;j<2;j++){
 let y=h-.34-j*.89
 box(x,y,z-.115,1.934,.084,.091,cedar);cyl(x,y,z,r+.014,.074,iron)
 for(let s of [-1,1]){
 rod([x,y-.665,z-.09],[x+s*.577,y,z-.115],.023,pine)
 for(let d of [.423,.871]){
 cyl(x+s*d,y+.117,z-.115,.026,.193,iron)
 cyl(x+s*d,y+.163,z-.115,.049,.074,dark)
 }}}
}
function street(){
 repair()
 contact(3.944,6.22,.657,1.376);contact(4,4.62,.359,.361);contact(3.638,7.38,.329,.633)
 for(let i=0;i<6;i++)for(let s of [-1,1])shop(s>0?4.57:-4.04,(s>0?11.56:6.21)+5.54*i,5.53,s,i)
 let lines=[[[1.943,8.3,4.46],[2.46,18.86,6.28],[2.59,32,6.7],[2.57,46,6.66]],[[-2.364,10.74,6.31],[-2.09,23,6.13],[-2.58,34,6.46],[-2.68,49,6.9]]]
 for(const row of lines)row.forEach(([x,z,h],i)=>{
 pole(x,z,h,x>0&&i===0)
 for(let j=0;j<5;j++){let dx=[-.871,-.423,.423,.871,-.87][j],dy=j==4?-1.036:-.146
 let [u,v,w]=i?row[i-1]:[x+(x>0?1:-2),-4,h+.58]
 sag([x+dx,h+dy,z-.115],[u+dx,w+dy,v-.115],.55+j*.078,shadow,j>2?1.02:1.29)}
 if(i<3)sag([x,h-1.17,z],[x>0?-4:4,4.11,z+5],.707,iron)
 })
 sag([1.943,4.42,8.3],[5.86,3.85,3.7],.33,iron)
 sag([1.943,4.32,8.3],[5.86,3.88,3.2],.46,pine)
 basket(1.973,0,9.127,.34,0)
 basket(2.318,.527,9.48,.352,3)
 crate(2.318,0,9.48,.76,.526,.632)
}
function contact(x,z,w,d,col='765042'){
 let pt=a=>P(x+w*sin(a),.008,z+d*cos(a))
 for(let i=0;i<10;i++)face(col,P(x,.008,z),pt(i*T/10),pt((i+1)*T/10))
}
function ground(){
 q('e4af7a',[-60,0,-6],[60,0,-6],[60,0,100],[-60,0,100])
 seq(1820,i=>{
 let x=rand(-4.8,4.8),z=rand(3,24),r=i<600?rand(.08,.43):rand(.009,.069),d=r*rand(.24,.87),y=i<600?.002:.0045
 let c=i<600?pick(['dba372','d59a6b','efbd86','daa06b']):pick([chalk,'ecb47b',wood,'c98b61','f9c98f','b17b56'])
 q(c,[x-r,y,z],[x-.18*r,y,z-d],[x+r,y,z-d*.16],[x+.5*r,y,z+d*.77])
 if(i%4==0&&i>=600)q(cedar,[x-r,y,z],[x+r,y,z-d*.16],[x+r*.96,y,z+d*.63])})
 seq(29,i=>{
 let x=rand(-4,4),z=rand(4,16)
 seq(9,j=>{let a=x+rand(-.154,.246),b=z+rand(-.26,.14)
 q('b77c56',[x,.005,z],[a,.005,b],[a+.023,.005,b+.021]);x=a;z=b})})
}
@@hills.js@@
function landscape(){
 special(3,()=>{
 hill(-49,127,24,56,['647d89','687898','698791'])
 hill(63,132,21,57,['768ea1','6e8e9b','578093'])
 hill(5,106,21.06,46,['465f58','567447','315a51','648147','758844','8b984f','48654a'])
 })
 for(let i=0;i<85;i++){
 let z=rand(44,77),x=rand(-25,27),y=(z-44)*.176,w=rand(2.72,6),h=rand(2.17,4.34)
 at(x,y,z,rand(-.36,.36),()=>{
 box(0,h/2-1,0,w,h+2,3,pick([wood,bamboo,cream,tin,chalk,'d09c78']))
 for(let j=-1;j<=1;j++)box(j*w*.273,h-.98,-1.52,w*.159,.864,.1,iron)
 let c=pick([navy,iron,clay,teal,glass])
 q(c,[-w*.57,h,-1.91],[w*.57,h,-1.91],[w*.57,h+.752,0],[-w*.57,h+.752,0])
 box(0,h-.084,-1.78,w*1.14,.164,.331,cedar)
 })}
 special(4,()=>{
 for(let [x,y,z,r] of [[16,46,228,16],[-57,31,213,20],[74,49,235,14],[145,38,243,18],[232,47,230,18],[51,38,215,9],[114,28,232,10]]){
 for(let j=0;j<55;j++){
 let t=rand(-1,1),k=r*rand(.146,.478),u=y+r*(1-t*t)*rand(.11,1.18)
 oval(x+t*r*1.99,u,z+rand(-11,11),k*1.33,k,k,white,10,7)
 }
 oval(x,y-1,z,r*2,.285*r,11,white,18,8)
 }
 })
}
model(()=>{
ground();street()
 streetPeople()

at(-1.938,0,8.76,-1.1,()=>{
 crate(0,0,0,.861,.57,.735)
 basket(0,.57,0,.353,0)
 basket(.557,0,-.279,.352,1)
 basket(-.671,0,-.205,.32,3)
 crate(-.882,0,.421,.882,.491,.551)
 basket(-.882,.491,.421,.293,2)
})
at(2.66,0,8.298,.6,()=>{
 crate(0,0,0,.671,.399,.648)
 basket(0,.4,0,.323,1)
 basket(.491,0,-.104,.265,2)
})
// Shops at the bend, facing the lens
at(-1.38,0,39.2,.112,()=>{
 box(0,1.71,1,7.1,3.42,2,wood)
 box(0,1.28,-.14,6.85,2.56,.22,dark)
 roof(7.53,3.48,2.148)
 awning(0,2.677,-.1,6.95,1.75,red,cream)
 for(let s of [-1,1]){
 windowpane(s*2.117,1.46,-.368,1.73,1.42,false)
 box(s*3.31,1.2,-1.83,.113,2.4,.118,cedar)
 crate(s*2.4,0,-1.89,1.441,.779,.72)}
 box(0,3.007,-.174,3.86,.672,.15,cream)
 sign(0,3.007,-.258,3.692,.597,3)
})
// Recessed shop doors and stone steps
for(let i=0;i<8;i++)box(2.953,.09*i,38.6+.47*i,1.88,.163,.553,steel)
for(let k=0;k<2;k++){
 let a=k?1:-1
 for(let i=0;i<38;i++){
 let z=rand(6,28),x=(k?2.12:-1.88)+rand(-.244,.26)
 if(z<8.8&&k)continue
 contact(x,z,rand(.046,.15),rand(.035,.101),pick([wood,'ba885d','997356',chalk]))
 }}
},landscape)
}
buildStreet()

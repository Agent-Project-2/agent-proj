function roofTiles(x,y,z,w,rise,run,n){
 at(x,y,z,0,()=>{
 let col=['785451','844f3d','755657','996048','645259','885d52','ac7154']
 q(pine,[-w/2,-.047,0],[w/2,-.047,0],[w/2,rise-.04,run],[-w/2,rise-.04,run])
 for(let i=0;i<n;i++){
 let l=w*(i/n-.5),r=l+w/n
 for(let j=0;j<6;j++){
 let p=(u,v)=>[u,rise*v-.095*sin(PI*v),run*v]
 let a=j/6,b=(j+1)/6
 let c=pick(col)
 q(c,p(l,a),p(r,a),p(r,b),p(l,b))
 rod(p(l,a),p(l,b),.074,c,.063,8)
 if(j<5)rod(p(l,a),p(r,a),.018,pick([wood,rose,slate]),.018,5)
 if(!j)disk(l,0,-.012,.061,.018,pine,9)
 }
 }
 rod([w/2,0,0],[w/2,rise,run],.08,cedar)
 board(0,-.087,.104,w,.118,.222,bean)
 board(0,-.124,.025,w,.041,.064,cedar)
 seq(Math.ceil(w/.49),j=>{let a=(j+.5)/Math.ceil(w/.49)*w-w/2;board(a,-.094,.181,.086,.098,.46,wood)})
 if(run>1){
 rod([-w/2,rise,run],[w/2,rise,run],.134,slate,.133,10)
 for(let i=0;i<n;i++)rod([w*(i/n-.5),rise,run],[w*((i+1)/n-.5)-.009,rise,run],.147,pick(col),.137,9)
 }
 })
}
function bike(x,z){
 at(x,0,z,-.045,()=>{
 const A=[-.565,.346,0],B=[.576,.346,0],L=[-.241,.81,0],U=[.309,.877,0],J=[-.104,.314,0]
 for(let p of [A,B]){
 let [u,y]=p
 ring(u,y,0,.336,.029,black,26);ring(u,y,0,.301,.013,tin,22)
 seq(9,i=>{let a=T*i/9
 rod([u,y,.016],[u+.31*sin(a),y+.31*cos(a),.016],.0065,steel,.006,4)})
 disk(u,y,-.02,.039,.082,oak,8)
 for(let i=0;i<10;i++){
 let r=j=>[u+.379*cos(j*.207+1.073),y+.379*sin(j*.207+1.073),0]
 rod(r(i),r(i+1),.019,walnut)
 }}
 for(let [a,b] of [[A,L],[A,J],[J,U],[J,L],[U,B],[U,[.254,1.027,0]],[[-.274,.712,0],[.368,.818,0]]])rod(a,b,.021,navy,.02,7)
 path([[.251,1,0],[.108,1.06,-.105],[.024,1.027,-.165]],.02,iron)
 rod([.052,1.062,-.164],[-.031,1.032,-.173],.025,black)
 oval(-.26,.837,0,.151,.047,.091,bean)
 disk(-.104,.314,-.04,.113,.06,oak)
 ring(-.104,.314,-.09,.101,.016,brass,12)
 rod([-.104,.314,-.099],[-.026,.203,-.118],.015,steel)
 box(-.018,.201,-.118,.109,.031,.032,black)
 box(-.565,.745,0,.439,.035,.157,bean)
 rod(A,[-.75,.741,0],.014,iron)
 })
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
function pole(x,z,h,big){
 contact(x,z,.336,.294);let r=big?.151:.098
 cyl(x,h/2,z,r,h,oak,r*.821,10)
 if(big){
 seq(22,i=>{let a=rand(0,T),k=rand(.28,h-.6),b=r*(1-.178*k/h)
 rod([x+b*sin(a),k,z+b*cos(a)],[x+(b-.003)*sin(a),k+rand(.11,.56),z+(b-.003)*cos(a)],.007,pick([cedar,honey]),.004,4)})
 cyl(x,.121,z,.207,.242,tin,.18);cyl(x,1.293,z,.159,.055,iron)
}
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
function contact(x,z,w,d,col='765042'){
 let pt=a=>P(x+w*sin(a),.008,z+d*cos(a))
 for(let i=0;i<10;i++)face(col,P(x,.008,z),pt(i*T/10),pt((i+1)*T/10))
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
 // Individual cumulus towers share a low, flattened condensation level.
 for(let [x,y,z,r] of [[-145,51,225,10],[-73,52,222,17],[2,39,225,8],[59,41,224,17],[112,34,238,11],[167,43,242,19],[229,46,235,17]]){
   const puff=(dx,dy,dz,s,h)=>lobe(x+dx*r,y+dy*r,z+dz*r,s*r,h*r,s*.84*r,white,dy,8,5)
   puff(0,.046,0,1.627,.125)
   for(let j=-5;j<=5;j++){
     let t=j/5,dx=1.606*t,dz=rand(-.414,.184)
     let a=rand(.58,1.324)*(1-.77*abs(t)),w=rand(.291,.527)
     puff(dx,a*.494,dz,w,.561*a)
     puff(dx+rand(-.389,.367),rand(-.073,.073),dz-.359,rand(.245,.627),rand(.062,.174))
     for(let n=0;n<9;n++){
       let angle=2.4*n,rad=rand(.068,.247)
       puff(dx+.834*w*cos(angle),a*(.49+.446*sin(angle)),dz-rand(.02,.409),rad,rad*rand(.73,1.146))
     }
   }
 }
 })

}
// The two street cameras share the same building and objects.
let lampPoints=[]
const sage='99aa94', enamel='eee8cf',putty='dac39e',stone='b7a497',mistBlue='9eafb0',mahogany='87472e'
function globe(x,y,z,top,k=.7){
 lampPoints.push(...P(x,y,z))
 at(x,y,z,0,()=>{
 special(21,()=>{
 cyl(0,(top-y)/k/2,0,.021,(top-y)/k,iron)
 cyl(0,.173,0,.086,.101,bean)
 cyl(0,.136,0,.249,.083,teal,.105,16)
 cyl(0,.096,0,.252,.023,tin,.251,16)
 })
 special(2,()=>oval(0,-.006,0,.142,.142,.142,lemon,16,8))
 special(6,()=>oval(0,-.042,-.036,.119,.094,.113,white,12,6))
 },k)
}
function bench(x,y,z,w,back){
 at(x,y,z,0,()=>{
 for(let s of sides){
 let u=s*(w*.5-.122)
 for(let t of sides)board(u,.217,t*.177,.083,.43,.077,oak)
 board(u,.35,0,.094,.077,.488,cedar)
 if(back)rod([u,.35,.17],[u,1.04,.284],.043,cedar)
 }
 board(0,.201,0,w-.18,.067,.068,wood)
 board(0,.381,-.174,w-.089,.061,.064,cedar)
 for(let j=-1;j<=1;j++)plank(0,.452,.172*j,w,.067,.165,j?wood:honey)
 if(back)for(let j=0;j<3;j++)plank(0,.671+.143*j,.162+.024*j,w,.121,.065,j===1?oak:wood)
 })
}
function panes(x,y,z,w,h,n=4){
 at(x,y,z,0,()=>{
 for(let s of sides){
 board(w/2*s,0,0,.087,h+.128,.166,walnut)
 board(0,s*h/2,0,w+.081,.091,.165,mahogany)
 board(0,s*h/2,-.089,w+.087,.029,.027,wood)
 }
 for(let j=1;j<n;j++)board(w*(j/n-.5),0,-.009,j===n/2?.059:.033,h,.075,oak)
 for(let j=1;j<4;j++)board(0,h*(j/4-.5),-.012,w,j===3?.063:.035,.087,j===3?cedar:oak)
 board(0,-h/2-.072,0,w+.215,.065,.351,putty)
 })
}
function doorLeaf(s,w){
 at(s*w/2,0,0,0,()=>{
 board(0,.35,0,w,.7,.098,cedar)
 seq(5,j=>plank((j-2)*w*.168,.35,-.058,w*.157,.54,.028,j%2?mahogany:oak,true))
 for(let j of sides)board(j*(w/2-.041),1.02,0,.084,2.04,.143,oak)
 for(let y of [.065,.702,2.024])board(0,y,0,w,.103,.145,oak)
 board(0,1.353,0,.034,1.28,.072,wood)
 for(let y of [1.132,1.57])board(0,y,0,w,.038,.072,wood)
 let x=-s*(w*.5-.058)
 box(x,.932,-.081,.069,.3,.018,brass)
 disk(x,.961,-.119,.041,.081,brass,9)
 disk(x,.844,-.096,.017,.019,bean,6)
 })
}
function entry(w,open){
 for(let s of sides){
 board(s*w/2,1.193,0,.118,2.46,.213,walnut)
 at(open?s*w/2:0,0,0,open?s*.874:0,()=>doorLeaf(open?-s:s,w*.493))
 }
 for(let y of [2.071,2.418])board(0,y,0,w+.12,.087,.168,walnut)
 for(let j=-1;j<=1;j++)board(j*w/4,2.241,0,.046,.342,.075,oak)
}
function tuft(x,z,k=1){
 seq(12,i=>{
 let a=i*2.4,u=x+.074*k*cos(a),v=z+.074*k*sin(a),b=rand(.03,.17)*k
 q(pick([leaf,moss,willow,latte,'98974b']),[u,.007,v],[u+cos(a)*b,rand(.054,.237)*k,v+sin(a)*b],[u+.042*k,.007,v+.022*k])
 })
}
function yard(){
 q('deaf84',[-55,0,-44],[70,0,-44],[70,0,45],[-55,0,45])
 seq(2040,i=>{
 let x=rand(-7,20),z=rand(-7.7,-.02),r=i<540?rand(.09,.47):rand(.02,.092),d=r*rand(.38,1.1),y=i<540?.002:.005
 let c=i<540?pick(['d5a27b','e8b787','daab80']):pick([putty,latte,chalk,wood,'b28361'])
 q(c,[x-r,y,z],[x-.35*r,y,z-d],[x+r,y,z],[x+.5*r,y,z+d*.78])
 if(i%4==0&&i>=540)q(cedar,[x-r,y,z],[x+r,y,z],[x+r*.84,y,z+d*.75])})
 for(let j=0;j<85;j++){let x=rand(-7,17);if(abs(x)>1.5)tuft(x,rand(-.61,-.2),rand(.5,1.3))}
}
function clinic(lane=false){
 const x0=-4.05,x1=6.43
 box(1.19,.167,2.72,10.48,.332,5.57,stone)
 box(1.19,1.718,5.37,10.48,2.91,.179,sage)
 box(1.19,3.109,2.61,10.48,.126,5.74,bean)
 for(let x of [x0,x1])box(x,1.55,2.71,.187,3.103,5.59,plaster)
 const wall=(l,r,b,t,c=plaster)=>box((l+r)/2,(t+b)/2,0,r-l,t-b,.21,c)
 wall(x0,x1,2.796,3.16)
 for(let [l,r] of [[x0,-3.61],[-1.58,-.862],[.862,1.49],[3.332,3.868],[5.832,x1]])wall(l,r,.3,2.799)
 for(let [l,r] of [[-3.61,-1.58],[1.49,3.332],[3.868,5.832]]){
 let u=(l+r)/2,w=r-l
 wall(l,r,0,1.124);wall(l,r,2.649,2.8)
 panes(u,1.887,-.089,w,1.537)
 if(!lane)curtains(u,.147,w-.024,2.663,1.567)
 else special(1,()=>{for(let s of sides)seq(5,i=>box(u+s*(w*.48-i*.077),1.873,.129,.09,1.56,.05,i%2?plaster:tin))})
 }
 for(let [l,r] of [[x0,-1.09],[1.09,x1]]){
 wall(l,r,0,.459,stone)
 for(let j=0;j<5;j++)for(let u=l-.098*(j%2);u<r-.09;u+=.234)
 box(u+.11,.046+j*.092,-.116,.222,.081,.049,pick([cedar,mahogany,rose,slate,clay]))
 // Water stains and flaked limewash around the skirting.
 seq(86,()=>{
 let x=rand(l,r),y=.466+rand()**3*.54,w=rand(.013,.098),h=rand(.016,.095)
 q(pick([putty,'e9cfac','efdbc0','d8ba96']),[x-w,y,-.108],[x,y+h,-.108],[x+w,y+.016,-.108],[x,y-.031,-.108])})
 }
 roof(11.147,3.211,3.246,true)
 for(let s of sides){
 let x=s*1.075
 box(x,1.573,-.348,.329,2.544,.629,plaster)
 box(x,.66,-.357,.339,.635,.643,stone)
 box(x,2.768,-.352,.391,.188,.69,putty)
 }
 at(0,.334,-.083,0,()=>entry(1.725,true))
 wall(-.91,.91,2.757,2.84)
 for(let i=0;i<3;i++){
 box(0,.056+i*.11,-1.28+i*.355,2.791-i*.165,.114,.728,stone)
 box(0,.101+i*.11,-1.617+i*.355,2.822-i*.165,.039,.092,putty)
 }
 box(0,.165,-.416,2.404,.332,.76,putty)
 box(0,3.131,-.669,2.99,.591,1.29,putty)
 box(0,3.462,-.668,3.101,.083,1.384,stone)
 sign(0,3.127,-1.319,2.977,.581,0,plaster)
 for(let s of sides)for(let j of sides)disk(1.416*s,3.122+.237*j,-1.328,.019,.02,oak,6)
 globe(0,2.644,-.872,2.843,.782)
 for(let u of [-2.52,2.38]){
 if(!lane)globe(u>0?2.946:u,2.156,1.247,3.087,.784)
 box(u,1.005,1.905,1.9,1.333,.494,oak)
 box(u,1.684,1.905,2.001,.051,.559,tin)
 for(let j=-3;j<=3;j++)bottle(u+j*.218,1.711,1.73,rand(.74,1.21),j)
 }
 box(0,1.827,5.247,1.574,2.954,.123,oak)
 box(0,1.567,5.161,1.369,2.467,.16,glass)
 for(let i=-1;i<=1;i++)board(i*.369,1.57,5.061,.054,2.471,.06,cedar)
 for(let y of [.96,1.541,2.113])board(0,y,5.055,1.394,.058,.069,cedar)
 bench(-.841,.337,2.379,1.768,true)
 plant(.817,.334,3.137,1.62,null,clay)
 bench(2.51,0,-.513,1.947,false)
 bike(-2.564,-.647)
 plant(3.929,0,-.422,1.125,'fff1d3',clay)
 plant(4.431,0,-.65,.79,null,teal)
 box(5.989,2.06,-.17,.221,.309,.124,tin)
 box(5.989,2.106,-.239,.144,.093,.024,navy)
 rod([5.99,2.14,-.2],[5.99,3.11,-.2],.017,iron)
}

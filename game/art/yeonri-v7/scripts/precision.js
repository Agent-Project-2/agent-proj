// Each pair occupies adjacent ranges of the original scene buffer.
const variants=[]
function refine(base,fine){
 const start=head/11
 base()
 const mid=head/11,old=seed
 special(24,fine)
 seed=old
 variants.push([start,mid,head/11])
}
function segment(a,b,f){for(let [l,m,h] of variants){
 if(l<a||l>=b)continue
 let hi=f[0],draw=f[1]
 if((hi?l:m)>a)draw(a,(hi?l:m)-a)
 a=hi?m:h
 }
 if(b>a)f[1](a,b-a)
}
function arcLine(points,r,col,n=7){
 for(let j=1;j<points.length;j++)rod(points[j-1],points[j],r,col,r,n)
}
function ringY(x,y,z,r,t,col,n=32){
 let p=[]
 for(let i=0;i<=n;i++)p.push([x+r*cos(i*T/n),y,z+r*sin(i*T/n)])
 arcLine(p,t,col,5)
}
function instrument(A,B,r,paint){
 const v=unit(sub(B,A)),point=d=>add(A,mul(v,d)),len=Math.hypot(...sub(B,A))
 const bit=(a,b,R,S,h,n=8)=>rod(point(a),point(b),R*r,h,S*r,n)
 bit(0,.9*r,.04,.25,black)
 bit(.9*r,3.5*r,.25,1,'e4b980',6)
 bit(3.5*r,len-3.5*r,1,1,paint,6)
 bit(len-3.5*r,len-3.12*r,1.02,1.02,black)
 bit(len-3.12*r,len-1.36*r,1.05,1.05,'bd9050',14)
 for(let i of [3.1,2.75,1.65,1.37])bit(len-i*r,len-(i-.13)*r,1.12,1.12,cream,14)
 bit(len-1.36*r,len-.12*r,.96,.96,'b96556',12)
 bit(len-.12*r,len,.96,.81,'dd8474',12)
 let u=unit(cross(v,abs(v[1])<.95?[0,1,0]:[1,0,0])),w=cross(v,u)
 for(let i=0;i<6;i++){
  let d=add(mul(u,r*cos(i*T/6)),mul(w,r*sin(i*T/6)))
  rod(add(point(r*3.55),d),add(point(len-3.61*r),d),r*.055,paint===honey?bamboo:paint)
 }
}
function pencilPot(){
 at(-.389,1.049,-.182,0,()=>{
 loft('69747b',[[0,0,0,.07],[0,.009,0,.082],[0,.187,0,.079],[0,.195,0,.083]],36,false)
 loft(iron,[[0,.194,0,.074],[0,.103,0,.072]],36,false)
 cyl(0,.11,0,.073,.002,black)
 for(let y of [.012,.022,.164,.19,.195])ringY(0,y,0,y>.18?.08:.081,y===.195?.005:.0025,y===.164?brass:tin)
 for(let j=0;j<32;j++){
  let a=T*j/32
  rod([.081*cos(a),.03,.081*sin(a)],[.079*cos(a),.157,.079*sin(a)],.0018,j%2?iron:steel)
 }
 for(let [x,z,h,c] of [[-.105,.011,.355,navy],[-.055,-.068,.322,red],[.031,.071,.393,cedar],[.092,.024,.354,honey],[.02,-.056,.33,teal],[-.024,.02,.371,brass]]){
  instrument([x,h,z],[x*.3,.111,z*.3],.009,c)
 }
 })
}
function rotary(x,y,z,scale){
 at(x,y,z,.154,()=>{
 const ivory='f2deb2',edge='ba905d'
 // Rounded stepped Bakelite housing, recessed sloping dial.
 let prev
 for(let [h,w,d,off] of [[.002,.139,.106,0],[.009,.153,.116,0],[.021,.154,.116,0],[.03,.152,.113,0],[.055,.15,.111,.001],[.062,.145,.106,.001],[.137,.117,.027,.077],[.145,.112,.022,.077]]){
  let row=[]
  for(let a=0;a<4;a++)for(let j=0;j<6;j++){
   let ang=(a+j/5)*PI/2
   row.push([((a===0||a===3)?1:-1)*(w-.02)+.02*cos(ang),h,off+(a<2?1:-1)*(d-.02)+.02*sin(ang)])
  }
  if(prev)for(let i=0;i<24;i++){
   let j=(i+1)%24
   q(h<.02?bean:h<.03?edge:ivory,prev[i],prev[j],row[j],row[i])
  }
  prev=row
 }
 box(0,.14,.077,.21,.011,.042,ivory)
 at(0,.099,-.027,0,()=>tilt(.457,()=>{
 cyl(0,0,0,.085,.012,oak,.084,44)
 cyl(0,.008,0,.081,.009,'e9bd7d',.078,44)
 ringY(0,.013,0,.077,.0025,cream)
 cyl(0,.013,0,.041,.006,cedar,.041,38)
 cyl(0,.017,0,.036,.004,cream,.036,38)
 ringY(0,.02,0,.032,.0014,oak)
 for(let j=-1;j<=1;j++)box(0,.0215,j*.009,j?.028:.044,.0015,.0025,iron)
 for(let i=0;i<10;i++){
  let a=.16+i*.534,X=.059*sin(a),Z=-.059*cos(a)
  cyl(X,.014,Z,.0138,.003,cream,.0138,16)
  cyl(X,.016,Z,.0116,.003,bean,.0116,16)
  cyl(X,.018,Z+.001,.0087,.002,oak,.0087,16)
  cyl(X,.019,Z+.003,.008,.001,linen,.008,18)
  printed(14+(10-i)%10,X,.020,Z+.003,.006,black)
 }
 rod([-.023,.024,-.033],[-.039,.025,-.074],.0045,iron)
 }))
 for(let s of [-1,1]){
 box(.088*s,.153,.064,.027,.05,.053,edge)
 loft(ivory,[[.151*s,.105,.05,.043],[.151*s,.116,.05,.052],[.15*s,.136,.05,.052],[.142*s,.166,.054,.041],[.133*s,.18,.054,.032],[.112*s,.192,.055,.02]],28)
 ringY(.151*s,.122,.05,.052,.003,edge)
 ringY(.151*s,.13,.05,.052,.002,cream)
 }
 let last
 for(let j=-18;j<=18;j++){
  const t=j/18,r=.024+.007*t**4
  const row=Array.from({length:24},(_,n)=>[t*.141,.209-.034*t**4+r*cos(T*n/24),.055+r*sin(T*n/24)])
  if(last)for(let n=0;n<24;n++){
   const m=(n+1)%24
   q(n===22?white:ivory,last[n],row[n],row[m],last[m])
  }
  last=row
 }
 let cord=[[-.161,.143,.076],[-.196,.116,.091]]
 for(let j=0;j<=150;j++){
  let t=j/150,a=12*T*t
  cord.push([-.213+.011*cos(a)-.018*sin(t*PI),.103*(1-t)**2+.014+.009*sin(a),.096+t*.111])
 }
 cord.push([-.171,.015,.22],[-.087,.013,.167],[-.07,.025,.094])
 arcLine(cord,.004,bean)
 },scale)
}
function openVolume(cafe){
 const w=cafe?.231:.353,d=cafe?.166:.211,thick=cafe?.083:.053,leather=cafe?'285154':'613933'
 const paper='f9eac8',line=cafe?'ac9b80':'82959c',rule='a65f52'
 const zedge=d+.014,crest=cafe?.033:.04
 box(0,.012,0,2*w+.032,.024,zedge*2,leather)
 for(let s of [-1,1]){
 box(s*(w+.011),.024,0,.008,.004,2*zedge,'b9905a')
 box(s*.017,.024,0,.012,.006,2*zedge,bean)
 }
 rod([0,.019,-zedge],[0,.019,zedge],.021,leather,.021,18)
 for(let side of [-1,1]){
  const lift=u=>thick+crest*(1-Math.exp(-u*9))*(1-.82*u*u)
  function page(u,z,h=0){
   return [side*(.003+(w-.003)*u),lift(u)+h+.0025*sin(z*13+side)*u*u,z]
  }
  for(let j=0;j<32;j++){
   let a=j/32,b=(j+1)/32
   q(j===0?'bfa37e':j<3?'d2b28d':j<5?'edd4a8':j>29?'f1deb5':paper,page(a,-d),page(b,-d),page(b,d),page(a,d))
   for(let z of [-d,d]){
    const layer=(u,n)=>[side*(.003+(w-.003)*u),.026+(page(u,z)[1]-.026)*n,z+(z>0?1:-1)*.003*(1-n)]
    for(let k=0;k<14;k++)q(k%3===0?'c39b69':k%3===1?'f0d8ad':'e7c491',layer(a,k/14),layer(b,k/14),layer(b,(k+1)/14),layer(a,(k+1)/14))
   }
  }
  for(let j=0;j<10;j++){
   let h=.026+(lift(1)-.026)*j/10
   box(side*(w-.003),h,0,.006,.006,d*2,j%2?chalk:latte)
  }
  function strip(a,b,z,t,col,h=.001){
   let n=Math.ceil((b-a)*32)
   for(let j=0;j<n;j++){
    let l=a+(b-a)*j/n,r=a+(b-a)*(j+1)/n
    q(col,page(l,z,h),page(r,z,h),page(r,z+t,h),page(l,z+t,h))
   }
  }
  const rows=cafe?9:11,pitch=d*1.48/rows
  for(let j=0;j<=rows;j++)strip(.075,.939,.62*d-pitch*j,.0028,j==0||j===rows?rule:line)
  strip(.075,.939,.62*d+.006,.0024,rule)
  if(!cafe)for(let u of [.076,.249,.714,.934])strip(u,u+.009,-.86*d,1.48*d,line)
  if(cafe)strip(.14,.155,-.86*d,1.48*d,rule)
  for(let j=0;j<(cafe?6:8);j++){
   let z=d*.62-pitch*(j+.7)
   let words=cafe?2+j%2:3
   for(let word=0;word<words;word++){
    let a=cafe?.205+.23*word:[.112,.298,.754][word]
    let count=cafe?5+j%3:[4,9+(j%4),4][word]
    if(side<0&&cafe)a+=.02
    for(let m=0;m<count;m++){
     let u=a+m*(cafe?.025:.026),k=sin(21*m+3*j+word+side)
     let h=pitch*(.3+.10*k),v=z+.002*sin(m*3+j)
     let color=(j===3&&word===2)?claret:(cafe?pine:indigo)
     strip(u,u+.019,v,h*.48,color,.002)
     strip(u+.003,u+.014,v+h*.41,h*.55,color,.002)
    }
   }
  }
  let label=side===(cafe?-1:1)
  if(label){
   let [W,H,data]=printing[cafe?10:8],scale=w*.54/W
   for(let j=0;j<data.length;j+=3){
    let x=(data[j]-W/2)*scale,x2=(data[j+2]-W/2)*scale,z=.813*d+(H/2-data[j+1])*scale
    let a=.51+side*x/w,b=.51+side*x2/w
    q(ink(navy),page(a,z,.002),page(b,z,.002),page(b,z-scale,.002),page(a,z-scale,.002))
   }
  }else{
   for(let j=0;j<3;j++)strip(.21+j*.19,.36+j*.19,.78*d,.002,rule)
   for(let j=0;j<5;j++)strip(.79+j*.023,.804+j*.023,.79*d,.008,steel)
  }
  if(!cafe&&side===1){
   let [x,y,z]=page(.84,-.445*d,.003)
   ringY(x,y,z,.021,.002,claret,26)
   for(let j=-1;j<=1;j++)box(x+.007*j,y+.001,z,.003,.002,.02,claret)
  }
  if(side===(cafe?1:-1)){
   let a=.24,b=.79,z1=-d*.82,z2=d*.72
   let r=cafe?.0095:.011
   let A=page(a,z1,.013),B=page(b,z2,.023)
   let h=lift(.49)+r+.001
   A[1]=h;B[1]=h
   for(let j=0;j<32;j++){
    let L=a+(b-a)*j/32,R=L+(b-a)/32,Z=z1+(z2-z1)*j/32,D=(z2-z1)/32
    let dx=(cafe?.006:-.006)/w
    q('c9af86',page(L+dx-.042,Z,.003),page(L+dx+.042,Z,.003),page(R+dx+.042,Z+D,.003),page(R+dx-.042,Z+D,.003))
   }
   instrument(A,B,r,cafe?'375861':'293d5a')
  }
 }
 for(let s of [-1,1]){
  for(let j=0;j<8;j++){
   let z=(j-3.5)*d*.22
   rod([s*.003,thick+.001,z],[s*.003,thick+.001,z+.014],.0017,bamboo)
  }
 }
 let x=cafe?-.061:.085
 q(claret,[x,.037,-d],[x+.021,.037,-d],[x+.024,-.009,-d-.072],[x+.003,-.009,-d-.061])
}
function documentFinish(i,w,d){
 // Punched fasteners, a brass clip, and bundled paper edges.
 for(let n=0;n<4;n++)box(0,.009+n*.003,0,w-.011,.0009,d-.008,n%2?latte:linen)
 if(i===6){
  ringY(0,.04,-.035,.023,.0025,claret,28)
  ringY(0,.037,-.035,.031,.002,red,28)
  for(let k=0;k<20;k++){
   let a=k*T/20
   cyl(.031*cos(a),.033,-.035+.031*sin(a),.004,.008,claret)
  }
  for(let j=0;j<10;j++)box(-.17+.009*j,.029,-.093,.005,.002,.011,claret)
 }else if([0,1,7].includes(i)){
  for(let s of [-1,1]){
   ringY(-.145,.04,s*.136,.009,.0024,brass)
   cyl(-.145,.04,s*.136,.005,.004,iron)
   for(let j=0;j<22;j++)box(-.122,.03,-.204+.019*j,.002,.002,.009,bamboo)
   box(.022,.032,.076+s*.044,.209,.001,.002,oak)
  }
  if(i===1)for(let s of [-1,1]){
   let p=[]
   for(let n=0;n<=22;n++)p.push([-.099+s*.026*(1-cos(T*n/22)),.043,-.072+.011*sin(T*n/22)+.009*(1-cos(T*n/22))])
   arcLine(p,.0027,chalk)
  }
  for(let j=0;j<9;j++)box(.042+j*.011,.031,-.028,.005,.002,.02,latte)
 }else{
  ringY(.091,.032,-.162,.019,.0012,claret)
  arcLine([[-.127,.032,.167],[-.127,.032,.207],[-.124,.032,.213],[-.113,.032,.213],[-.11,.032,.208],[-.11,.032,.17],[-.113,.032,.166],[-.119,.032,.166],[-.119,.032,.2]],.0023,steel)
  for(let j=0;j<8;j++)box(.076+.009*j,.028,.189,.005,.002,.008,indigo)
  for(let j=0;j<4;j++)box(-.099,.028,-.133-.01*j,.054+j*.006,.001,.002,tin)
 }
}

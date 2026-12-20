// Records office, spring 1976. Fittings are shared between the façade and reading room.
const doorPaint='71836a', edgePaint='8c976f', greenTrim='4c624f', flax='f4d29c', kraft='d6a16a',warmOak='b26a42'
function greenDoor(x,y,z,w,open){
 at(x,y,z,0,()=>{
 for(let s of sides){
 board(s*w/2,1.252,0,.103,2.51,.22,greenTrim)
 at(s*(w/2-.029),0,0,open?s*(s<0?1.478:.677):0,()=>{
 let a=-s*w*.24
 board(a,1.043,0,w*.48,2.086,.102,greenTrim)
 seq(5,j=>{
 let u=a+(j-2)*w*.089
 board(u,1.036,-.057,.086*w,2.001,.025,pick([doorPaint,doorPaint,'697c5d','76856c']))
 seq(5,()=>box(u+rand(-.051,.051),rand(.082,1.983),-.072,.009,rand(.012,.097),.006,pick([putty,wood,greenTrim])))
 })
 for(let j of sides)board(a+j*w*.218,1.044,-.069,.078,2.061,.054,doorPaint)
 for(let h of [.066,.867,2.048])board(a,h,-.076,w*.475,.109,.058,doorPaint)
 let k=2*a+s*.085
 box(k,.965,-.12,.081,.295,.039,bean)
 disk(k,.961,-.171,.043,.086,brass,10)
 disk(k,.864,-.148,.015,.017,iron,7)
 })
 }
 for(let v of [2.117,2.489])board(0,v,0,w+.102,.091,.217,greenTrim)
 seq(4,i=>{
 box((i-1.5)*w/4,2.296,0,w*.243,.316,.042,pick([mistBlue,'94a7a7','809398']))
 if(i)board((i-2)*w/4,2.29,-.033,.039,.342,.124,greenTrim)
 })
 })
}
function bars(x,y,z,w,h,n){
 at(x,y,z,0,()=>{
 for(let s of sides){
 box(w*.5*s,0,0,.067,h+.074,.162,greenTrim)
 box(0,s*h*.5,0,w+.132,.064,.162,greenTrim)
 }
 for(let j=1;j<4;j++)box((j/4-.5)*w,0,0,.035,h,.071,greenTrim)
 for(let j=1;j<n;j++){
 let a=(j/n-.5)*w
 rod([a,-h*.5,-.104],[a,h*.275,-.104],.016,iron,.016,5)
 oval(a,h*.276,-.104,.026,.041,.026,steel,6,3)
 }
 for(let p of [-.312,.157])box(0,p*h,-.103,w,.037,.034,iron)
 box(0,-h/2-.054,0,w+.219,.074,.319,stone)
 })
}
function packet(x,y,z,scale=1,rows=4){
 at(x,y,z,rand(-.075,.075),()=>{
 let h=rows*.034
 seq(rows,j=>{
 let u=rand(-.016,.016),v=rand(-.014,.014)
 box(u,.016+.034*j,v,.356,.032,.258,pick([putty,flax,linen,'e7bf85']))
 box(u,.032+.034*j,v,.37,.007,.263,pick([latte,kraft,'d5ae79']))
 })
 for(let s of sides){
 box(s*.055,h+.006,0,.009,.009,.284,cream)
 box(s*.055,h*.51,-.142,.011,h,.013,cream)
 }
 box(0,h+.013,0,.389,.012,.012,cream)
 rod([-.021,h+.016,0],[.064,h+.036,.037],.009,white)
 rod([.008,h+.012,0],[-.054,h+.027,.062],.009,white)
 },scale)
}
function fileBox(x,y,z,w=.421,h=.285,c=latte){
 box(x,y+h/2,z,w,h,.377,c)
 box(x,y+h-.022,z,w+.017,.051,.398,c)
 box(x,y+h-.053,z-.193,w,.012,.014,slate)
 box(x,y+h*.55,z-.194,w*.439,.082,.022,'876047')
 box(x,y+h*.55,z-.209,w*.365,.058,.012,cream)
 box(x,y+h*.566,z-.217,w*.21,.012,.006,steel)
 for(let s of sides)box(x+s*(w*.5-.019),y+.027,z-.195,.035,.054,.012,iron)
}
function binders(x,y,z,w,count,tint){
 const pitch=w/count
 for(let j=0;j<count;j++){
 let u=x+pitch*(j+.5-count/2),v=z+rand(-.021,.016),h=rand(.327,.379)
 let c=pick(tint?[navy,'45536c',glass,indigo,denim]:[kraft,'c48b56',wood,'dfab65','ad724a',latte])
 box(u,y+h/2,v,pitch-.008,h,.251,c)
 box(u,y+h/2,v-.128,pitch*.87,h-.014,.011,c)
 box(u,y+h-.095,v-.138,pitch*.475,.128,.011,cream)
 seq(3,i=>box(u,y+h-.063-i*.031,v-.146,.016,.012,.006,slate))
 disk(u,y+.063,v-.137,.012,.014,iron,6)
 }
}
function stacks(x,z,w,a,metal=false,levels=5){
 at(x,0,z,a,()=>{
 let side=metal?'7c826f':cedar,front=metal?'9c9d8b':wood,H=.464*levels+.147
 box(0,H/2,.197,w-.031,H-.044,.051,metal?iron:bean)
 for(let s of sides){
 box(s*w/2,H/2,0,.066,H,.492,side)
 box(s*w/2,H/2,-.249,.062,H,.024,front)
 if(metal)for(let j=0;j<16;j++)box(s*w/2,.12+j*.143,-.267,.014,.019,.012,iron)
 }
 seq(levels+1,j=>{
 let y=.119+j*.464
 box(0,y,0,w,.052,.463,side)
 box(0,y,-.241,w,.041,.023,front)
 if(j===levels)return
 y+=.026
 if(!j){
 for(let i=-1;i<=1;i++)fileBox(i*w*.312,y,-.012,w*.284,.318,pick([slate,steel,'aa9273','836448']))
 }else if((j===levels-1&&metal)||j===1){
 for(let i=-1;i<=1;i++){
 if(i==1&&j===1)binders(w*.31,y,-.065,w*.279,4,false)
 else for(let k=0;k<2;k++)packet(i*w*.31,y+.151*k,-.044,w*.716,4)
 }
 }else{
 const m=floor(w*4.55)
 for(let s of sides)binders(s*w*.232,y,-.066,w*.449,m,!metal&&j===3&&s<0)
 }
 })
 if(!metal){
 fileBox(-w*.21,H,0,w*.46,.302,pick([latte,slate,'ac8760']))
 fileBox(w*.247,H,0,w*.365,.275,pick([iron,kraft,'a47a53']))
 }else{
 fileBox(w*.239,H,0,w*.401,.241,kraft)
 cyl(-w*.227,H+.079,0,.192,.157,steel)
 cyl(-w*.227,H+.167,0,.212,.036,tin)
 cyl(-w*.227,H+.21,0,.043,.056,iron)
 }
 })
}
function mapChest(x,z){
 at(x,0,z,0,()=>{
 board(0,.48,0,1.622,.884,.624,bean)
 board(0,.957,0,1.687,.069,.688,wood)
 for(let s of sides)board(.789*s,.469,-.193,.062,.911,.312,cedar)
 for(let j=0;j<7;j++){
 let y=.16+.114*j
 board(0,y,-.332,1.503,.103,.054,j%2?warmOak:oak)
 box(0,y,-.364,.176,.071,.021,latte)
 box(0,y,-.381,.124,.041,.014,cream)
 for(let s of sides)rod([s*.443,y,-.393],[s*.554,y,-.393],.013,brass)
 }
 fileBox(-.117,.993,-.008,.321,.21,oak)
 fileBox(.189,.993,-.009,.273,.269,kraft)
 packet(-.539,.993,-.051,1.044,4)
 packet(.544,.993,-.101,.88,3)
 })
}
function drawerUnit(x,z){
 box(x,.717,z,.632,1.424,.586,'757d73')
 for(let i=0;i<4;i++){
 let y=i*.333+.226
 box(x,y,z-.309,.553,.312,.058,'969b86')
 box(x,y+.052,z-.348,.141,.061,.016,cream)
 rod([x-.08,y-.056,z-.377],[x+.08,y-.056,z-.377],.014,tin)
 }
 packet(x,1.437,z,1.12,4)
}
function typewriter(x,y,z){
 at(x,y,z,-.124,()=>{
 box(0,.041,0,.494,.071,.392,black)
 box(0,.114,.059,.467,.156,.231,iron)
 box(0,.169,.079,.479,.024,.224,black)
 box(0,.269,.145,.321,.195,.012,linen)
 for(let i=0;i<3;i++)box(-.039,.317-i*.027,.137,.179-i*.029,.009,.005,steel)
 rod([-.265,.215,.113],[.265,.215,.113],.042,black,.042,11)
 rod([-.211,.247,.072],[.217,.247,.072],.012,tin)
 for(let s of sides)disk(.195*s,.157,-.066,.051,.041,navy)
 for(let j=0;j<4;j++)seq(9,i=>cyl((i-4)*.044+j%2*.012,.084+.015*j,-.185+.039*j,.015,.041,cream,.018,6))
 box(0,.084,-.201,.216,.023,.031,steel)
 },1.093)
}
function writerDesk(){
 at(-1.419,0,3.769,-.071,()=>{
 board(0,.454,0,1.693,.869,.741,bean)
 for(let j=0;j<13;j++)plank((j-6)*.126,.464,-.378,.121,.759,.047,pick([mahogany,oak,'a96440','ae6542']),true)
 for(let s of sides){
 board(.817*s,.442,-.403,.063,.854,.071,warmOak)
 board(0,.45+s*.384,-.416,1.671,.081,.054,cedar)
 }
 board(0,.904,0,1.779,.072,.926,wood)
 board(0,.948,0,1.787,.021,.937,honey)
 for(let s of sides)board(-.647+s*.191,1.146,-.102,.029,.376,.304,cedar)
 seq(4,i=>{
 board(-.647,.973+i*.121,-.102,.399,.027,.328,wood)
 if(i<3)papers(-.65,1+i*.119,-.127,.886)
 })
 cyl(-.333,1.023,-.234,.052,.132,iron)
 for(let j=0;j<4;j++)rod([-.331,1.025,-.23],[-.38+j*.03,rand(1.151,1.249),-.23],.009,pick([brass,navy,red]))
 at(.023,.958,-.226,.077,()=>ledger(0,0,0),.769)
 typewriter(.174,.96,.197)
 phone(.575,.959,-.112)
 box(.346,.987,-.33,.121,.047,.088,walnut)
 cyl(.346,1.062,-.33,.022,.099,wood)
 oval(.346,1.111,-.33,.033,.031,.033,oak)
 })
 chair(-1.379,4.376,-.038)
}
function worktable(){
 at(.47,0,4.168,-.034,()=>{
 let w=1.567,d=2.46
 for(let s of sides){
 for(let t of sides)board(s*(w/2-.113),.371,t*(d/2-.114),.081,.734,.086,oak)
 board(s*(w/2-.113),.221,0,.067,.066,d-.175,wood)
 board(0,.661,s*(d/2-.106),w-.147,.111,.061,cedar)
 }
 for(let i=-4;i<=4;i++)board(i*w/9,.767,0,w/9-.006,.068,d,pick([wood,oak,'c28250','b57345']))
 board(0,.733,-d/2,w,.041,.024,warmOak)

 packet(.417,.806,.977,.94,4)
 packet(.293,.806,.598,1.12,5)
 packet(-.349,.806,.718,1.092,4)
 chair(.986,-.566,1.32)
 })
}
// A survey map in the shallow drawer cabinet's wood frame.
function survey(x,y,z){
 at(x,y,z,0,()=>{
 board(0,0,0,1.802,1.176,.082,walnut)
 box(0,0,-.051,1.737,1.112,.031,honey)
 special(1,()=>{
 box(0,0,-.071,1.683,1.054,.01,'e7bb7c')
 const contour='ae814d', ridge='8e683d', road='fbe0a4'
 function trace(points,c,r=.006,v=-.08){
 for(let i=1;i<points.length;i++){
 const [a,b]=points[i-1],[d,e]=points[i]
 const u=unit([b-e,d-a,0]),k=u[0]*r,l=u[1]*r
 q(c,[a-k,b-l,v],[a+k,b+l,v],[d+k,e+l,v],[d-k,e-l,v])
 }}
 for(let i=-3;i<=3;i++)trace([[.219*i,-.512],[.219*i,.512]],'d4a469',.004)
 for(let j=-2;j<=2;j++)trace([[-.825,j*.176],[.825,j*.176]],'d4a469',.004)
 for(let j=0;j<3;j++){
 let pts=[]
 for(let i=0;i<60;i++){
 let u=i/36-.82
 pts.push([u,.298-.071*j+.096*sin(8*u+1.771*j)+.04*sin(22*u)+rand(-.024,.024)])
 }
 trace(pts,j===1?ridge:contour,.008,-.081-.001*j)
 for(let i=1;i<55;i+=2){let [a,b]=pts[i];trace([[a,b],[a-.04,b-.061]],contour,.005,-.084)}
 }
 const water=u=>-.119-.138*sin(u*4.324)-.082*u
 for(let i=0;i<18;i++){
 let u=rand(-.739,.752),v=water(u)
 trace([[u-.069,v-.103],[u,v+.007],[u+.09,v+.154]],contour,.005,-.086)
 }
 let flow=[]
 for(let i=0;i<48;i++){let u=i*.035-.824;flow.push([u,water(u)+.023*sin(17*u)])}
 trace(flow,glass,.029,-.089)
 trace(flow.map(([x,y])=>[x,y-.071]),road,.012,-.091)
 for(let i=0;i<94;i++){
 let u=rand(-.421,.511),v=rand(-.237,.162)
 if(abs(water(u)-v)<.074)continue
 box(u,v,-.091,rand(.014,.039),.021,.004,pick([ridge,cedar,latte]))
 }
 for(let j of [-1,1]){
 trace([[j*.173-.029,water(j*.173)-.071],[j*.173+.029,water(j*.173)+.068]],bean,.014,-.098)
 }
 for(let j=0;j<8;j++){
 let p=a=>[.665+.045*sin(a),.336+.045*cos(a),-.092]
 q(walnut,p(j*PI/4-.47),p(j*PI/4+.47),[.665+.091*sin(j*PI/4),.336+.113*cos(j*PI/4),-.092])
 }
 seq(5,i=>box(-.757+i*.049,.431,-.096,.026,.041,.006,ridge))
 })
 })
}
const officeAngle=-.185
function readingRoom(){
 seed=764
 at(0,0,0,officeAngle,()=>{
 box(.274,-.088,4.913,6.112,.159,11.23,slate)
 box(.274,3.07,4.913,6.112,.137,11.23,stone)
 for(let x=-4;x<=5;x++)for(let j=-1;j<=16;j++){
 const u=.606*x,v=.66*j
 const slab=(y,c)=>q(c,[u-.296,y,v-.323],[u+.296,y,v-.323],[u+.296,y,v+.323],[u-.296,y,v+.323])
 slab(0,pick(['b49b82','ba9e85','b29984',stone]))
 slab(2.988,pick(['e6d0b3','ddc9ac',putty]))
 }
 function wall(l,r,z,b=0,t=3){
 box((l+r)/2,(b+t)/2,z,r-l,t-b,.146,plaster)
 if(!b){
 box((l+r)/2,.55,z-.079,r-l,1.1,.033,'98a18a')
 board((l+r)/2,.072,z-.102,r-l,.141,.05,walnut)
 box((l+r)/2,1.096,z-.093,r-l,.021,.032,'85917a')
 }
 }
 at(-2.36,0,0,-PI/2,()=>{
 wall(-.8,1.37,0);wall(1.37,2.931,0,2.507);wall(2.931,3.23,0)
 greenDoor(2.15,0,-.047,1.562,false)
 for(let a of [3.23,4.814]){
 wall(a,a+1.296,0,0,1.477);wall(a,a+1.296,0,2.507)
 bars(a+.648,1.992,-.049,1.296,1.03,8)
 }
 wall(4.526,4.814,0);wall(6.11,10.5,0)
 board(5,2.957,0,10,.072,.201,putty)
 })
 at(3.23,0,0,PI/2,()=>wall(-10.6,1,0))
 wall(-2.42,.353,6.502);wall(1.664,3.32,6.502);wall(.353,1.664,6.502,2.197)
 for(let u of [.353,1.664])board(u,1.112,6.476,.097,2.24,.244,walnut)
 board(1.008,2.214,6.456,1.422,.094,.254,cedar)
 board(.433,1.084,6.926,.116,2.138,.813,oak)
 wallPlaque(1.009,2.552,6.352,1.529,.397,4)
 wall(-2.451,3.32,10.131)
 board(.397,2.954,6.404,5.624,.071,.172,putty)
 mapChest(-.756,5.984);drawerUnit(-1.89,5.948);survey(-.766,1.881,6.382)
 stacks(2.471,6.03,1.312,0,true)
 for(let j=0;j<3;j++)stacks(2.886,5.101-1.418*j,1.397,PI/2)
 for(let j=0;j<2;j++)stacks(.131,7.62+j*1.387,1.291,-PI/2)
 stacks(1.338,9.775,1.654,0)
 stacks(2.342,8.077,1.559,PI/2)
 writerDesk();worktable();caseFiles()
 tube(-.022,2.711,4.654)
 globe(1.09,2.139,8.105,2.982,.635)
 globe(-1.294,2.506,1.66,2.988,.618)
 })
}
function readingStreet(){
 at(0,0,0,officeAngle,()=>{
 box(-7.287,-.083,9.201,10,.16,21,stone)
 for(let j=0;j<4;j++)opposite(3.716+5.531*j,9.818,5.377,2.604,j%2?plaster:putty,false)
 tree(-6.146,0,7.516,1.077)
 at(-5,0,2,-.735,()=>special(3,()=>hill(0,84,18,41,['647d89','687898','698791'])))
 })
}
function archiveBoard(x,y,z){
 at(x,y,z,0,()=>{
 board(0,0,0,.961,1.096,.12,walnut)
 seq(6,i=>board((i-2.5)*.142,0,-.072,.138,.98,.039,i%2?wood:oak))
 for(let s of sides){
 board(s*.453,0,-.104,.073,1.101,.099,cedar)
 board(0,s*.518,-.101,.971,.069,.081,wood)
 }
 for(let i=0;i<9;i++){
 let u=(i-4.5)*.122
 q(i%2?slate:steel,[u,.619,.044],[u+.123,.619,.044],[u+.123,.516,-.333],[u,.516,-.333])
 rod([u,.619,.044],[u,.516,-.333],.015,iron)
 }
 at(-.112,.001,-.165,0,()=>{
 box(0,0,0,.555,.826,.012,white)
 for(let s of [-1,1])disk(.245*s,.377,-.016,.013,.016,claret)
 tilt(PI/2,()=>printed(13,0,.009,.295,.492,claret))
 box(0,.198,-.009,.466,.005,.003,navy)
 special(26,()=>box(0,.022,-.009,.271,.302,.004,'888888'))
 special(27,()=>{for(let j=0;j<6;j++){
  let u=-.213+(j===0?.029:0),end=j===5?.056:.215
  for(let k=0;u<end-.011;k++){
   let w=min(end-u,.013+.015*abs(sin(k*21+j*7)))
   box(u+w/2,-.17-j*.035,-.014,w,.008,.003,iron)
   u+=w+(k%4===2?.019:.009)
  }
 }})
 refine(()=>{},()=>{
  for(let s of [-1,1]){
   disk(.245*s,.377,-.034,.009,.006,red,20)
   disk(.245*s-.003,.38,-.038,.0025,.002,white)
   box(.268*s,0,-.008,.0018,.806,.002,latte)
  }
  box(0,.209,-.009,.466,.002,.003,navy)
  for(let j=0;j<10;j++)box(.092+j*.014,-.368,-.01,.009,.006,.002,claret)
 })
 pin(13,0,0,-.024,.555,.826,true)
 })
 for(let [u,v,w,h,col] of [[-.188,.089,.358,.535,linen],[.208,.264,.263,.308,putty],[.121,-.226,.387,.407,flax]]){
 if(u<0){seq(6,()=>rand());continue}
 box(u,v,-.107,w,h,.012,col)
 disk(u,v+h*.446,-.13,.014,.032,claret,7)
 box(u,v+h*.291,-.118,.54*w,.027,.005,cedar)
 for(let j=0;j<6;j++)box(u,v+h*(.136-.089*j),-.118,w*rand(.56,.856),.009,.006,slate)
 }
 })
}
function archiveBuilding(){
 const creamWall='e2c8a4',base='bba792',mortar='dca885'
 const L=-9.176,R=4.31
 const brick=(l,r,b,t)=>{
 box((l+r)/2,(b+t)/2,.004,r-l,t-b,.184,mortar)
 const n=round((t-b)/.115),dh=(t-b)/n
 for(let j=0;j<n;j++){
 for(let x=l-(j%2)*.133;x<r-.015;x+=.266){
 let p=max(l,x),e=min(r,x+.266)
 if(e-p<.02)continue
 let c=pick(['a9553e','b36245','a1583d','bf7254','a7573f','bc6544','b25c42','cb805b'])
 special(23,()=>box((p+e)/2,b+(j+.5)*dh,-.096,e-p-.018,dh-.021,rand(.027,.036),c))
 }}
 }
 box((L+R)/2,.142,2.011,R-L,.284,4.253,base)
 box((L+R)/2,1.756,4.062,R-L,3.015,.144,putty)
 for(let x of [L,R])box(x,1.518,2.031,.194,3.029,4.182,stone)
 for(let j=0;j<4;j++){
 let a=L+j*1.996,u=a+.998
 brick(a,a+1.996,.286,1.351)
 brick(a,a+1.996,2.388,2.968)
 for(let s of sides)brick(u+s*.897-.105,u+s*.897+.105,1.351,2.389)
 bars(u,1.872,-.139,1.582,1.035,10)
 for(let i=0;i<4;i++)box(u+(i-1.5)*.381,1.868,.019,.377,.986,.042,pick([glass,'71838a','788485','829295']))
 if(j===2||j===3){
 box(u,1.863,-.022,.016,.998,.015,iron)
 }
 }
 brick(-1.192,-.894,.286,2.966)
 brick(-.894,.894,2.78,2.966)
 brick(.894,2.253,.286,2.966)
 brick(2.253,R,.286,1.354);brick(2.253,R,2.389,2.966)
 bars(3.251,1.872,-.139,1.655,1.035,10)
 box(3.25,1.877,.041,1.979,1.031,.031,glass)
 for(let x of [L,L+1.996,L+3.992,L+5.988,-1.192,2.253,R]){
 box(x,1.462,-.111,.192,2.924,.267,creamWall)
 box(x,.199,-.118,.215,.396,.277,base)
 seq(14,i=>box(x+rand(-.077,.077),rand(.42,2.907),-.247,rand(.012,.044),rand(.013,.062),.006,pick([putty,stone,plaster])))
 }
 const m=(L+R)/2
 box(m,3.015,1.928,R-L+.174,.193,4.624,putty)
 box(m,3.251,-.168,R-L+.202,.469,.477,creamWall)
 box(m,3.536,-.169,R-L+.271,.109,.547,base)
 for(let x of [L+.145,-1.767,1.767,R-.146]){
 box(x,3.35,-.184,.393,.684,.538,creamWall)
 box(x,3.692,-.184,.459,.089,.591,stone)
 }
 seq(117,()=>{
 let x=rand(L+.08,R-.08),y=rand(3.067,3.472)
 box(x,y,-.409,rand(.018,.121),rand(.012,.076),.008,pick([putty,plaster,'d1b799']))
 })
 box(0,2.875,-.631,2.91,.174,1.397,creamWall)
 box(0,2.963,-.635,2.961,.046,1.454,base)
 board(0,3.409,-.513,2.857,.676,.157,bean)
 sign(0,3.409,-.596,2.793,.628,3,plaster)
 for(let s of sides)for(let t of sides)disk(1.345*s,3.405+.261*t,-.608,.021,.022,oak,6)
 greenDoor(0,.285,-.133,1.763,true)
 for(let j=0;j<3;j++){
 box(0,.048+j*.097,-1.29+j*.376,2.979-j*.159,.099,.724,base)
 box(0,.079+j*.097,-1.624+j*.376,2.98-j*.159,.034,.101,putty)
 }
 box(0,.143,-.329,2.702,.286,.521,putty)
 globe(0,2.614,-.807,2.81,.744)
 globe(-.55,2.228,1.936,2.967,.706)
 globe(-4.98,2.34,1.38,2.962,.688)
 at(-1.483,0,1.83,0,()=>{
 for(let j=-1;j<=1;j++)stacks(j*1.526,1.598,1.479,0,false)
 },.923)
 at(.723,0,2.567,0,()=>stacks(0,.801,1.339,0,true),.916)
 archiveBoard(1.565,1.774,-.178)
 bench(1.953,0,-.489,1.54,false)
 at(-1.075,.299,-.678,-.109,()=>{
 crate(0,0,0,.527,.511,.442)
 seq(5,j=>{
 board((j-2)*.085,.579,.032,.079,rand(.443,.631),.304,pick([kraft,wood,latte]))
 box((j-2)*.085,.648,-.125,.034,.076,.008,cream)
 })
 })
}
// Lane continues beyond the records office towards the hills on the left.
function archiveFront(old=false){
 seed=19760423
 at(2.958,0,1.125,.849,()=>{
 q('dfb188',[-65,0,-43],[27,0,-43],[27,0,20],[-65,0,20])
 seq(2288,i=>{
 let x=rand(-30,4.31),z=rand(-7.4,-.135),r=i<520?rand(.081,.461):rand(.025,.116),y=i<520?.004:.009
 let col=i<520?pick(['eab687','daa776','e6b47e']):pick([latte,wood,'c1936c',putty,'f1ca96'])
 q(col,[x-r,y,z],[x,y,z-.714*r],[x+r,y,z+.228*r],[x+.221*r,y,z+.957*r])
 })
 seq(137,()=>{
 let x=rand(-26,4.212)
 if(abs(x)>1.56)tuft(x,rand(-.751,-.241),rand(.427,1.207))
 })
 if(old===true)oldHall();else archiveBuilding()
 for(let j=0;j<6;j++){
 let x=-12.18-j*5.363
 at(x,0,.634+rand(-.277,.275),0,()=>cottage(5.283))
 at(x-1.99,0,-7.447+rand(-.21,.325),PI,()=>cottage(5.263))
 }
 at(-39,0,-3.454,-PI/2,()=>cottage(6.939))
 at(-16.138,0,.754,0,()=>tree(0,0,0,1.018))
 at(-9.352,0,-7.395,PI,()=>cottage(4.45))
 for(let i=0;i<70;i++)tuft(rand(-26,-8.7),rand(-7.36,-6.486),rand(.513,1.282))
 at(-9.926,0,2.637,0,()=>tree(0,0,0,1.133))
 for(let row of [[[-6.371,-1.257,5.194],[-17.892,-1.042,5.652],[-28.644,-.971,6.279],[-39.12,-1.073,6.219]],[[-10.463,-6.921,5.499],[-21.224,-6.411,5.732],[-33.992,-6.516,5.886]]]){
 row.forEach(([x,z,h],j)=>{
 at(x,0,z,PI/2,()=>pole(0,0,h,!j))
 let [X,Z,H]=j?row[j-1]:[5,z-.17,h+.73]
 for(let [u,v] of [[-.87,.15],[.423,.15],[.871,.15],[-.871,1.038]]){
 sag([x-.115,h-v,z+u],[X-.115,H-v,Z+u],.586+.094*u,shadow,1.127)
 }
 if(z>-3)sag([x,h-1.165,z],[x-6.94,h-.522,-6.491],.855,iron)
 })
 }
 })
}
function archiveHills(){at(0,0,0,-.506,landscape)}
model(archiveFront,archiveHills)
model(readingRoom,readingStreet)
if(inks.length>=246)throw Error('Palette overflow')

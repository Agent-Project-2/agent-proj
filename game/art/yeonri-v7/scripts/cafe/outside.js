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
function field(){
 box(0,-.062,0,50,.12,29,'d9a776')
 seq(1008,i=>{
 let x=rand(-8,8),z=rand(-4.4,.16),r=rand(.022,.203)
 q(pick(['c59068',latte,cream,'ba8060','e2b681']),[x-r,.004,z],[x,.004,z-.074],[x+r,.004,z-.022],[x+.03,.004,z+.046])})
 seq(50,i=>{let x=rand(-7,7);if(x>-1.86&&x<.655)return
 seq(6,()=>q(pick([leaf,moss,willow,latte]),[x,.014,-.264],[x+rand(-.139,.146),rand(.042,.191),-.281],[x+.064,.014,-.278]))})
}
function outside(){
 field()
 for(let s of sides){
 board(s*6.16,1.377,.622,3.32,2.742,1.082,plaster)
 roofTiles(s*6.244,2.6,-.248,3.44,.539,1.506,13)
 for(let j=0;j<2;j++){
 let u=s*(5.21+j*1.465)
 board(u,1.136,.049,1.212,2.266,.155,oak)
 box(u,1.683,-.047,1.032,.94,.044,glass)
 for(let k=-1;k<=1;k++)box(u+.262*k,1.683,-.091,.043,1,.071,cedar)
 board(u,1.638,-.086,1.144,.031,.072,cedar)
 for(let k=-2;k<=2;k++)board(u+.21*k,.61,-.049,.197,1.04,.083,pick([wood,oak,cedar]))
 }}
 // Front elevation, with an open sight line through each window
 box(0,1.48,3.471,9.6,3.115,.15,walnut)
 board(0,2.824,1.401,9.452,.126,3.707,cedar)
 box(0,.068,1.68,9.4,.13,3.48,oak)
 for(let s of sides)box(s*4.57,1.471,1.617,.232,2.907,3.416,plaster)
 for(let [l,r,b,t] of [[-4.64,-3.434,0,2.85],[-3.44,-2,0,1.116],[-3.44,-2,2.32,2.85],[-2,-1.727,0,2.84],[.606,1,0,2.85],[1,3.36,0,.909],[1,3.36,2.197,2.817],[3.36,4.64,0,2.85]]){
 box((l+r)/2,(b+t)/2,0,r-l,t-b,.205,plaster)
 }
 for(let x of [-4.51,-1.839,.671,4.432])board(x,1.421,-.111,.194,2.856,.213,walnut)
 board(0,2.789,-.117,9.21,.195,.243,bean)
 board(0,.073,-.106,9.17,.146,.184,tin)
 // Glazed tiles under the sills
 for(let [l,r,b,n,m] of [[-4.406,-1.933,.921,12,5],[.792,4.341,.704,17,4]]){
 for(let i=0;i<n;i++)for(let j=0;j<m;j++)box(l+(i+.5)*(r-l)/n,.153+b*(j+.5)/m,-.116,(r-l)/n-.012,b/m-.012,.042,pick([cream,plaster,chalk,'eec9a5']))
 }
 for(let i=0;i<24;i++)for(let j=0;j<15;j++){
 if(i>1&&i<22&&j>1&&j<13)continue
 box(.858+i*.115,.822+j*.114,-.157,.107,.104,.069,pick([sienna,claret,cedar,clay]))
 }
 for(let [u,w,h,y] of [[-2.718,1.458,1.236,1.709],[2.17,2.298,1.296,1.542]]){
 for(let s of sides){
 board(u+s*w/2,y,-.116,.084,h+.162,.16,cedar)
 board(u,y+s*h/2,-.12,w+.163,.083,.179,walnut)}
 board(u,y-h/2,-.172,w+.215,.076,.274,wood)
 }
 for(let i=-1;i<=1;i++)board(-2.716+i*.362,1.706,-.071,.037,1.188,.067,oak)
 for(let s of sides)board(-2.716,1.706+s*.19,-.066,1.406,.032,.077,wood)
 curtains(-2.716,.027,1.376,2.274,1.125)
 plant(-2.93,1.157,.041,.82);plant(-2.499,1.157,.066,.65,null,tin)
 rod([1.036,1.786,-.043],[3.27,1.786,-.043],.018,cream)
 cafeLace()
 // Dusty mauve French doors
 let door='a47264'
 for(let s of sides){
 let u=-.551+s*.563
 board(u,.53,-.032,1.091,.898,.123,door)
 for(let i=-2;i<=2;i++)plank(u+.178*i,.521,-.106,.169,.669,.038,pick([door,'ad7970','b58571']),true)
 for(let a of sides){
 board(u+a*.529,1.399,-.065,.09,2.642,.178,door)
 board(u,.509+a*.374,-.127,1.038,.076,.062,door)
 }
 board(u,2.341,-.073,1.117,.109,.172,cedar);board(u,1.624,-.061,.038,1.34,.075,door)
 board(u,2.562,-.061,.037,.299,.068,oak)
 board(u,.96,-.083,1.11,.095,.169,door)
 let k=-.55+s*.082
 rod([k,1.052,-.211],[k,1.352,-.211],.022,bamboo)
 for(let h of [1.061,1.342])disk(k,h,-.167,.037,.101,brass,7)
 }
 box(-.55,.068,-.298,2.698,.136,.433,'c4ad95')
 // Seating, framed landscapes and hanging globes beyond the glass
 for(let u of [-.583,2.16,-2.714]){
 lantern(u==-.583?-.238:u,2.014,.839,2.854,.704)
 picture(u,1.563,3.316,.998,.671)
 for(let s of sides)at(u+s*.609,.223,.976,s*PI/2,()=>booth(0,0,1.045,0,false))
 cyl(u,.513,1,.041,.797,iron);cyl(u,.921,1,.431,.042,cream)
 silverpot(u+.084,.944,.946,.881);cup(u-.122,.941,.92)
 }
 plant(.451,.134,1.881,1.741)
 plant(3.011,.143,1.81,1.914)
 roofTiles(0,2.906,-.537,9.586,1.028,2.217,32)
 roofTiles(2.105,2.43,-.719,3.021,.387,.721,11)
 for(let s of sides)rod([2.11+1.42*s,2.032,-.104],[2.11+1.42*s,2.369,-.614],.053,oak)
 board(-.416,2.997,-.676,2.702,.773,.114,bean)
 sign(-.416,2.997,-.739,2.635,.703,0,plaster)
 for(let s of sides)for(let t of sides)disk(-.416+1.272*s,2.997+.31*t,-.759,.028,.023,oak,8)
 // Letterbox, meter, bicycle and flowers
 special(1,()=>box(-3.994,1.731,-.184,.373,.454,.196,red));box(-3.994,1.974,-.214,.43,.084,.267,red)
 box(-3.994,1.849,-.296,.276,.037,.031,bean);sign(-3.994,1.694,-.286,.305,.124,1,red)
 box(4.117,1.899,-.192,.233,.269,.153,tin);box(4.117,1.961,-.274,.124,.051,.032,glass)
 rod([4.117,1.888,-.143],[4.117,2.722,-.143],.021,steel)
 bike(-3.825,-.547)
 plant(3.737,.011,-.409,1.157,berry,plaster);plant(4.181,.009,-.772,.77,brass,steel)
}
function backdrop(){
 special(3,()=>{
 for(let j=0;j<3;j++){
 let last=[]
 for(let i=0;i<20;i++){
 let row=[]
 for(let l=0;l<77;l++){
 let x=(l-38)*1.36,z=24+j*16+i*1.415,y=(10.11+3.16*j+3.425*cos(x*.167+j*2))*sin(PI*i/20)+rand(-.295,.295)
 let p=P(x,y,z);row.push(p)
 if(i&&l){
 let c=pick([leaf,moss,'828747','6b8241','536c48'])
 face(c,p,last[l],last[l-1]);face(c,p,last[l-1],row[l-1])
 if(rand()<.42&&i<12)oval(x,y+.157,z,.739,rand(.326,.652),.649,c,5,3)
 }
 }last=row
 }}
 })
 special(4,()=>{
 for(let i=0;i<9;i++){
 let x=(i-4)*26,z=rand(103,125)
 seq(39,()=>{let t=rand(-1,1),r=rand(1.738,3.241)
 oval(x+16*t,25+(1-t*t)*rand(1.12,6.63),z+rand(-3,3),r*1.51,r,r,white,8,5)})}
 })
 for(let s of sides)tree(8.76*s,0,3.044,1.15)
}

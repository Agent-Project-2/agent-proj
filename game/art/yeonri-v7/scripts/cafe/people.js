function softenFigure(begin){
 const groups=new Map()
 for(let j=begin;j<head;j+=11){
  const key=[round(V[j]*1e5),round(V[j+1]*1e5),round(V[j+2]*1e5),V[j+6]].join(',')
  if(!groups.has(key))groups.set(key,[])
  groups.get(key).push(j)
 }
 for(const group of groups.values()){
  const normals=group.map(j=>Array.from(V.subarray(j+3,j+6)))
  group.forEach((j,i)=>{
   const n=normals[i]
   let sum=[0,0,0]
   for(const b of normals)if(n[0]*b[0]+n[1]*b[1]+n[2]*b[2]>.36)sum=add(sum,b)
   if(Math.hypot(...sum)>.01)V.set(unit(sum),j+3)
  })
 }
}
// Sweep one continuous sleeve, rounding the bend rather than stacking separate joints.
function sleeve(a,b,c,col){
 const blend=(u,v,t)=>add(mul(u,1-t),mul(v,t))
 const start=blend(a,b,.69),end=blend(b,c,.27)
 const rows=[[blend(a,b,-.17),.031],[blend(a,b,-.1),.061],[a,.079],[blend(a,b,.28),.078],[start,.062]]
 for(let i=1;i<=6;i++){
  const t=i/6
  rows.push([blend(blend(start,b,t),blend(b,end,t),t),.062-.004*t])
 }
 rows.push([blend(b,c,.54),.057],[blend(b,c,.83),.049],[c,.042])
 let prev
 rows.forEach(([p,r],i)=>{
  const axis=unit(sub(rows[min(i+1,rows.length-1)][0],rows[max(i-1,0)][0]))
  const u=unit(cross(axis,[1,0,0])),v=cross(axis,u)
  const row=Array.from({length:16},(_,j)=>add(p,add(mul(u,r*cos(T*j/16)),mul(v,r*sin(T*j/16)))))
  if(prev)row.forEach((pt,j)=>{let k=(j+1)%16;q(col,prev[j],prev[k],row[k],pt)})
  prev=row
 })
}
// Local -Z is forward. Hips anchor both standing and seated poses.
function figure(x,y,z,a,k,style){
 const begin=head
 at(x,y,z,a,()=>{
 const {sit=false,dress=false,shirt=linen,pants=navy,hat,bag,tie,pose,turn=0,hair='30252a',skin='edb381',scarf}=style
 const H=sit?0:.902
 const wool='463b44'
 at(0,H,0,0,()=>{
 for(const s of sides){
 const hip=[s*.092,0,0], knee=[s*.112,sit?-.013:-.417,sit?-.403:s*.117-.024],ankle=[s*.12,sit?-.487:-.814,sit?-.423:s*.19]
 if(!dress)rod(hip,knee,.103,pants,.086,16)
 rod(knee,ankle,dress?.058:.082,dress?skin:pants,dress?.031:.072,16)
 const [u,v,w]=ankle
 oval(u,v-.034,w-.047,.063,.051,.133,dress?bean:black,10)
 oval(u,v-.067,w-.049,.066,.017,.135,dark)
 if(!dress) cyl(u,v+.049,w,.074,.031,pants)
 }
 if(dress){
 const skirt=sit?[[0,-.166,-.443,.183,.083],[0,-.074,-.246,.203,.287],[0,.075,-.208,.192,.277],[0,.144,0,.154,.116]]:
 [[0,-.553,0,.27,.213],[0,-.49,0,.261,.202],[0,-.014,0,.193,.145],[0,.14,0,.146,.113]]
 loft(pants,skirt,16)
 if(!sit)for(let j=0;j<12;j++){
 const b=T*j/12
 rod([.19*sin(b),-.03,-.14*cos(b)],[.267*sin(b),-.547,-.21*cos(b)],.004,pants,.018)
 }
 }else loft(pants,[[0,-.055,0,.184,.119],[0,.086,0,.178,.129],[0,.122,0,.154,.115]],12)
 const lean=sit?-.068:-.018
 loft(shirt,[[0,.109,0,.162,.119],[0,.161,0,.17,.128],[0,.212,0,.151,.11],[0,.32,lean*.57,.183,.137],[0,.385,lean*.78,.194,.135],
 [0,.414,lean*.88,.203,.125],[0,.441,lean,.197,.114],[0,.462,lean,.175,.103],
 [0,.479,lean,.134,.094],[0,.499,lean,.093,.08],[0,.511,lean,.073,.07]],24)
 cyl(0,.108,0,.162,.028,bean,.166,12)
 cyl(0,.533,lean,.059,.147,skin)
 for(const s of sides){
 q(white,[s*.105,.492,lean-.073],[0,.492,lean-.124],[s*.06,.424,lean-.139])
 const shoulder=[s*.179,.407,lean],elbow=[s*.224,sit?(dress?.26:.301):.158,sit?-.217:s*.078],hand=sit?[s*.158,dress?.237:.322,dress?-.415:-.529]:pose==='shop'?[s*.146,.15,-.314]:[s*.235,-.096,s*.126-.042]
 sleeve(shoulder,elbow,hand,shirt)
 rod(add(mul(elbow,.14),mul(hand,.86)),hand,.049,white,.045)
 oval(hand[0],hand[1]-(sit?0:.038),hand[2]-(sit?.043:0),.038,sit?.032:.069,sit?.073:.041,skin)
 if(s===1&&bag){
 const [u,v,w]=hand
 path([[u,v-.17,w-.105],[u,v-.04,w-.056],[u,v-.04,w+.055],[u,v-.17,w+.105]],.013,bean)
 if(bag==='case'){
 box(u,v-.263,w,.106,.239,.363,bean);box(u+.054,v-.227,w,.014,.122,.352,walnut)
 box(u+.066,v-.289,w,.015,.046,.046,brass)
 }else{
 cyl(u,v-.231,w,.126,.171,oak,.174,12)
 for(let j=0;j<5;j++)cyl(u,v-.308+.04*j,w,.137+j*.011,.014,bamboo)
 for(let j=0;j<6;j++)oval(u+.092*cos(j),v-.148,w+.092*sin(j),.049,.052,.047,j%2?leaf:honey)
 }
 }
 }
 if(tie)path([[0,.493,lean-.127],[0,.391,lean-.144],[0,.202,-.14]],.024,tie)
 if(scarf){cyl(0,.51,lean,.104,.057,scarf);rod([0,.498,lean-.106],[.098,.367,lean-.144],.033,scarf,.047)}
 at(0,.555,lean-.016,turn,()=>{
 // Smooth, unmarked face with a continuous jaw and no facial features.
 loft(skin,[[0,.017,-.051,.035,.042],[0,.033,-.043,.062,.066],[0,.057,-.026,.081,.089],[0,.148,0,.099,.112],[0,.208,0,.09,.095]],20)
 oval(0,.182,.013,.112,.107,.123,hair,20,10)
 oval(0,.128,.061,.103,.119,.086,hair,16,8)
 for(const s of sides)oval(s*.091,.137,.004,.022,.071,.063,hair)
 if(dress){
 oval(0,.122,.134,.083,.077,.084,hair)
 for(const s of sides)oval(s*.078,.196,-.07,.055,.051,.063,hair)
 oval(-.028,.222,-.096,.089,.048,.046,hair)
 if(sit)for(const s of sides)oval(s*.105,.079,-.021,.013,.017,.013,cream)
 }else oval(-.024,.222,-.079,.098,.047,.053,hair)
 if(hat){
 const straw=hat===bamboo
 cyl(0,.209,0,straw?.213:.155,.018,hat,straw?.185:.164,16)
 cyl(0,.268,0,.123,.114,hat,.099,14)
 cyl(0,.236,0,.126,.035,bean,.122,14)
 }
 })
 })
 },k)
 softenFigure(begin)
 for(let i=begin+7;i<head;i+=11)V[i]=28
}
function cafeGuests(){
 figure(-2.21,.51,2.48,PI+.25,.98,{sit:true,shirt:'786659',pants:iron,tie:claret,turn:.15})
 figure(-1.79,.581,3.926,.18,1,{sit:true,dress:true,shirt:'e7bc85',pants:teal,scarf:'ac423a',turn:.09})
 cup(-1.995,.788,3.465,.97)
}
function streetPeople(){
 figure(-.985,0,6.93,-.37,1.036,{hat:bamboo,shirt:linen,pants:navy,bag:'basket',turn:-.23})
 figure(1.13,0,7.41,-2.05,.967,{dress:true,shirt:'eac395',pants:'36645d',bag:'basket',turn:.29})
 figure(2.78,0,5.87,-1.76,1,{shirt:'b2997b',pants:iron,bag:'case',hat:slate,turn:.26})
 figure(-1.31,0,12.24,1.87,.94,{dress:true,shirt:'bf695a',pants:indigo,pose:'shop'})
 figure(.04,0,11.47,PI+.24,1.012,{shirt:tin,pants:walnut,hat:slate})
 figure(-.71,0,17.73,-.32,.951,{dress:true,shirt:linen,pants:claret,bag:'basket'})
 figure(2.18,0,12.72,-1.42,1.02,{shirt:'9eaa80',pants:denim,pose:'shop'})
}


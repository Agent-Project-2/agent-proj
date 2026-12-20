// Alley coordinates in metres. Y is up, Z is down the street.
const PI=Math.PI,T=2*PI,{sin,cos,sqrt,abs,min,max,floor,round}=Math
let seed=838
function rand(a=0,b=1){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return a+(b-a)*seed/4294967296}
const pick=a=>a[floor(rand(0,a.length))], seq=(n,f)=>{for(let i=0;i<n;i++)f(i)}
const inks=[],ids={}
function ink(hex){if(typeof hex=='number')return hex
 if(ids[hex]!=null)return ids[hex]
 ids[hex]=inks.length;inks.push(hex);return inks.length-1}
// Main swatches are the sunlit end of each three-tone ramp
const shadow='3a3040',dark='272436',black='211f2c',iron='494453',steel='847880',tin='b1a59a',brass='f7b85c',gold='ffdc88',white='fff2d9',cream='ffe4b3',red='c54c38',teal='3b7777',navy='384059',indigo='515875',clay='ac5b40',oak='a86440',cedar='864634',pine='643632',wood='bd7951',honey='dc985a',bamboo='e7aa69',chalk='f6cf9b',glass='637584',moss='6e8945'
let V=new Float32Array(42000000),head=0,ox=0,oy=0,oz=0,C=1,S=0,scale=1,mode=0,shade=0
function at(x,y,z,a,f,k=1){
 let old=[ox,oy,oz,C,S,scale];[ox,oy,oz]=P(x,y,z)
 let c=cos(a),s=sin(a);[C,S]=[c*C-s*S,s*C+c*S];scale*=k
 f();[ox,oy,oz,C,S,scale]=old
}
let P=(x,y,z)=>[ox+scale*(C*x+S*z),oy+y*scale,oz+scale*(C*z-S*x)]
const add=(a,b)=>a.map((v,i)=>v+b[i]),sub=(a,b)=>a.map((v,i)=>v-b[i]),mul=(a,k)=>a.map(v=>v*k)
const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x],unit=a=>mul(a,1/(Math.hypot(...a)||1))
function vert(p,n,k,u=0,v=0){
 if(head+11>=V.length){let tmp=new Float32Array(V.length*2);tmp.set(V);V=tmp}
 V[head++]=p[0];V[head++]=p[1];V[head++]=p[2];V[head++]=n[0];V[head++]=n[1];V[head++]=n[2];V[head++]=k;V[head++]=mode;V[head++]=shade;V[head++]=u;V[head++]=v
}
function face(h,a,b,c,d){
 const n=unit(cross(sub(b,a),sub(c,a))), k=ink(h)
 vert(a,n,k,0,0);vert(b,n,k,1,0);vert(c,n,k,1,1)
 if(d){vert(a,n,k,0,0);vert(c,n,k,1,1);vert(d,n,k,0,1)}
}
function q(h,...points){face(h,...points.map(p=>P(...p)))}
function prism(h,a,b,c,d,e,f,g,i){
 face(h,a,b,c,d);face(h,f,e,i,g);face(h,e,a,d,i);face(h,b,f,g,c);face(h,d,c,g,i);face(h,e,f,b,a)
}
function box(x,y,z,w,h,d,col){
 let l=x-w/2,r=x+w/2,b=y-h/2,t=y+h/2,f=z-d/2,k=z+d/2
 prism(col,P(l,t,f),P(r,t,f),P(r,b,f),P(l,b,f),P(l,t,k),P(r,t,k),P(r,b,k),P(l,b,k))
}
function rod(a,b,r,col,t=r,N=7){
 const A=P(...a),B=P(...b),v=unit(sub(B,A)),u=unit(cross(v,abs(v[1])<.95?[0,1,0]:[0,0,1])),w=cross(v,u)
 let p,l
 for(let i=0;i<=N;i++){
  const c=mul(add(mul(u,cos(i*T/N)),mul(w,sin(i*T/N))),scale),m=add(A,mul(c,r)),n=add(B,mul(c,t))
  if(i){face(col,p,l,n,m);face(col,A,p,m);face(col,B,n,l)}p=m;l=n
 }
}
function cyl(x,y,z,r,h,col,t=r,N=10){rod([x,y-h/2,z],[x,y+h/2,z],r,col,t,N)}
function disk(x,y,z,r,d,col,N=16){rod([x,y,z+d/2],[x,y,z-d/2],r,col,r,N)}
function loft(col,rings,N=9,cap=true){
 let a
 for(let [x,y,z,w,d=w] of rings){
 let b=[]
 for(let i=0;i<N;i++) b.push(P(x+w*sin(T*i/N),y,z-d*cos(T*i/N)))
 if(a)for(let i=0;i<N;i++){let j=(i+1)%N;face(col,a[i],a[j],b[j],b[i])}
 if(cap&&(!a||y==rings[rings.length-1][1]))for(let i=1;i<N-1;i++)face(col,b[0],b[i],b[i+1])
 a=b
 }}
function oval(x,y,z,w,h,d,col,N=8,M=5){
 const rings=[];for(let i=0;i<=M;i++){let a=PI*(i/M-.5);rings.push([x,y+h*sin(a),z,w*cos(a),d*cos(a)])}
 loft(col,rings,N,false)
}
function special(m,f){let tmp=mode;mode=m;f();mode=tmp}
function bias(s,f){let tmp=shade;shade=s;f();shade=tmp}
function sign(x,y,z,w,h,id,col=chalk){
 special(10+id,()=>q(col,[x-w/2,y+h/2,z],[x+w/2,y+h/2,z],[x+w/2,y-h/2,z],[x-w/2,y-h/2,z]))
}
// Clip-space line quads keep utility cables at least one source pixel wide.
function wire(a,b,c,r=1.22){
 a=P(...a);b=P(...b);const k=ink(c)
 special(5,()=>{for(let [p,s,d] of [[a,-1,0],[a,1,0],[b,1,1],[a,-1,0],[b,1,1],[b,-1,1]])vert(p,sub(b,a),k,s*r,d)})
}
function sag(a,b,h,col,r=1.16,N=16){
 let p=a;for(let i=1;i<=N;i++){let t=i/N,v=add(a,mul(sub(b,a),t));v[1]-=4*h*t*(1-t);wire(p,v,col,r);p=v}
}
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
const plaster='ffe7c0',rose='b66d58',bean='59312a',claret='97382f',sienna='964d33',slate='65565b',willow='a9b458',leaf='507144',lemon='ffe498',peach='ffd69d',porcelain='fff9dc',latte='d3a771',walnut='71392a',lettuce='759851',berry='f99898',denim='294360',azure='758faa',linen='ffebcf',tile='cc8a61'
const sides=[-1,1],board=(...a)=>special(7,()=>box(...a))
function beam(x,y,z,w,h,d,c=cedar){board(x,y,z,w,h,d,c)}
function path(points,r,c){for(let i=1;i<points.length;i++)rod(points[i-1],points[i],r,c,r,6)}
function ring(x,y,z,r,t,c,n=20,aspect=1){
 let p=i=>[x+r*cos(T*i/n),y+aspect*r*sin(T*i/n),z]
 seq(n,i=>rod(p(i),p(i+1),t,c,t,5))
}
function plant(x,y,z,k=1,bloom=null,base=latte){
 at(x,y,z,rand(-.19,.19),()=>{
 cyl(0,.15,0,.128,.3,base,.181,11);cyl(0,.285,0,.201,.048,base,.2,12);cyl(0,.315,0,.177,.01,bean)
 cyl(0,.248,0,.181,.02,pick([teal,oak,cedar]))
 for(let i=0;i<18;i++){
 let a=2.399*i,d=rand(.17,.39),h=rand(.393,.791)-.26*d,c=pick([moss,lettuce,willow,leaf,'40583d'])
 let f=[.05*cos(a),.312,.05*sin(a)],b=[.69*d*cos(a),h,.69*d*sin(a)],end=[d*cos(a),h-rand(.02,.165),d*sin(a)],u=[-.078*sin(a),-.025,.078*cos(a)]
 rod(f,b,.009,leaf,.007,4)
 let l=add(b,u),r=sub(b,u),v=add(b,[0,.036,0])
 q(c,f,l,v);q(c,f,v,r);q(c,l,end,v);q(c,v,end,r)
 }
 if(bloom)seq(7,i=>{
 let a=2.4*i,p=[.235*cos(a),rand(.667,.97),.187*sin(a)]
 rod([0,.32,0],p,.013,leaf,.009,5)
 seq(6,j=>{let [a,b,c]=add(p,[.062*sin(j*1.047),.053*cos(j*1.047),rand(-.03,.03)])
 oval(a,b,c,.052,.047,.061,j%3?bloom:pick([porcelain,'ffb891']),6,3)})
 oval(...add(p,[0,0,-.058]),.035,.035,.035,brass,6,3)
 })
 },k)
}
function lantern(x,y,z,top=2.98,k=1){
 special(21,()=>{
rod([x,y,z],[x,top,z],.013,black,.017,6)
 cyl(x,top-.034,z,.044,.079,bean,.097)
 })
 at(x,y,z,0,()=>{
 special(21,()=>{
cyl(0,.154,0,.108,.117,cedar,.055);cyl(0,.166,0,.108,.036,brass)
 })
 special(2,()=>loft('dd8842',[[0,-.144,0,.101],[0,-.108,0,.193],[0,-.033,0,.243],[0,.053,0,.23],[0,.113,0,.16],[0,.141,0,.087]],16))
 special(6,()=>{cyl(0,-.14,0,.123,.02,lemon);oval(0,-.146,0,.048,.026,.048,white);oval(-.016,-.018,-.239,.024,.041,.013,white)})
 },k)
}
// Fabric coordinates run from the outside seam to the free edge and from rail to hem.
const clothRanges=[]
function linenMesh(cols,rows,style,shape){
 const start=head/11
 special(style,()=>{
  const grid=[]
  for(let j=0;j<=rows;j++){
   const row=[]
   for(let i=0;i<=cols;i++){
    let u=i/cols,v=j/rows
    row.push({p:P(...shape(u,v)),u,v})
   }
   grid.push(row)
  }
  const k=ink(linen)
  for(let j=0;j<=rows;j++)for(let i=0;i<=cols;i++){
   const row=grid[j]
   row[i].n=unit(cross(sub(row[min(i+1,cols)].p,row[max(0,i-1)].p),
   sub(grid[min(rows,j+1)][i].p,grid[max(0,j-1)][i].p)))
  }
  const emit=({p,n,u,v})=>vert(p,n,k,u,v)
  for(let j=1;j<=rows;j++)for(let i=1;i<=cols;i++){
   let a=grid[j-1][i-1],b=grid[j-1][i],c=grid[j][i],d=grid[j][i-1]
   emit(a);emit(b);emit(c);emit(a);emit(c);emit(d)
  }
 })
 clothRanges.push([start,head/11])
}
function curtains(x,z,w,y,h){
 rod([x-w*.522,y+.037,z],[x+w*.522,y+.037,z],.018,cedar)
 for(let s of sides){
  const panel=(u,t)=>{
    const waist=.644, f=t/waist, g=(t-waist)/(1-waist)
    const spread=t<waist?.321-.231*Math.pow(f,1.84):.09+.112*(1-Math.pow(1-g,1.47))
    const a=T*(4.72*u+.14*sin(7.6*u)*sin(3.14159*t)+.034*s)
    const depth=(.015+.023*min(1,abs(t-waist)*3.5))*min(w/2.26,1)
    const swag=.042*sin(t*PI)*sin(PI*u)
    return [x+s*w*(.498-spread*u-.013*sin(PI*t)),y-h*t-swag-.009*sin(a)*t,
       z-.028-.048*sin(t*PI)-depth*(cos(a)+.16*sin(2*a))]
  }
  linenMesh(60,32,19,panel)
  for(let j=0;j<7;j++){
   let [a,b,c]=panel(j/6,0)
   ring(a,y+.028,z,.029,.007,latte,8,1.27)
   rod([a,b-.014,c],[a,b+.014,z],.009,linen)
  }
  let [a,b,c]=panel(0,.644),[d,e,f]=panel(1,.644)
  let m=[(a+d)/2,b-.027,z-.118]
  path([[a,b,z-.079],m,[d,e+.006,z-.092]],.021,latte)
  path([[a,b+.015,z-.08],add(m,[0,.015,-.009]),[d,e+.021,z-.092]],.009,cream)
  const knot=[a+.155*(d-a),b-.015,z-.118]
  oval(...knot,.026,.029,.021,honey)
  wire(knot,add(knot,[s*.027,-.09,-.004]),latte,1)
  cyl(knot[0]+s*.027,b-.126,knot[2],.02,.057,bamboo,.008)
 }
}
function cafeLace(){
 linenMesh(121,10,20,(u,v)=>[1.067+u*2.206,1.776-v*(.324+.065*Math.pow(sin(PI*11*u),2)), -.032-.013*cos(T*22*u)])
 for(let i=0;i<=11;i++)ring(1.067+i*.2,1.786,-.042,.026,.006,linen,7)
}
function vase(x,y,z,k,bloom=berry){
 at(x,y,z,0,()=>{
 loft(white,[[0,0,0,.057],[0,.043,0,.085],[0,.136,0,.094],[0,.173,0,.049],[0,.2,0,.055]],10)
 cyl(0,.162,0,.065,.019,teal)
 seq(9,i=>{let a=T*i/9,p=[.118*cos(a),rand(.3,.459),.083*sin(a)]
 rod([0,.179,0],p,.008,leaf,.006,4)
 oval(...p,.052,.049,.054,pick([bloom,bloom,'ffd19c']),6,4)
 oval(...add(p,[.01,0,-.038]),.021,.022,.024,brass,6,3)
 q(lettuce,[0,.204,0],[.16*cos(a),.314,.18*sin(a)],[.057*cos(a+.6),.27,.066*sin(a+.6)])})
 },k)
}
function cup(x,y,z,k=1,c=white){
 at(x,y,z,0,()=>{
 cyl(0,.011,0,.091,.02,c,.112)
 cyl(0,.074,0,.054,.111,c,.084)
 cyl(0,.132,0,.07,.008,bean)
 ring(.088,.079,0,.036,.009,c,9)
 },k)
}
function silverpot(x,y,z,k=1){
 at(x,y,z,0,()=>{
 loft(tin,[[0,.006,0,.074],[0,.033,0,.099],[0,.187,0,.089],[0,.213,0,.062]],12)
 cyl(0,.212,0,.098,.023,white,.066);cyl(0,.24,0,.021,.052,honey)
 ring(.112,.129,0,.046,.012,tin,10,1.56)
 rod([-.067,.064,0],[-.148,.183,0],.032,tin,.019)
 box(-.032,.127,-.091,.02,.145,.006,white)
 },k)
}
function booth(x,z,w,a,detail=true){
 at(x,0,z,a,()=>{
 board(0,.115,0,w-.108,.181,.54,bean)
 special(detail?8:7,()=>{
 box(0,.299,0,w,.321,.664,cedar)
 box(0,.464,-.053,w+.02,.104,.61,rose)
 box(0,.735,.239,w,.585,.193,sienna)
 rod([-w/2,1.024,.239],[w/2,1.024,.239],.1,sienna,.1,10)
 })
 for(let s of sides){
 if(detail){
 special(9,()=>{let u=s*w*.246
 box(u,1.126,.237,w*.414,.022,.221,linen)
 box(u,.982,.12,w*.414,.309,.028,linen)
 seq(10,i=>disk(u+w*.041*(i-4.5),.829,.113,w*.024,.025,linen,6))
 box(u,1.004,.351,w*.414,.249,.02,linen)
 })
 }else seq(5,i=>box(s*w*(i+.5)/10,.747,.134,.019,.554,.014,wood))
 }
 })
}
function teaTable(x,z,w=1.42,d=.65){
 box(x,.047,z,w*.724,.054,.46,bean)
 for(let s of sides)box(x+s*w*.295,.383,z,.073,.704,.079,iron)
 board(x,.72,z,w,.067,d,oak)
 board(x,.763,z,w+.04,.035,d+.021,wood)
}
function picture(x,y,z,w=.87,h=.596){
 board(x,y,z,w,h,.065,pine);box(x,y,z-.038,w-.054,h-.058,.023,bamboo)
 box(x,y,z-.055,w-.103,h-.105,.022,cream)
 at(x,y,z-.07,0,()=>{
 let a=w*.414,b=h*.374
 box(0,0,0,a*2,b*2,.007,azure)
 disk(a*.29,b*.46,-.007,b*.209,.005,gold,11)
 q(teal,[-a,-b,-.018],[-a*.326,b*.59,-.018],[a*.64,-b,-.018])
 q(leaf,[-a*.35,-b,-.02],[a*.6,b*.325,-.02],[a,-b*.2,-.02],[a,-b,-.02])
 box(0,-.79*b,-.029,2*a,.4*b,.008,willow)
 })
}
// Soft normals on overlapping volumes, with a separate vertex value for
// height above the cloud base or exposure within the crown.
function lobe(x,y,z,w,h,d,c,exposure,N=8,M=5){
 const id=ink(c)
 const pt=(i,j)=>{
   const a=i*T/N,b=PI*(j/M-.5),u=sin(a)*cos(b),v=sin(b),s=-cos(a)*cos(b)
   const norm=unit([C*u/w+S*s/d,v/h,C*s/d-S*u/w])
   return [P(x+u*w,y+v*h,z+s*d),norm,id,exposure,v]
 }
 let last=[]
 for(let j=0;j<=M;j++){
   const row=[]
   for(let i=0;i<=N;i++){
    const p=pt(i,j)
    row.push(p)
    if(i&&j){
     if(j>1){vert(...last[i-1]);vert(...last[i]);vert(...p)}
     if(j<M){vert(...last[i-1]);vert(...p);vert(...row[i-1])}
    }
   }
   last=row
 }
}
function tree(x,y,z,k){
 at(x,y,z,rand(-.31,.33),()=>{
 const bark='624839'
 const trunk=[[0,0,0],[.042,.55,-.018],[-.074,1.13,.05],[.041,1.694,.014],[.031,2.149,.116],[-.144,2.924,.117]]
 for(let i=0;i<5;i++)rod(trunk[i],trunk[i+1],.164-i*.025,bark,.126-i*.024,7)
 for(let i=0;i<6;i++)rod([.368*cos(i),.009,.368*sin(i)],trunk[1],.041,bark,.113,5)
 for(let i=0;i<19;i++){
   const a=i*2.4+rand(-.25,.25),u=cos(a),v=sin(a),r=rand(.884,1.458)*(1-.63*(i/19)**2)
   const root=trunk[2+floor(i/7)],mid=[.55*r*u,root[1]+rand(.314,.665),.55*r*v]
   const crown=[r*u,2.285+1.115*i/19+rand(-.211,.271),r*v]
   rod(root,mid,.052,bark,.038,6);rod(mid,crown,.038,bark,.019,5)
   for(let j=0;j<5;j++){
     let t=j*2.411+a,b=rand(.211,.543)
     let point=add(crown,[b*cos(t),rand(-.234,.224),b*sin(t)])
     rod(mid,point,.019,bark,.009,4)
     special(22,()=>{
       let h=rand(.204,.386),light=(point[1]-2.2)*.47-.19*point[0]-.08*point[2]
       lobe(...point,h*1.36,h,h*1.16,leaf,light,7,4)
       for(let n=0;n<7;n++){
         let f=rand(-.691,1.041),alpha=n*2.4
         let tip=add(point,[h*1.27*cos(alpha),f*h,1.13*h*sin(alpha)])
         let m=rand(.063,.169)
         lobe(...tip,m*1.275,m,m*1.17,leaf,light+.14*f,5,3)
       }
     })
   }
 }
 },k)
}

function tilt(angle,f){
 const old=P,c=cos(angle),s=sin(angle)
 P=(x,y,z)=>old(x,y*c+z*s,z*c-y*s)
 try{f()}finally{P=old}
}

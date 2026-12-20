// Compact blocks of nearby, opaque triangles, in scene coordinates.
// Geometry is sampled once before the original upload buffer is released.
const sight=[]
for(const [j,scene] of scenes.entries()){
 const ids=Object.keys(anchors).filter(i=>evidence[i][0]===(sceneBase===0&&j>=5?j+3:sceneBase+j))
 if(!ids.length)continue
 const ext=ids.map(i=>anchors[i]),edges=[0,1,2].map(k=>ext.map(p=>p[k]))
 const lo=[min(-4,...edges[0]),min(.5,...edges[1]),-10],hi=[max(4,...edges[0]),max(2.6,...edges[1]),max(3,...edges[2])]
 const blocks=sight[j]=[]
 let block
 segment(scene.start,scene.start+scene.near,[false,(a,n)=>{
 for(let t=a*11;t<(a+n)*11;t+=33){
  if(V[t+7]===5)continue
  let x=V[t],y=V[t+1],z=V[t+2],u=V[t+11],v=V[t+12],w=V[t+13],p=V[t+22],q=V[t+23],r=V[t+24]
  if(min(x,u,p)>hi[0]||max(x,u,p)<lo[0]||min(y,v,q)>hi[1]||max(y,v,q)<lo[1]||min(z,w,r)>hi[2]||max(z,w,r)<lo[2])continue
  if(!block||block.n===288){
   block={data:new Float32Array(288),n:0,l:[Infinity,Infinity,Infinity],h:[-Infinity,-Infinity,-Infinity]}
   blocks.push(block)
  }
  block.data.set([x,y,z,u-x,v-y,w-z,p-x,q-y,r-z],block.n);block.n+=9
  for(let k=0;k<3;k++){
   block.l[k]=min(block.l[k],V[t+k],V[t+k+11],V[t+k+22])
   block.h[k]=max(block.h[k],V[t+k],V[t+k+11],V[t+k+22])
  }
 }
 }])
}
function obstructed(j,eye,target,id){
 let ray=sub(target,eye),dist=Math.hypot(...ray)
 let stop=1-(id<8?.09:id==11?.22:.12)/dist
 let [x,y,z]=ray
 for(let block of sight[j]||[]){
  let from=.1/dist,to=stop
  for(let k=0;k<3;k++){
   let inv=1/(ray[k]||1e-10),a=(block.l[k]-eye[k])*inv,b=(block.h[k]-eye[k])*inv
   from=max(from,min(a,b));to=min(to,max(a,b))
   if(from>to)break
  }
  if(from>to)continue
  let v=block.data
  for(let m=0;m<block.n;m+=9){
   let ax=v[m+3],ay=v[m+4],az=v[m+5],bx=v[m+6],by=v[m+7],bz=v[m+8]
   let px=y*bz-z*by,py=z*bx-x*bz,pz=x*by-y*bx,det=ax*px+ay*py+az*pz
   if(abs(det)<1e-8)continue
   let tx=eye[0]-v[m],ty=eye[1]-v[m+1],tz=eye[2]-v[m+2]
   let u=(tx*px+ty*py+tz*pz)/det
   if(u<0||u>1)continue
   let qx=ty*az-tz*ay,qy=tz*ax-tx*az,qz=tx*ay-ty*ax
   let b=(x*qx+y*qy+z*qz)/det
   if(b<0||u+b>1)continue
   let t=(bx*qx+by*qy+bz*qz)/det
   if(t>.1/dist&&t<stop)return true
  }
 }
 return false
}

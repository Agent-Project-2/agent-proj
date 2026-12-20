 let pitch=0
 if(pose&&zoom.amount>0){
  c=pose.c;s=pose.s;pitch=pose.pitch
 }else if(zoom.amount>0){
  const i=zoom.id,k=zoom.amount,target=anchors[i].slice()
  if(i===8||i===10)target[0]+=(i===8?.076:.091)*k
  const [dist,endPitch,endYaw]=({
   8:[1.16,.841,-.218],9:[1.02,0,0],10:[.846,.822,-.155],11:[2.63,.21,.114],
   12:[.75,1.32,.891],13:[1.62,0,.849],14:[.94,1.315,angles[i]],15:[.59,1.26,angles[i]],16:[.94,1.315,angles[i]],17:[.694,1.32,angles[i]],18:[1.067,1.06,angles[i]],19:[.86,1.1,.08],20:[.8,1.25,.08],21:[.91,.82,.08]
  })[i]||[i===6?.581:.894,1.315,angles[i]]
  const [x,y,z]=sub(target,eye),h=Math.hypot(x,z),len=Math.hypot(h,y)
  const az=Math.atan2(x,z),elev=Math.atan2(-y,h)
  const r=len*Math.pow(dist/len,k),orbit=az+(endYaw-az)*k
  const tiltAngle=elev+(endPitch-elev)*k
  const transition=1-(1-k)**3
  pitch=elev*transition+(endPitch-elev)*k
  let turn=a+(az-a)*transition+(endYaw-az)*k
  c=cos(turn);s=sin(turn)
  eye[0]=target[0]-r*cos(tiltAngle)*sin(orbit)
  eye[1]=target[1]+r*sin(tiltAngle)
  eye[2]=target[2]-r*cos(tiltAngle)*cos(orbit)
  shift=shift.map((v,j)=>(v+offset[j])*(1-transition));offset=[0,0]
 }
 if(!pose&&zoom.amount>0){
  if(zoom.slide){
   const {origin:v,f}=zoom.slide
   for(let j=0;j<3;j++)eye[j]=v.eye[j]+(eye[j]-v.eye[j])*f
   eye[1]+=Math.min(.31,Math.abs(eye[0]-v.eye[0])*.19)*Math.sin(Math.PI*f)
   pitch=v.pitch+(pitch-v.pitch)*f
   let turn=Math.atan2(s,c)-v.turn
   turn=v.turn+Math.atan2(sin(turn),cos(turn))*f
   c=cos(turn);s=sin(turn)
  }
  zoom.camera={eye:eye.slice(),pitch,turn:Math.atan2(s,c)}
 }
 let cp=cos(pitch),sp=sin(pitch)
 if(!pose){
  points={};bounds={};occluded={}
  function project(p){
   let [x,y,z]=sub(p,eye),f=x*s+z*c,d=f*cp-y*sp
   if(d<.1)return null
   return [.5+((x*c-z*s)*F/d+shift[0]+offset[0])*(level+2)/1600,.5-((y*cp+f*sp)*F/d+shift[1]+offset[1])*(level+2)/640]
  }
  for(let [id,p] of Object.entries(anchors)){
   if(evidence[id][0]!==shown)continue
   points[id]=project(p)
   if(zoom.amount<=.32)occluded[id]=obstructed(room,eye,p,id)
   bounds[id]=corners[id].map(project).filter(Boolean)
  }
  locate()
 }

 if(!pose&&buffer.w===2*buffers[level].w){F*=2;shift=shift.map(x=>x*2)}

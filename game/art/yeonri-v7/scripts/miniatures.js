function miniatureRenderer(){
@@mini/mesh@@
@@mini/roof@@
const canvas=document.createElement('canvas'),ranges=[]
const tile='535569',jade='688675',brick='b96144',light='ffe5b6'
function panes(w,h,n){
 const gap=w/n
 for(let i=0;i<n;i++){
  let x=(i-(n-1)*.5)*gap
  if(i===(n>>1)){
   box(x,h*.37,-.13,gap*.91,h*.74,.25,pine)
   box(x,h*.33,-.31,gap*.68,h*.66,.15,jade)
   box(x,h*.5,-.46,gap*.51,h*.26,.1,navy)
   box(x,.13,-.55,gap*1.36,.26,.98,tin)
  }else{
   box(x,h*.48,-.12,gap*.73,h*.47,.18,shadow)
   box(x,h*.5,-.26,gap*.59,h*.34,.1,glass)
   box(x,h*.49,-.36,.13,h*.44,.12,honey)
   box(x,h*.22,-.36,gap*.85,.14,.44,cedar)
  }
 }
}
function landmark(id){
 const cafe=id===5,archive=id===3,clinic=id===0
 const w=cafe?7.5:9.2,h=cafe?3.25:3.8
 box(0,h/2,2,w,h,4,archive?brick:cafe?wood:cream)
 box(0,.13,2,w+.28,.26,4.31,tin)
 panes(w,h,5)
 for(let j of [-1,1]){
  box(j*(w/2-.15),h/2,-.16,.31,h,.32,archive?chalk:pine)
  box(j*w/2,h*.49,1.85,.15,h*.44,2.48,navy)
  box(j*w/2,h*.49,1.9,.22,h*.5,.19,oak)
 }
 if(archive){
  box(0,h,2,w+.4,.41,4.66,cream)
  box(0,h+.27,2,w-.4,.18,3.88,steel)
  box(0,h+.29,0,w+.1,.57,.4,puttyMap)
  for(let i=-2;i<=2;i++)box(i*1.73,h*.46,-.26,.2,h*.94,.28,chalk)
 }else roof(w+.8,h,2.56,true)
 if(clinic){
  box(0,h+.05,-.91,3.42,2.58,.34,white)
  box(0,h,-1.17,2.07,.69,.27,red)
  box(0,h,-1.17,.69,2.05,.28,red)
 }else if(cafe){
  box(0,h-.59,-.54,4.5,.87,.21,cream)
  for(let i=0;i<9;i++)box((i-4)*.78,h-1.14,-.82,.78,.39,1.84,i%2?cream:red)
  for(let x of [-1.29,-.6,.62,1.31])box(x,h-.57,-.68,.36,.45,.16,navy)
 }else{
  box(0,h-.34,-.65,3.95,.84,.31,cream)
  for(let i=-2;i<=2;i++)box(i*.68,h-.34,-.84,.39,.45,.13,iron)
  for(let j of [-1,1])box(j*1.41,1.35,-1.1,.23,2.7,.24,pine)
  box(0,2.73,-.78,3.44,.21,1.57,archive?tin:tile)
  if(!archive)at(0,0,-1.47,0,()=>roof(4.25,2.93,1.06,true))
 }
}
const puttyMap='d9bf94'
function marketBlock(){
 // Two rows facing onto the lane, with the repair shop at the front right.
 for(let [x,z,angle,w,h,i] of [[-4.18,-1.65,-.69,4.65,2.84,1],[.28,4.1,-.11,6.1,3.4,2],[3.65,-2.43,.5,6.45,3.17,0]]){
  const repair=i===0
  at(x,0,z,angle,()=>{
   box(0,h/2,1.52,w,h,3.04,i?wood:cedar)
   roof(w+.22,h,1.98)
   box(0,1.38,-.08,w-.25,2.19,.17,navy)
   seq(5,j=>{
    let u=(j-2)*w/5
    box(u,.58,-.19,.97,1.12,.21,oak)
    box(u,1.64,-.23,.78,.81,.24,glass)
    box(u-.49,1.26,-.33,.11,2.42,.12,cedar)
    box(u,2.38,-.72,w/5+.01,.35,1.68,repair?white:i===1?teal:chalk)
   })
   box(0,.56,-.78,3.71,1.08,.73,wood)
   seq(5,j=>box((j-2)*.75,1.25,-.8,.63,.37,.55,pick([jade,honey,pine,red])))
   for(let side of [-1,1]){
    box(side*(w/2+.03),1.52,1.52,.14,1.74,2.48,pine)
    for(let j=0;j<3;j++)box(side*(w/2+.12),1.74,.76+j*.78,.1,.98,.61,glass)
   }
   if(!repair){
    for(let j=-1;j<=1;j++){
     box(j*1.1,.4,-1.76,1.04,.73,.88,oak)
     box(j*1.1,.68,-1.76,1.1,.15,.93,honey)
     for(let l=-1;l<=1;l++)cyl(j*1.1+l*.31,.9,-1.76,.21,.32,[gold,red,moss][j+1],.17,6)
    }
   }
   if(repair){
    box(0,3.48,-.82,6.18,1.55,.39,white)
    // Sample the actual sign from the first row of the market lettering atlas.
    const signGrid=document.createElement('canvas')
    signGrid.width=80;signGrid.height=12
    const sc=signGrid.getContext('2d')
    sc.imageSmoothingQuality='high'
    sc.drawImage(shops,0,0,1024,168,0,0,80,12)
    const pixels=sc.getImageData(0,0,80,12).data
    for(let j=0;j<12;j++)for(let x=0;x<80;x++)if(pixels[(j*80+x)*4]<155){
     const a=(x-40)*.075,b=4.13-j*.108
     q(black,[a,b,-1.05],[a+.076,b,-1.05],[a+.076,b-.109,-1.05],[a,b-.109,-1.05])
    }
    disk(2.43,2.24,-1.82,.86,.29,black)
    disk(2.43,2.24,-2.01,.68,.15,white)
    box(2.43,2.39,-2.14,.13,.4,.07,black)
    box(2.27,2.24,-2.14,.39,.11,.09,black)
   }
  })
 }
 for(let i=0;i<2;i++){
  let z=i*6-3.5
  box(-1.38,2.92,z,.22,5.84,.23,pine)
  box(-1.38,5.22,z,2.36,.2,.23,iron)
 }
 for(let u of [-2.21,-.55])rod([u,5.33,-3.5],[u,5.33,2.5],.085,iron)
}
places.forEach(([x,y,,id])=>{
 const begin=head
 at(0,0,0,id===7?-.065:-.39,()=>id===7?marketBlock():landmark(id),id===7?8.06:9.25)
 ranges.push([begin/11,(head-begin)/11])
})
@@mini/ramp@@
const gl=canvas.getContext('webgl2',{alpha:true,antialias:false,preserveDrawingBuffer:true})
if(!gl)return software
@@mini/gl@@
const palette=tex(6,inks.length,false,new Uint8Array(ramp))
const meshProgram=program(`
layout(location=0) in vec3 pos;
layout(location=1) in vec3 normal;
layout(location=2) in float swatch;
uniform vec2 tilt, size, origin;
uniform float ratio;
flat out vec2 index;
void main(){
 vec2 p=vec2(pos.x,-pos.z*.59)+tilt*pos.y;
 vec2 xy=(origin+p*ratio)/size;
 gl_Position=vec4(2.*xy.x-1.,1.-xy.y*2.,(pos.z*.81-pos.y*.59)/200.,1.);
 float l=dot(vec3(normal.x,abs(normal.y),normal.z),normalize(vec3(-.45,.81,-.57)));
 index=vec2(swatch==${ink(white)}.?4.:l>.89?5.:l>.35?4.:l>-.23?3.:2.,swatch);
}`,`
uniform highp sampler2D ramp;
flat in vec2 index;
out vec4 frag;
void main(){frag=texelFetch(ramp,ivec2(index),0);}
`)
const vao=gl.createVertexArray()
gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer())
gl.bufferData(gl.ARRAY_BUFFER,V.subarray(0,head),gl.STATIC_DRAW)
for(let i=0;i<3;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,i===2?1:3,gl.FLOAT,false,44,i*12)}
const postMap=program(`void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}`,`
uniform highp sampler2D image,depth;
out vec4 frag;
void main(){
 ivec2 p=ivec2(gl_FragCoord.xy);
 vec4 src=texelFetch(image,p,0);
 if(src.a==0.){frag=vec4(0.);return;}
 float z=texelFetch(depth,p,0).r;
 vec3 col=src.rgb;
 float edge=0.;
 for(int i=0;i<4;i++){
  ivec2 o=ivec2(i==0?1:i==1?-1:0,i==2?1:i==3?-1:0);
  edge=max(edge,texelFetch(depth,p+o,0).r-z);
 }
 if(edge>.027)col=mix(col,vec3(.13,.12,.17),.41);
 @@mini/grade@@
 frag=vec4(col,1.);
}`)
let image,depth,fb
return (w,h,poses,ratio)=>{
 if(!fb||canvas.width!==w||canvas.height!==h){
  if(fb){gl.deleteTexture(image);gl.deleteTexture(depth);gl.deleteFramebuffer(fb)}
  canvas.width=w;canvas.height=h;image=tex(w,h);depth=tex(w,h,true);fb=target(depth,image)
 }
 gl.viewport(0,0,w,h);gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.enable(gl.DEPTH_TEST)
 gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.bindVertexArray(vao)
 gl.useProgram(meshProgram);bind(meshProgram,'ramp',palette,0);uniform(meshProgram,'size',w,h);uniform(meshProgram,'ratio',ratio)
 poses.forEach(([x,y,a,b],i)=>{
  uniform(meshProgram,'origin',x,y);uniform(meshProgram,'tilt',a,b)
  gl.drawArrays(gl.TRIANGLES,...ranges[i])
 })
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.bindVertexArray(null);gl.disable(gl.DEPTH_TEST)
 gl.useProgram(postMap);bind(postMap,'image',image,0);bind(postMap,'depth',depth,1)
 gl.drawArrays(gl.TRIANGLES,0,3)
 return canvas
}
function software(w,h,poses,ratio){
 canvas.width=w;canvas.height=h
 const c=canvas.getContext('2d'),pic=c.createImageData(w,h),data=pic.data,zbuffer=new Float32Array(w*h).fill(200)
 poses.forEach(([x,y,a,b],i)=>{
  let [start,count]=ranges[i]
  if(x< -120*ratio||x>w+120*ratio||y< -120*ratio||y>h+120*ratio)return
  const coord=j=>[x+ratio*(V[j]+a*V[j+1]),y+ratio*(b*V[j+1]-.59*V[j+2]),.81*V[j+2]-.59*V[j+1]]
  for(let j=start*11;j<(start+count)*11;j+=33){
   let [X,Y,Z]=coord(j),[u,v,s]=coord(j+11),[l,m,n]=coord(j+22)
   const det=(u-X)*(m-Y)-(l-X)*(v-Y)
   if(abs(det)<.00001)continue
   let light=-.45*V[j+3]+.81*abs(V[j+4])-.57*V[j+5]
   let k=(6*V[j+6]+(light>.96?5:light>.38?4:light>-.25?3:2))*4
   for(let py=max(0,floor(min(Y,v,m)));py<min(h,max(Y,v,m));py++)
   for(let px=max(0,floor(min(X,u,l)));px<min(w,max(X,u,l));px++){
    const A=((px+.5-X)*(m-Y)-(py+.5-Y)*(l-X))/det,B=((py+.5-Y)*(u-X)-(px+.5-X)*(v-Y))/det
    if(A<0||B<0||A+B>1)continue
    const z=Z+(s-Z)*A+(n-Z)*B,p=py*w+px
    if(z>=zbuffer[p])continue
    zbuffer[p]=z
    for(let q=0;q<4;q++)data[4*p+q]=ramp[k+q]
   }
  }
 })
 for(let p=0;p<w*h;p++)if(zbuffer[p]<200&&max(zbuffer[p+1],zbuffer[p-1],zbuffer[p+w],zbuffer[p-w])-zbuffer[p]>10.8)
  for(let q=0;q<3;q++)data[4*p+q]=data[4*p+q]*.43+20
 c.putImageData(pic,0,0);return canvas
}
}

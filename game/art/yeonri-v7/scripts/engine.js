const sceneBase=0;
@@sight.js@@
let W=534,H=214,level=1,room=4,shimmer=true
const gl=screenGL.getContext('webgl2',{alpha:false,antialias:false,preserveDrawingBuffer:true})
if(!gl)throw Error('WebGL 2 required')
function program(v,f){
 const p=gl.createProgram()
 for(let [type,src] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){
 let s=gl.createShader(type);gl.shaderSource(s,'#version 300 es\nprecision highp float;\n'+src)
 gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s))
 gl.attachShader(p,s)}
 gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p))
 gl.useProgram(p);return p
}
function uniform(p,n,...v){gl['uniform'+v.length+'f'](gl.getUniformLocation(p,n),...v)}
function bind(p,n,t,i){
 gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t)
 gl.uniform1i(gl.getUniformLocation(p,n),i)
}
function tex(w,h,depth=false,data=null){
 let t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t)
 gl.texImage2D(gl.TEXTURE_2D,0,depth?gl.DEPTH_COMPONENT24:gl.RGBA8,w,h,0,depth?gl.DEPTH_COMPONENT:gl.RGBA,depth?gl.UNSIGNED_INT:gl.UNSIGNED_BYTE,data)
 for(let key of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,key,gl.NEAREST)
 for(let key of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,key,gl.CLAMP_TO_EDGE)
 return t
}
function target(d,...colors){
 let f=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f)
 function attach(a,t){gl.framebufferTexture2D(gl.FRAMEBUFFER,a,gl.TEXTURE_2D,t,0)}
 attach(gl.DEPTH_ATTACHMENT,d)
 gl.drawBuffers(colors.length?colors.map((t,i)=>{attach(gl.COLOR_ATTACHMENT0+i,t);return gl.COLOR_ATTACHMENT0+i}):[gl.NONE])
 if(!colors.length)gl.readBuffer(gl.NONE)
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!=gl.FRAMEBUFFER_COMPLETE)throw Error('Framebuffer incomplete')
 return f
}
// Two ink tones, three main tones and one sunlit rim per material.
for(let c of [black,denim,claret,white,peach,brass,leaf,rose,cream,tin,bean])ink(c)
let ramp=[]
for(let hex of inks){
 let rgb=[0,2,4].map(j=>parseInt(hex.slice(j,j+2),16))
 for(let [r,g,b,a,k,m] of [[.146,.118,.172,19,18,34],[.28,.235,.327,19,17,32],[.46,.423,.554,15,14,25],[.722,.682,.758,8,9,15],[1,1,1,0,0,0],[1.091,1.089,1.054,29,27,19]]){
 ramp.push(min(255,round(rgb[0]*r+a)),min(255,round(rgb[1]*g+k)),min(255,round(rgb[2]*b+m)),255)
 }}
const palette=tex(6,inks.length,false,new Uint8Array(ramp))

const atlas=tex(glyphs.width,glyphs.height,false,glyphs)
let vao=gl.createVertexArray();gl.bindVertexArray(vao)
gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,V.subarray(0,head),gl.STATIC_DRAW);V=null
for(let [j,n,o] of [[0,3,0],[1,3,3],[2,3,6],[3,2,9]]){
 gl.enableVertexAttribArray(j);gl.vertexAttribPointer(j,n,gl.FLOAT,false,44,o*4)}
const common=`
uniform float inside;
uniform vec3 lamps[3];
vec3 lampDir(){return inside>.5?vec3(1.36,1.,.612):vec3(.64,1.,1.32);}
vec3 lightSpace(vec3 p){
 if(inside<-.5)return vec3((p.x+.75*p.y)/9.,(p.z+.49*p.y-16.)/19.,.85-.2*p.y);
 vec2 xy=p.xz+p.y*lampDir().xz;
 return vec3(inside>.5?(xy-vec2(1.,5.))/vec2(7.,7.):(xy-vec2(0.,2.))/vec2(11.,8.),.86-.31*p.y);
}
`
let sun=program(common+`
 layout(location=0) in vec3 pos;
 void main(){gl_Position=vec4(lightSpace(pos),1.);}
`,`void main(){}`)
gl.enable(gl.DEPTH_TEST)
gl.viewport(0,0,2048,2048);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1.35,3)
scenes.forEach(({start,near},j)=>{
 let map=tex(2048,2048,true);scenes[j].map=map;target(map)
 gl.clear(gl.DEPTH_BUFFER_BIT);uniform(sun,'inside',[0,1,-1,0,2,0,2,2][j])
 segment(start,start+near,[false,(a,n)=>gl.drawArrays(gl.TRIANGLES,a,n)])
})
gl.disable(gl.POLYGON_OFFSET_FILL)
const geom=program(`
 layout(location=0) in vec3 pos;
 layout(location=1) in vec3 nor;
 layout(location=2) in vec3 mat;
 layout(location=3) in vec2 uv;
 uniform vec3 eye;uniform vec2 pitch;uniform vec2 rot,shift,dimensions;uniform float focal;
 out vec3 n,p;out vec2 st;flat out vec3 m;
 vec3 view(vec3 v){float f=dot(v.xz,rot.yx);return vec3(v.x*rot.x-v.z*rot.y,v.y*pitch.x+f*pitch.y,f*pitch.x-v.y*pitch.y);}
 void main(){
 n=nor;p=pos;m=mat;st=uv;
 vec3 v=view(pos-eye);
 vec2 xy=v.xy*focal+shift*v.z;
 if(mat.y==5.){
 vec3 b=view(nor);vec2 d=normalize(b.xy*v.z-b.z*v.xy);
 xy+=vec2(-d.y,d.x)*.5*uv.x*v.z;}
 gl_Position=vec4(xy/(dimensions*.5),1.0004*v.z-.20004,v.z);
 }
`,common+`
 in vec3 n,p; in vec2 st;flat in vec3 m;
 uniform vec3 eye;uniform highp sampler2D smap,letters;
 // Continuous world-space noise keeps detail attached to moving silhouettes.
 float hash31(vec3 p){
  p=fract(p*.1031);
  p+=dot(p,p.yzx+33.33);
  return fract((p.x+p.y)*p.z);
 }
 float valueNoise(vec3 p){
  vec3 f=fract(p),a=f*f*(3.-2.*f),b=floor(p);
  vec3 X=vec3(1.,0.,0.),Y=X.zxy,Z=X.yzx;
  return mix(mix(mix(hash31(b),hash31(b+X),a.x),mix(hash31(b+Y),hash31(b+X+Y),a.x),a.y),
             mix(mix(hash31(b+Z),hash31(b+Z+X),a.x),mix(hash31(b+Z+Y),hash31(b+X+Y+Z),a.x),a.y),a.z);
 }
 layout(location=0)out vec4 material;layout(location=1)out vec4 normal;
 void main(){
 vec3 N=normalize(n);if(dot(N,eye-p)<0.)N=-N;
 vec3 sun=normalize(inside<-.5?vec3(-.75,1.,-.49):inside>.5?vec3(-1.36,1.,-.612):vec3(-.64,1.,-1.32));
 float nl=dot(N,sun);
 vec3 L=.5+.5*lightSpace(p);
 bool occluded=L.x>0.&&L.x<1.&&L.y>0.&&L.y<1.&&texture(smap,L.xy).r<L.z-.00048;
 float lum=nl+.137*N.y+m.z;
 float light=occluded?(N.y>.7?1.:0.):(lum>.464?2.:(lum>.025?1.:0.));
 float id=m.x;
 if(m.y==5.)light=1.;
 if(m.y==3.)light=lum>.65?2.:(lum>-.15?1.:0.);
 if(m.y==4.||m.y==22.){
   bool cloud=m.y==4.;
   vec3 v=p*(cloud?.41:13.36);
   float detail=valueNoise(v)*.561+valueNoise(v*2.17)*.287+valueNoise(v*4.3)*.152;
   float edge=abs(dot(N,normalize(eye-p)));
   if(edge+(detail-.5)*(cloud?.58:1.66)<(cloud?.109:.31))discard;
   float level;
   vec3 rgb;
   if(cloud){
    float h=clamp(st.x+.215*st.y+.08,0.,1.);
    level=clamp(.355+.541*h+.294*dot(N,normalize(vec3(-.64,.98,-.18)))+.643*(detail-.5),0.,1.);
    level=floor(level*8.+.5)/8.;
    rgb=mix(vec3(.57,.636,.744),vec3(.93,.90,.874),smoothstep(.0,.74,level));
    rgb=mix(rgb,vec3(1.,1.,.949),smoothstep(.56,1.,level));
   }else{
    level=clamp(.327+.396*st.x+.255*dot(N,normalize(vec3(-.55,1.,-.441)))+.986*(detail-.5),0.,1.);
    level=floor(level*8.+.5)/8.;
    rgb=mix(vec3(.064,.132,.126),vec3(.234,.419,.223),smoothstep(0.,.61,level));
    rgb=mix(rgb,vec3(.718,.772,.328),smoothstep(.49,1.,level));
   }
   material=vec4(rgb.rg,m.y/32.,rgb.b);
   normal=vec4(N*.5+.5,1.);
   return;
 }
 if(m.y==2.)light=2.;
 if(m.y==19.||m.y==20.){
   // UV is continuous across the curved surface. Keep the fold shading independent
   // of hard shadow-map boundaries so that transmitted light fills the valleys.
   float a=st.x,t=st.y;
   float fold=6.2831853*(4.72*a+.14*sin(7.6*a)*sin(3.1415926*t));
   float ridge=cos(fold);
   float facing=inside>.5?abs(N.x):abs(N.z);
   float relief=.48+.22*ridge-.125*sin(fold)+.135*facing;
   float gathered=exp(-abs(t-.644)*21.);
   float falloff=.24*exp(-t*12.)+.18*exp(-a*9.)+.27*gathered;
   float transmit=.125*sin(3.1415926*t)+.065*a;
   float band=step(.965,t)+step(t,.035)+step(.948,a);
   float amount=relief+transmit-falloff-.145*min(1.,band);
   if(inside>.5){
     float crossbar=min(abs(p.y-1.449),abs(p.y-1.913));
     float diffuseShadow=1.-smoothstep(.012,.086,crossbar);
     amount-=.063+.14*diffuseShadow+.105*smoothstep(.73,1.,t);
   }
   if(m.y==20.){
     vec2 f=abs(fract(vec2(a*11.,t*1.22))-.5);
     float lace=step(abs(f.x+f.y-.347),.063)+step(length(f),.109);
     amount=.595+.088*cos(a*138.23)+.24*lace-.236*step(.836,t)-.121*step(t,.13);
   }
   // Use three values in each of three cloth swatches.
   float fabric=floor(clamp(amount,0.,.999)*9.)/8.;
   vec3 cloth=mix(vec3(.42,.432,.513),vec3(1.,.944,.815),fabric);
   if(inside<.5)cloth*=.91;else cloth*=vec3(.925,.94,.992);
   material=vec4(cloth.rg,m.y/32.,cloth.b);
   normal=vec4(N*.5+.5,1.);
   return;
 }
 if(m.y>=10.&&m.y<19.){
 vec3 c=texture(letters,vec2(st.x,(clamp(st.y,.002,.998)+m.y-10.)/6.)).rgb;
 if(c.g<.35)id=c.r>.6?${ink(claret)}.:(c.b>.6?${ink(denim)}.:${ink(black)}.);
 else if(c.b<.31)id=${ink(brass)}.;
 light=m.y==12.?1.:2.;
 }
 if(m.y==6.||m.y==1.)light=2.;
 vec3 bulb=lamps[0];
 if(inside>=0.)for(int i=1;i<3;i++)if(distance(p,lamps[i])<distance(p,bulb))bulb=lamps[i];
 float glow=clamp(1.-length(p-bulb)*(inside<-.5?1.5:.81),0.,1.);
 if(inside>.5){
   if(p.x< -3.55)light=min(2.,light+1.);
   else if(occluded){
    float ambient=.244+.41*N.y-.29*N.z-.18*N.x+.32*glow;
    light=ambient>.275?1.:0.;
    if(m.y==9.)light=1.;
    if(inside>1.5&&N.x<-.65)light=1.;
   }
   if(m.y==12.)light=1.;
   if(inside<1.5&&p.z<5.774&&p.y>.798&&p.y<1.434&&p.x>-.956&&m.y!=7.) light=min(2.,light+1.);
 }
 if(glow>.35)light=min(2.,light+1.);
 if(m.y==2.)glow=.615;
 if(inside==0.&&p.y>2.896&&p.z>-.6&&abs(p.x)<4.85&&p.z<1.89)light=max(light,1.);
 if(m.y>=10.&&m.y<19.)light=2.;
 if(m.y==23.)light=max(light,1.);
 if(inside<-.5&&p.z<13.8&&p.y>.05&&N.x>.57&&m.y==0.)light=max(1.,light);
 if(inside>.5&&m.y==9.)light=1.;
 if(m.y==7.&&inside<.5){
 vec2 uv=abs(N.y)>.6?p.xz:abs(N.z)>.6?p.xy:p.zy;
 float grain=sin(uv.x*182.+3.*sin(uv.y*5.+uv.x*11.))*.5+sin(uv.y*33.+uv.x*143.)*.5;
 if(grain>.87&&light>0.&&inside<.5)light--;
 }
 if(m.y==8.){
 vec2 t=(abs(N.y)>.6?p.xz:p.xy)*6.45;
 t.x+=.5*floor(t.y);
 vec2 f=fract(t)-.5;
 float a=atan(f.y,f.x);
 if(length(f)<.244+.06*cos(5.*a))id=length(f)<.112?${ink(peach)}.:${ink(rose)}.;
 else if(abs(f.x+f.y)<.107)id=${ink(leaf)}.;
 else id=${ink(bean)}.;
 }
 if(m.y==9.){
 vec2 t=(abs(N.y)>.6?p.xz:p.xy)*7.;
 vec2 c=abs(fract(t)-.5);
 if(abs(c.x+c.y-.39)<.083 || (c.x<.105&&c.y<.105))id=${ink(tin)}.;
 }
 material=vec4(id/255.,light/3.,m.y/32.,glow);
 normal=vec4(N*.5+.5,1.);
 }`)
function newLayer([w,h]){
 const depth=tex(w,h,true),surface=tex(w,h),normals=tex(w,h),gBuffer=target(depth,surface,normals)
 const color=tex(w,h)
 return {w,h,depth,surface,normals,gBuffer,color,finalPixels:target(null,color)}
}
const buffers=sizes.map(newLayer), closeBuffers=[]
let post=program(`
 void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}
`,`
 uniform highp sampler2D dep,buf,norm,ramp;uniform float detail,isolated;
 uniform vec3 lamps[3];uniform float dusk;uniform vec3 flux;uniform vec3 camera;uniform vec2 scroll;uniform float focal;uniform vec2 pitch;uniform vec2 rot,dimensions;uniform float stage,inside;uniform vec2 offset;
 out vec4 frag;
 float z(ivec2 u){return .10002/(1.0002-texelFetch(dep,u,0).r);}
 vec3 normal(ivec2 u){return 2.*texelFetch(norm,u,0).xyz-1.;}
 void main(){
 ivec2 u=ivec2(gl_FragCoord.xy)-ivec2(offset);
 u=clamp(u,ivec2(0),ivec2(dimensions)-1);
 vec4 m=texelFetch(buf,u,0);
 vec3 N=normal(u),sun=normalize(inside<-.5?vec3(-.75,1.,-.49):inside>.5?vec3(-1.36,1.,-.612):vec3(-.64,1.,-1.32));
 float d=z(u);if(isolated>0.&&d>440.){frag=vec4(0.);return;}int kind=int(round(m.b*32.));
 int tone=int(round(m.g*3.))+2;
 bool outline=false,rim=false;
 const ivec2 steps[4]=ivec2[4](ivec2(-1,0),ivec2(1,0),ivec2(0,-1),ivec2(0,1));
 for(int j=0;j<4;j++){
 ivec2 v=clamp(u+steps[j],ivec2(0),ivec2(dimensions)-1);
 float dz=z(v)-d;
 
 vec3 B=normal(v);
 if(dz>max(.053,d*.011)&&(dot(B,N)<.987||dz>d*.101))outline=true;
 vec3 dir=vec3(rot.x,0.,-rot.y)*float(steps[j].x)+vec3(rot.y*pitch.y,pitch.x,rot.x*pitch.y)*float(steps[j].y);
 if(abs(dz)<max(.049,d*.014)&&dot(B-N,dir)>.16&&dot(N,B)<.937&&dot(N,sun)>max(.11,dot(B,sun)+.055))rim=true;
 }
 if(kind!=4&&kind!=5&&kind!=2&&kind!=10){
 if(stage>=2.&&outline)tone-=2;
 else if(stage>=3.&&rim)tone++;
 }
 vec3 col=texelFetch(ramp,ivec2(tone,int(round(m.r*255.))),0).rgb;
 if(kind==19||kind==20){
   col=m.rga;m.a=0.;
   if(stage>=2.&&outline)col*=.79;
   else if(stage>=3.&&rim)col*=1.036;
 }
 col+=vec3(.31,.118,.015)*m.a*m.a;
 float mist=smoothstep(8.,77.,d)*.35;
 col=mix(col,vec3(.65,.71,.813),floor(mist*24.)/24.);
 if(kind==4||kind==22){
   col=m.rga;m.a=0.;
   if(kind==4)col*=1.154;
   if(kind==22&&stage>=2.&&outline)col*=.831;
 }
 if(d>440.){
 float t=floor(smoothstep(.43,1.08,float(u.y)/dimensions.y)*15.)/15.;
 col=mix(vec3(.776,.843,.892),vec3(.252,.516,.802),t);
 }
 // Cool the shaded wood and keep tungsten lights and the glass soft.
 vec2 uv=(vec2(u)+.5)/dimensions;
 float lum=dot(col,vec3(.27,.59,.14));
 float lit=smoothstep(.18,.94,lum);
 col=mix(vec3(lum),col,.553+.183*m.a);
 col=col*mix(vec3(.63,.793,.931),vec3(.98,.97,.913),lit)+vec3(.016,.029,.041);
 col+=vec3(.084,.037,.003)*m.a;
 if(inside>.5)col=mix(col,col*vec3(1.108,1.014,.928)+vec3(.036,.012,.0),.53);
 float fall=dot(uv-.5,uv-.5);
 col*=1.-.52*fall;
 vec2 plane=(vec2(u)+.5-.5*dimensions-scroll)*d/focal;
 float fwd=d*pitch.x+plane.y*pitch.y;vec3 p=camera+vec3(plane.x*rot.x+fwd*rot.y,plane.y*pitch.x-d*pitch.y,-plane.x*rot.y+fwd*rot.x);
 float coverage=1.;
 if(isolated>0.&&(p.z>6.09||p.y>2.96||p.y<.005||p.x>3.21)){
   coverage=isolated>1.5?smoothstep(.22,.86,detail):smoothstep(.54,.94,detail);
 }
 float shade=.0;
 if(inside>.5){
   if(p.z>8.3&&p.y>2.18)col*=1.-.16*smoothstep(2.18,2.96,p.y);
   vec3 world=p;
   if(inside>1.5)p.xz=mat2(.98294,-.18395,.18395,.98294)*world.xz;
   float win=inside>1.5?2.36:3.24;
   float windowlight=clamp(1.-abs(p.x+win)*.305,0.,1.);
   float skylight=clamp((-p.x-win-.12)*.6,0.,1.);
   float bounce=sin((p.z-p.x*.411)*3.08)*.5+.5;
   col*=.91+.125*windowlight;
   col+=vec3(.056,.043,.018)*windowlight*bounce;
   col=mix(col,vec3(.94,.813,.612),skylight*.29);
   // Project the two glazed bays and their muntins onto the floor.
   float strip=p.z-(p.x+3.32)*(.612/1.36);
   float wy=p.y+(p.x+3.32)/1.36;
   float bay=strip<3.38?(strip-1.65)/1.73:(strip-3.62)/2.38;
   float rel=(wy-.88)/1.74;
   if(inside>1.5){
     strip=p.z-(p.x+2.36)*.67;
     bay=strip<4.66?(strip-3.23)/1.297:(strip-4.814)/1.277;
     rel=(p.y+(p.x+2.36)/1.218-1.48)/1.03;
     if(p.y<1.1&&p.x<2.25&&bay>0.&&bay<1.&&rel>0.&&rel<1.&&fract(bay*8.)>.122&&fract(rel*3.)>.124)
       col+=vec3(.218,.172,.092);
     // Keep the entrance in cool shade. Only the window shafts and lamp halos add warmth.
     if(p.x>1.37&&p.y>1.12&&p.y<2.65)col+=vec3(.04,.022,.009);
   }else if(p.y<.09 || (p.x< -1.24&&p.y<1.12)){
     if(bay>.02&&bay<.98&&rel>0.&&rel<1.&&fract(bay*4.)>.086&&fract(rel*4.)>.104)
       if(kind<10)col+=vec3(.215,.158,.079)*clamp(.73-p.x*.13,0.,1.);
   }
   if(p.x< -3.54 || p.z>9.72)col=mix(col,vec3(.99,.892,.696),.19);
   if(inside<1.5&&p.x>.36&&p.z<5.74&&p.y<1.59)col+=vec3(.122,.084,.035)*smoothstep(.35,.85,p.y);
   if(d<9.6)col*=.84+.157*smoothstep(0.,.86,p.y);
   if(p.y<.14)col*=.97-.19*exp(-abs(p.x+1.91)*2.-abs(p.z-4.83)*3.);
   if(p.y>2.8)col*=.91;
 }else if(inside<-.5){
   if(kind==3)col*=vec3(.75,.906,.936);
   if(kind==4)col=mix(col,vec3(.411,.495,.569),.114);
   if(p.y<.025&&d<20.)col*=.94;
   if(kind==10){col+=vec3(.081,.033,.014);if(int(round(m.r*255.))==${ink(claret)})col+=vec3(.24,.015,.0);}

 }else{
   if(p.z>.02&&p.y<2.8&&abs(p.x)<4.6)col+=vec3(.042,.016,.001);
   if(p.y<.025&&p.z<0.)col*=.7+.29*smoothstep(.0,1.142,-p.z);
   if(p.z<.5&&p.y<2.86)col*=.76+.24*smoothstep(.0,1.289,p.y);
   if(kind==7&&abs(p.x)<4.61&&p.z<.0)col+=vec3(.057,.019,.001);
   if(p.z<0.&&p.y>.89&&p.y<2.82&&abs(p.x)<4.6)col*=1.-.14*smoothstep(1.93,2.79,p.y);
   if(kind==10){col+=vec3(.081,.033,.014);if(int(round(m.r*255.))==${ink(claret)})col+=vec3(.24,.015,.0);}
   if(kind==3)col*=vec3(.75,.906,.936);
   if(kind==4)col=mix(col,vec3(.411,.495,.569),.114);
 }
 if(kind==23)col+=vec3(.093,.017,.003);
 if(kind==7&&d<15.){
  vec2 grain=abs(N.y)>.6?p.xz:abs(N.z)>.6?p.xy:p.zy;
  float g=sin(grain.x*65.+2.5*sin(grain.y*4.+grain.x*7.))+sin(grain.x*46.+grain.y*12.);
  col+=vec3(.008,.007,.006)*floor(g*1.5);
 }
 float k=dot(col,vec3(.3,.59,.11));
 col=mix(col,vec3(k),.102);
 col=col*vec3(.873,.946,.996)+vec3(-.013,.003,.014);
 col=mix(col,col*vec3(1.09,.99,.87),smoothstep(.42,.95,k)*.78);
 if(kind==2)col=vec3(1.,.636,.251)+vec3(.066,.151,.149)*clamp(N.y+.417,0.,1.);
 if(kind==6&&inside>=0.)col=vec3(1.,.916,.656);
 // Lamp halos are projected from the lamp positions in the selected view.
 for(int i=0;i<3;i++){
  if(i>0&&inside<-.5)break;
  vec3 v=lamps[i]-camera;
  float fwdLight=dot(v.xz,rot.yx);float bz=fwdLight*pitch.x-v.y*pitch.y;if(bz<=0.)continue;
  vec2 xy=vec2(v.x*rot.x-v.z*rot.y,v.y*pitch.x+fwdLight*pitch.y)/bz;
  float r=length((vec2(u)+.5-.5*dimensions-scroll)/focal-xy)*bz;
  float g=(.34*exp(-r*4.6)+.153*exp(-r*1.43))*smoothstep(bz-.74,bz-.17,d);
  float b=(kind==2||kind==21||(kind==6&&inside>=0.))?1.:flux[i];
  if(inside<-.5)g*=.72;
  col+=vec3(1.,.547,.17)*g*b;
  // Only the scattered halo varies. Direct illumination is constant.
 }
 col*=1.03-.343*fall;
 if(detail>.39){
  float k=smoothstep(.39,.94,detail);
  float occ=0.;
  for(int j=0;j<4;j++){
   for(int r=2;r<10;r+=3){
    float dz=d-z(clamp(u+steps[j]*r,ivec2(0),ivec2(dimensions)-1));
    occ+=smoothstep(.006,.027,dz)*(1.-smoothstep(.054,.16,dz));
   }
  }
  if(kind==24){
   vec3 base=texelFetch(ramp,ivec2(4,int(round(m.r*255.))),0).rgb;
   float level=.52+.28*N.y+.23*dot(N,sun)+.08*max(0.,dot(N,normalize(camera-p)));
   vec3 sheen=vec3(.96,.87,.75)*pow(max(0.,dot(N,normalize(sun+normalize(camera-p)))),28.)*.13;
   col=mix(col,base*level*vec3(.92,.92,.932)+sheen,.69*k);
  }
  if(abs(N.y)>.92&&kind!=24&&inside>.5){
   vec2 t=p.xz;
   float edge=0.;
   if(abs(p.y-1.0485)<.003){
    vec2 a=t-vec2(-.822,5.081);
    a=mat2(.99995,-.01,.01,.99995)*a;
    vec2 e=abs(a)-vec2(.19,.14);
    edge=max(edge,1.-smoothstep(.016,.064,length(max(e,0.))));
    vec2 local=mat2(.98658,-.16327,.16327,.98658)*(t-vec2(-1.681,5.11));
    edge=max(edge,1.-smoothstep(.079,.127,distance(local,vec2(-.389,-.182))));
    edge=max(edge,1.-smoothstep(.0,.083,length(max(abs(local-vec2(.144,-.12))-vec2(.32,.16),0.))));
    float g=sin(203.*p.x+1.84*sin(48.*p.x+3.*p.z))+sin(388.*p.x+6.*sin(p.z*7.+p.x*18.));
    col+=vec3(.016,.013,.008)*g*k;
    col*=1.-edge*.39*k;
   }
  }
  if(kind==7){
   float grain=sin(154.*p.x+9.*sin(p.z*3.+p.x*13.))+sin(322.*p.x+5.*sin(p.z*5.+p.x*23.));
   col+=vec3(.014,.01,.008)*grain*k;
  }
  col*=1.-k*.033*occ;
 }
 if(kind==26)col=vec3(.49);if(kind==27)col=vec3(.24,.25,.28);
 if(dusk>.5){
  vec3 midnight=col*vec3(.27,.39,.63)+vec3(.009,.013,.039);
  if(d>440.||kind==4||kind==22){
   midnight=mix(vec3(.155,.208,.336),vec3(.022,.035,.099),smoothstep(.33,1.,uv.y));
   if(kind==4||kind==22)midnight+=.035*col;
   else if(fract(sin(dot(floor((uv-.5)*dimensions),vec2(12.9898,78.233)))*43758.54)>.998)midnight+=vec3(.52,.53,.44);
  }else{
   float warmth=max(.0,m.a);
   if(kind==19||kind==20)warmth=0.;
   if(kind==2||kind==6)warmth=1.;
   midnight=mix(midnight,col*vec3(1.08,.89,.65),clamp(warmth+.26*step(.5,inside)+.36*detail,0.,1.));
   midnight+=vec3(.32,.124,.04)*max(0.,col.r-col.b-.1);
  }
  col=midnight;
 }
 frag=vec4(col*coverage,coverage);
 }`)
// Resolve independent grids in output pixels. Compare unfiltered depth after camera offsets.
const combine=program(`
 void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}
`,`
 uniform highp sampler2D baseColor,baseDepth,clothColor,clothDepth;
 uniform vec2 delta,clothDelta;
 uniform float zoom,crop,sampling;
 out vec4 frag;
 void main(){
  ivec2 a=ivec2((gl_FragCoord.xy+crop)/zoom),b=ivec2(gl_FragCoord.xy/5.);
  ivec2 i=clamp(a-ivec2(delta),ivec2(0),textureSize(baseDepth,0)-1);
  ivec2 j=clamp(b-ivec2(clothDelta),ivec2(0),textureSize(clothDepth,0)-1);
  bool front=texelFetch(clothDepth,j,0).r<texelFetch(baseDepth,i*int(sampling),0).r;
  frag=front?texelFetch(clothColor,b,0):texelFetch(baseColor,a,0);
 }`)
// Keep the clinic background in output space. Only the object under inspection
// is orbited. Both detail passes share that orbit and resolve to one pixel grid.
const clinicMix=program(`
 void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}
`,`
 uniform highp sampler2D backdrop,plain,precise;
 uniform float stepSize,crop,weight;
 out vec4 frag;
 void main(){
  ivec2 p=ivec2(gl_FragCoord.xy),a=ivec2((gl_FragCoord.xy+crop)/stepSize);
  vec3 bg=texelFetch(backdrop,p,0).rgb;
  vec4 lo=texelFetch(plain,a,0),hi=texelFetch(precise,a,0);
  vec4 item=mix(lo,hi,weight);
  frag=vec4(item.rgb+(1.-item.a)*bg,1.);
 }`)
let plate=null,plateFB=null,plateKey='',exclude=null
const resolved=[]
function clinicDraw(time,step,yaw,pan,up,viewTime){
 const amount=zoom.amount,id=zoom.id,range=clinicParts[id]
 const key=[id,level,time,step,yaw,pan,up,viewTime,shimmer,night].join('/')
 if(key!==plateKey){
  // Render the empty room once, including the original 320 x 128 fabric pass.
  if(!plate){plate=tex(1600,640);plateFB=target(null,plate)}
  exclude=range;zoom.amount=0
  try{normalDraw(time,step,yaw,pan,up,viewTime)}
  finally{exclude=null;zoom.amount=amount}
  gl.bindFramebuffer(gl.FRAMEBUFFER,null)
  plateKey=key
 }
 const base=buffers[level],w=base.w,h=base.h
 const t=min(1,max(0,(amount-.09)/.63)),weight=t*t*(3-2*t)
 const pass=(buffer,hi)=>renderLayer(buffer,time,step,yaw,pan,up,viewTime,false,false,null,{range,hi})
 let state
 if(weight<1)state=pass(base,false)
 if(weight>0){
  const large=closeBuffers[level]??=newLayer([2*w,2*h])
  const out=resolved[level]??=tex(w,h)
  const fb=clinicTargets[level]??=target(null,out)
  state=pass(large,true)
  gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,fb)
  gl.blitFramebuffer(0,0,w*2,h*2,0,0,w,h,gl.COLOR_BUFFER_BIT,gl.LINEAR)
 }
 W=w;H=h
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,1600,640)
 gl.useProgram(clinicMix)
 bind(clinicMix,'backdrop',plate,0)
 bind(clinicMix,'plain',weight===1?resolved[level]:base.color,1)
 bind(clinicMix,'precise',weight===0?base.color:resolved[level],2)
 uniform(clinicMix,'weight',weight);uniform(clinicMix,'stepSize',level+2);uniform(clinicMix,'crop',level===1?1:0)
 gl.drawArrays(gl.TRIANGLES,0,3)
 return state.stage
}
const clinicTargets=[]
function draw(...args){
 if(room===1&&zoom.amount>0&&clinicParts[zoom.id])return clinicDraw(...args)
 plateKey=''
 return normalDraw(...args)
}

function normalDraw(time,step=0,yaw=0,pan=0,up=0,viewTime=time){
 const base=buffers[level],split=room<2&&level!==3
 const fine=zoom.amount===1
 const source=fine?(closeBuffers[level]??=newLayer([base.w*2,base.h*2])):base
 const pose=renderLayer(source,time,step,yaw,pan,up,viewTime,false,split)
 if(fine){
  // Resolve four samples to each art pixel, then display on the original integer grid.
  gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,base.finalPixels)
  gl.blitFramebuffer(0,0,W,H,0,0,base.w,base.h,gl.COLOR_BUFFER_BIT,gl.LINEAR)
  gl.bindFramebuffer(gl.FRAMEBUFFER,base.finalPixels)
  W=base.w;H=base.h
 }
 if(split){
  const cloth=buffers[3]
  const other=renderLayer(cloth,time,step,yaw,pan,up,viewTime,true,true,pose)
  gl.bindFramebuffer(gl.FRAMEBUFFER,exclude?plateFB:null);gl.viewport(0,0,1600,640)
  gl.useProgram(combine)
  bind(combine,'baseColor',base.color,0);bind(combine,'baseDepth',source.depth,1);uniform(combine,'sampling',fine?2:1)
  bind(combine,'clothColor',cloth.color,2);bind(combine,'clothDepth',cloth.depth,3)
  uniform(combine,'delta',...pose.offset);uniform(combine,'clothDelta',...other.offset)
  uniform(combine,'zoom',level+2);uniform(combine,'crop',level===1?1:0)
  gl.drawArrays(gl.TRIANGLES,0,3)
  W=base.w;H=base.h
 }else{
  gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,exclude?plateFB:null)
  const over=level===1?1:0
  gl.blitFramebuffer(0,0,W,H,-over,-over,1600+over,640+over,gl.COLOR_BUFFER_BIT,gl.NEAREST)
 }
 return pose.stage
}
function renderLayer(buffer,time,step,yaw,pan,up,viewTime,clothOnly,split,pose,focus=null){
 let {w,h,depth,surface,normals,gBuffer,finalPixels}=buffer
 W=w;H=h
 let {start,count,map}=scenes[room]
 const market=room===2,interior=room===1||room===4||room>=6,scene=[0,1,-1,0,2,0,2,2][room],ratio=5/(level+2)
 const phase=viewTime*T/20,ref=market?PI/8:interior?-.302:0,radius=market?8.62:interior?5.07:8.38
 const a=ref+(market?.115*sin(phase-.68):(interior?.072:.118)*sin(phase))+yaw
 let c=cos(a),s=sin(a),F=(market?197.2:interior?186:210)*ratio
 const eye=[radius*(sin(ref)-s),market?1.53:interior?1.377:1.934,(scene===0?-8.38:0)+radius*(cos(ref)-c)]
 const stage=step||min(4,1+floor(time/4)),snap=x=>stage===4?round(x):x
 let drift=market?.291*sin(phase-1.87):(interior?.112:.18)*sin(phase*2)
 const dx=snap((drift+pan)*F/radius),dy=snap(((market?1.24*sin(phase+.1):.75*sin(phase))+up)*ratio)
 eye[0]-=dx*radius/F*c;eye[2]+=dx*radius/F*s;eye[1]-=dy*radius/F
 let sx=(market?3*sin(phase+.4):1.7*sin(phase))*ratio
 let sy=(market?-7.6+1.12*cos(phase):(interior?-2.1:1.5)+.76*sin(phase*2))*ratio
 if(room===6)sy+=.087*F
 let shift=[sx,sy],offset=[0,0]
 if(stage==4){
 shift=[round(sx/2)*2,round(sy/2)*2]
 offset=[round(sx-shift[0]),round(sy-shift[1])]
 }
 if(pose){
   eye.splice(0,3,...pose.eye)
   shift=pose.shift.map((x,i)=>(x+pose.offset[i])*(level+2)/5)
   offset=[0,0]
 }
 @@camera.js@@
 // For stationary views keep the material, normal and depth buffers, updating only the light pass.
 const fixedKey=zoom.id<0?[room,level,night,clothOnly,split,stage,eye,c,s,shift,F,pitch].join('/'):''
 if(!fixedKey||fixedKey!==buffer.fixedKey){
 buffer.fixedKey=fixedKey
 gl.bindFramebuffer(gl.FRAMEBUFFER,gBuffer);gl.bindVertexArray(vao)
 gl.enable(gl.DEPTH_TEST);gl.viewport(0,0,W,H);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
 gl.useProgram(geom);uniform(geom,'inside',scene);gl.uniform3fv(gl.getUniformLocation(geom,'lamps[0]'),scenes[room].lamps);uniform(geom,'dimensions',W,H);uniform(geom,'focal',pose?F/ratio:F);uniform(geom,'eye',...eye);uniform(geom,'pitch',cp,sp);uniform(geom,'rot',c,s);uniform(geom,'shift',...shift)
 bind(geom,'smap',map,0);bind(geom,'letters',atlas,1)
 const high=focus?focus.hi:zoom.amount>.39
 const piece=(a,b)=>segment(a,b,[high,(u,n)=>gl.drawArrays(gl.TRIANGLES,u,n)])
 const part=(a,b)=>{
  if(!exclude||b<=exclude[0]||a>=exclude[1])return piece(a,b)
  if(a<exclude[0])piece(a,exclude[0])
  if(b>exclude[1])piece(exclude[1],b)
 }
 if(focus){
   const [a,b,l,r,f,g]=focus.range
   piece(a,b)
   if(zoom.amount>(zoom.id===9?.22:.54)){piece(l,r);piece(f,g)}
 }else if(!split)part(start,start+count)
 else{
  let cursor=start
  for(const [a,b] of clothRanges){
   if(a<start||a>=start+count)continue
   if(clothOnly)gl.drawArrays(gl.TRIANGLES,a,b-a)
   else part(cursor,a)
   cursor=b
  }
  if(!clothOnly)part(cursor,start+count)
 }
 }
 gl.bindFramebuffer(gl.FRAMEBUFFER,finalPixels);gl.bindVertexArray(null)
 gl.disable(gl.DEPTH_TEST);gl.viewport(0,0,W,H)
 gl.useProgram(post);uniform(post,'dusk',night?1:0);uniform(post,'isolated',focus?(zoom.id===9?2:1):0);uniform(post,'detail',zoom.amount);uniform(post,"camera",...eye);uniform(post,"scroll",...shift);uniform(post,"focal",F);uniform(post,"inside",scene);uniform(post,"dimensions",W,H);bind(post,'dep',depth,0);bind(post,'buf',surface,1);bind(post,'norm',normals,2);bind(post,'ramp',palette,3)
 // Integer harmonics give the 20-second loop a seamless lighting cycle.
 const flux=[0,1,2].map(i=>{
   if(!shimmer)return 1
   if(restingLight)return restingLight[i]
   const a=time*T/20,p=i*2.27
   return .89+.117*sin(11*a+p)+.068*sin(27*a+1.72*p)+.049*sin(43*a+p*2.63)
    +.028*cos(64*a+1.37*p)-.126*Math.pow(.5+.5*cos(7*a+1.47*p),12)
 })
 uniform(post,'flux',...flux);gl.uniform3fv(gl.getUniformLocation(post,'lamps[0]'),scenes[room].lamps)
 uniform(post,'pitch',cp,sp);uniform(post,'rot',c,s);uniform(post,'stage',stage);uniform(post,'offset',...offset)
 gl.drawArrays(gl.TRIANGLES,0,3)
 return {stage,eye,shift,offset,c,s,pitch}
}

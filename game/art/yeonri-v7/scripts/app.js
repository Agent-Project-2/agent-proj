function startv(screenGL,glyphs){const anchors={},angles={},corners={};function pin(i,x,y,z,w,h,wall=false){anchors[i]=P(x,y,z);angles[i]=Math.atan2(S,C);corners[i]=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>P(x+w*a/2,y+(wall?h*b/2:0),z+(wall?0:h*b/2)))}
@@precision.js@@
@@sheets.js@@
@@mesh.js@@
@@outside.js@@
@@inside.js@@
@@market.js@@
@@files.js@@
@@archive.js@@
@@office.js@@
@@council.js@@
@@engine.js@@
 console.log("palette",inks.length)
 screenGL.addEventListener("webglcontextlost",()=>{lost=true;fallback()})
 return (r,l,g,args)=>{room=r;level=l;shimmer=g;return draw(...args)}
 }
 function starts(screenGL,glyphs){const anchors={},angles={},corners={};function pin(i,x,y,z,w,h,wall=false){anchors[i]=P(x,y,z);angles[i]=Math.atan2(S,C);corners[i]=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>P(x+w*a/2,y+(wall?h*b/2:0),z+(wall?0:h*b/2)))}
@@precision.js@@
@@sheets.js@@
@@cafe/mesh.js@@
@@cafe/people.js@@
@@cafe/outside.js@@
@@cafe/inside.js@@
@@cafe/market.js@@
@@cafe/engine.js@@
 console.log("palette",inks.length)
 screenGL.addEventListener("webglcontextlost",()=>{lost=true;fallback()})
 return (r,l,g,args)=>{room=r;level=l;shimmer=g;return draw(...args)}
 }
 
const scenes=roomButtons,{min,max,floor}=Math
let room=4,level=1,shimmer=true,secondary
const primary=startv(screenGL,glyphs)
function current(){return room<5||room>=8?screenGL:$('soft')}
function draw(...args){
 screenGL.hidden=room>=5&&room<8;$('soft').hidden=!screenGL.hidden
 show(room)
 if(room<5||room>=8)return primary(room>=8?room-3:room,level,shimmer,args)
 secondary??=starts($('soft'),cafe)
 return secondary(room-5,level,shimmer,args)
}
@@ui.js@@
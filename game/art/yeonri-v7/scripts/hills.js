function hill(x,z,h,w,col){
 // Smooth height field, shared normals and coherent patches of distant woodland.
 function height(a,b){
  const u=(a-x)/w,v=(b-z)/w
  return h*Math.exp(-u*u-1.5*v*v)*(1+.086*sin(9*u+4*v)+.055*cos(16*u-8*v)+.025*sin(31*u+14*v)+.011*cos(62*u-29*v))
 }
 let prev=[]
 for(let i=0;i<=56;i++){
  let row=[]
  for(let j=0;j<=160;j++){
   let a=x+(j-80)*w/45,b=z+(i-43)*w/28,y=height(a,b)
   let dx=height(a-.28,b)-height(a+.28,b),dz=height(a,b-.28)-height(a,b+.28)
   const n=unit([C*dx+S*dz,.56,C*dz-S*dx]),p=P(a,y,b)
   row.push([p,n])
   if(i&&j){
    const v=.49+.17*sin(.32*a+.15*b)+.15*cos(.27*b-.5*a)+.11*sin(1.2*a-.72*b)+.05*cos(j*23+i*11)
    const k=ink(col[min(col.length-1,max(0,floor(v*col.length)))])
    for(const [pt,N] of [row[j],prev[j],prev[j-1],row[j],prev[j-1],row[j-1]])vert(pt,N,k)
   }
  }
  prev=row
 }
}

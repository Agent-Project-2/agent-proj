function fence(l,r,z){
 for(let x=l;x<r;x+=.207){
 let y=rand(.674,.925)
 rod([x,0,z],[x+rand(-.062,.062),y,z],.035,pick([oak,cedar,wood]),.027,5)
 }
 for(let y of [.232,.659])rod([l,y,z-.053],[r,y-.03,z-.053],.032,bamboo)
 for(let x=l;x<r;x+=.882)cyl(x,.468,z-.052,.057,.934,walnut)
 for(let j=0;j<221;j++){
 let x=rand(l,r),v=rand(z+.174,z+2.739),h=rand(.749,1.526)
 rod([x,0,v],[x,h,v],.021,moss,.012,4)
 seq(5,k=>{
 let a=k*2.398+2*x,y=h-.128*k,c=pick([leaf,moss,lettuce,willow])
 let pt=(r,t,s=0)=>[x+r*cos(a)+s*sin(a),y+t,v+r*sin(a)-s*cos(a)]
 q(c,pt(0,0),pt(.234,.166,.087),pt(.409,.097),pt(.197,.099,-.09))
 })
 }
}
function village(lane){
 seed=901;yard();clinic(lane)
 fence(6.55,34.035,-.362)
 for(let j=0;j<61;j++)tuft(rand(6.56,28.78),rand(-.767,-.419),rand(.6,1.437))
 tree(13.775,0,2.293,1.049)
 tree(19.846,0,2.026,1.351)
 tree(28.46,0,2.025,1.029)
 tree(7.924,0,2.096,1.205)
 tree(-5.77,0,2.16,1.116)
 for(let [x,z,w] of [[-6.97,.82,5.52],[37,-.42,5.436],[42,-1.334,5.15]]){
 at(x,0,z,0,()=>cottage(w))
 }
 for(let j=0;j<7;j++)at(7.41+j*5.291,0,-7.674+.307*sin(j),PI,()=>cottage(5.266))
 at(38,0,-4,PI/2,()=>cottage(7.56))
 let lines=[[[5.268,-1.244,4.651],[15.937,-1.089,5.387],[29,-.986,5.957],[38,-1.474,6.38]],[[7,-6.536,5.364],[21,-6.739,5.196],[33,-6.173,5.871]]]
 for(let row of lines)row.forEach(([x,z,h],i)=>{
 at(x,0,z,-PI/2,()=>pole(0,0,h,!i))
 let [X,Z,H]=i?row[i-1]:[-9,z+.521,h+.97]
 for(let [j,b] of [[-.871,0],[.423,0],[.871,0],[-.871,-.89]]){
 sag([x+.115,h+b-.146,z+j],[X+.115,H+b-.146,Z+j],.533+.129*j,shadow,1.126)
 }
 if(i&&z>-3)sag([x,h-1.26,z],[x+5.6,h-.842,-6.83],.73,iron)
 })
}
function cottage(w){
 let y=rand(2.36,3.197),c=pick([putty,cream,plaster,'c2885b'])
 box(0,y/2,1.78,w,y,3.56,c)
 box(0,.301,-.009,w,.602,.084,stone)
 for(let s of sides){
 board(s*(w*.5-.084),y/2,-.083,.123,y,.165,cedar)
 q(c,[s*w/2,y,0],[s*w/2,y+.677,1.727],[s*w/2,y,3.56])
 }
 for(let side of sides)at(side*(w*.5+.022),0,1.717,-side*PI/2,()=>{
 windowpane(0,1.337,0,1.25,1.079,false)
 board(0,.726,-.112,1.421,.081,.166,wood)
 box(0,.176,0,3.533,.342,.139,stone)
 })
 board(-.82,1.02,-.118,1.46,2.042,.186,cedar)
 windowpane(-.82,1.516,-.225,1.292,.862,false)
 windowpane(.997,1.31,-.084,1.516,1.222,false)
 box(-.82,.066,-.257,1.575,.133,.704,stone)
 roof(w+.167,y,2.241)
 if(rand()<.6){
 let x=w/2-.357
 cyl(x,.344,-.456,.304,.688,glass)
 for(let y of [.118,.532,.684])cyl(x,y,-.456,.321,.036,iron)
 }
}
function outside(){at(-1.349,0,.52,-.415,()=>village(false))}
function backdrop(){at(0,0,0,.357,landscape)}
function buildStreet(){
 model(()=>at(.747,0,8.967,-.758,()=>village(true)),()=>at(0,0,0,.849,landscape))
}
model(outside,backdrop);model(inside,beyond);buildStreet()
if(inks.length>=246)throw Error('Palette overflow')

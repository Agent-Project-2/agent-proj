function oldHall(){
 const x=-1.95
 box(x,.27,2.3,12.2,.54,4.9,stone)
 box(x,1.98,2.35,12,2.92,4.7,plaster)
 at(x,0,0,0,()=>roof(12.9,3.52,3,true))
 for(let j=-4;j<=2;j++){
  let a=j*1.97
  board(a,1.92,-.11,.17,3.08,.24,cedar)
  box(a,.46,-.13,.26,.38,.32,stone)
  if(j===2)continue
  let u=a+.98
  if(j!==0){
   windowpane(u,1.93,-.085,1.58,1.57,true)
   board(u,1.09,-.22,1.74,.11,.24,pine)
   if(j===-1||j===1)for(let k of [-1,1])at(u,1.72+k*.22,-.29,0,()=>{
     rod([-.87,-k*.154,0],[.87,k*.154,0],.086,wood,.044,4)
   })
  }
  for(let n=0;n<17;n++)box(u+rand(-.83,.83),rand(.54,1.035),-.026,rand(.04,.24),rand(.025,.08),.06,pick([stone,putty,latte]))
  for(let n=0;n<13;n++)tuft(u+rand(-.79,.79),rand(-.76,-.28),rand(.5,1.43))
 }
 for(let h of [.56,2.83,3.29])board(x,h,-.135,12,.125,.156,cedar)
 for(let j=0;j<5;j++)box(.98,.055+j*.107,-2.34+j*.458,3.13-j*.145,.112,.58,stone)
 greenDoor(.98,.535,-.227,1.86,false)
 for(let s of sides){
  board(.98+s*1.32,1.68,-1.23,.163,3.33,.18,bean)
  box(.98+s*1.32,.35,-1.23,.267,.7,.265,stone)
 }
 box(.98,3.16,-.79,3.44,.146,1.72,cedar)
 at(.98,0,-1.43,0,()=>roof(3.78,3.36,1.04,true))
 board(.98,3.118,-1.98,2.56,.614,.109,bean)
 sign(.98,3.118,-2.04,2.48,.531,5,putty)
 globe(.98,2.85,-.74,3.12,.72)
 globe(-2.86,2.91,-.345,3.4,.55)
 globe(3.44,2.91,-.345,3.4,.55)
 at(-5.47,0,-.94,0,()=>tree(0,0,0,1.04))
 for(let j=0;j<25;j++)tuft(rand(-6,-2),rand(-2.6,-.6),rand(.8,1.86))
}
model(()=>archiveFront(true),archiveHills)

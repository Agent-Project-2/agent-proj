function printed(id,x,y,z,w,col=navy){
 const [width,height,runs]=printing[id],k=w/width
 for(let j=0;j<runs.length;j+=3){
 let l=x+(runs[j]-width/2)*k,r=x+(runs[j+2]-width/2)*k,b=z+(height/2-runs[j+1])*k
 q(col,[l,y,b],[r,y,b],[r,y,b-k],[l,y,b-k])
 }
}
@@type.js@@function sheet(i,id=i,title=i){
 const cover=[teal,claret,glass,leaf,oak,indigo,cream,cedar][i]||cedar
 let folder=i===0||i===1||i===7
 const w=i===6?.402:.334,d=i===6?.25:.442
 box(0,.004,0,w,.008,d,cover)
 box(0,.014,0,w-.014,.012,d-.012,cream)
 if(i===6){
 box(0,.022,0,w,.005,d,linen)
 for(let s of [-1,1]){
 rod([s*.197,.026,.119],[0,.026,-.041],.0026,oak)
 rod([s*.197,.026,-.12],[s*.078,.026,.015],.0018,tin)
 }
 q(white,[-.198,.028,.123],[.198,.028,.123],[0,.028,-.039])
 printed(6,0,.029,.069,.153,pine)
 cyl(0,.031,-.035,.033,.009,claret,.033,20)
 cyl(0,.037,-.035,.024,.004,red,.024,20)
 for(let j=-1;j<=1;j++)box(j*.01,.04,-.035,.004,.002,.025,claret)
 }else if(folder){
 box(0,.024,0,w,.008,d,cover)
 box(-.145,.028,0,.027,.009,d,bean)
 box(.077,.024,.224,.131,.008,.043,cover)
 box(.022,.03,.076,.222,.003,.101,linen)
 printed(title,.022,.032,.081,.191,black)
 box(.016,.032,.046,.186,.002,.003,cedar)
 for(let s of [-1,1])cyl(-.145,.036,s*.136,.009,.007,brass)
 if(i===1){
 box(0,.032,-.072,w,.007,.012,bamboo)
 box(-.099,.034,0,.011,.006,d,chalk)
 for(let s of [-1,1])rod([ -.099,.042,-.072],[-.099+s*.059,.043,-.109],.004,chalk)
 }else{
 for(let j=0;j<3;j++)box(.069,.03,-.104-j*.022,.137,.003,.006,cream)
 cyl(.104,.034,-.171,.017,.006,brass)
 }
 }else{
 box(.002,.022,0,.313,.004,.417,white)
 box(0,.025,.176,.265,.002,.004,cover)
 printed(title,0,.026,.137,.196,black)
 box(0,.025,.095,.264,.002,.003,cover)
 for(let j=0;j<9;j++){
 let z=.068-j*.022
 if(i===2||i===4){
 box(0,.026,z,.264,.002,.002,steel)
 for(let x of [-.132,-.053,.132])box(x,.026,z-.011,.002,.002,.022,steel)
 }
 for(let a=0;a<3;a++){
 let l=-.121+a*.084,span=.028+.04*abs(sin(i+j*4+a))
 box(l+span*.5,.028,z-.011,span,.001,.004,a===0?navy:steel)
 }
 }
 if(i===3)for(let s of [-1,1])box(-.125,.028,.143,s>0?.035:.011,.003,s>0?.011:.035,claret)
 if(i===4)box(-.105,.026,.208,.062,.006,.033,iron)
 else for(let j=0;j<2;j++)box(-.125+j*.011,.027,.189,.004,.004,.045,tin)
 cyl(.091,.028,-.162,.026,.003,claret,.026,24)
 cyl(.091,.03,-.162,.021,.002,white,.021,24)
 for(let j=-1;j<=1;j++)box(.091+j*.009,.032,-.162,.005,.002,.025,claret)
 rod([-.076,.028,-.153],[-.045,.028,-.174],.003,indigo)
 rod([-.045,.028,-.174],[.007,.028,-.144],.003,indigo)
 }
 refine(()=>{},()=>documentFinish(i,w,d))
 pin(id,0,.033,0,w,d)
}

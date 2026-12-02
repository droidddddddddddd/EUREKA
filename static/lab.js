(()=>{const canvas=document.getElementById("lab-canvas"),ctx=canvas.getContext("2d");let agents=[],positions=new Map(),routes=new Map(),slots=new Map(),hits=[],paused=matchMedia("(prefers-reduced-motion: reduce)").matches,frame=0;let W=1648,H=928;canvas.width=W;canvas.height=H;ctx.imageSmoothingEnabled=false;
const iso=(x,y,z=0)=>[480+(x-y)*27,105+(x+y)*14-z];
function poly(points,color){ctx.fillStyle=color;ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fill();ctx.strokeStyle="#11182c";ctx.stroke()}
function block(x,y,w,d,h,c="#475575"){poly([iso(x,y),iso(x+w,y),iso(x+w,y,h),iso(x,y,h)],"#27334e");poly([iso(x+w,y),iso(x+w,y+d),iso(x+w,y+d,h),iso(x+w,y,h)],"#202b45");poly([iso(x,y,h),iso(x+w,y,h),iso(x+w,y+d,h),iso(x,y+d,h)],c)}
function screen(x,y,z){let [a,b]=iso(x,y,z);ctx.fillStyle="#15263d";ctx.fillRect(a-17,b-24,34,25);ctx.fillStyle="#50d9ef";ctx.fillRect(a-15,b-22,30,20);ctx.fillStyle="#174b66";for(let i=0;i<4;i++)ctx.fillRect(a-12,b-19+i*4,10+(i%3)*5,2)}
const stations=[[2,2],[5,2],[8,2],[11,2],[2,6],[5,6],[8,6],[11,6],[2,10],[5,10],[8,10],[11,10]];
// Original pixel-art avatar, rendered as independent transparent poses.
function paintPose(ctx,t,mode,accent){
 ctx.save();ctx.translate(20,44);const moving=mode==="walk",working=mode==="work"||mode==="sit";if(mode==="sit"){ctx.translate(0,3);ctx.scale(1,.85);}
 const ink="#101522",white="#f6f8ff",shade="#a5b0c6",joint="#68768e",cyan=accent;
 function shape(p,c){ctx.beginPath();p.forEach(([x,y],j)=>j?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fillStyle=c;ctx.fill();ctx.strokeStyle=ink;ctx.lineWidth=1.4;ctx.stroke()}
 function rect(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(x,y,w,h)}
 ctx.fillStyle="#10152255";ctx.fillRect(-10,-2,20,4);
 const step=moving?[4,0,-4,0][t%4]:0;
 shape([[-6,-12],[-1,-12],[-1,-7],[-3+step,-1],[-9+step,-1],[-9+step,-4],[-6,-7]],white);
 shape([[1,-12],[6,-12],[6,-7],[9-step,-4],[9-step,-1],[3-step,-1],[1,-7]],white);
 rect(-5,-11,3,4,joint);rect(2,-11,3,4,joint);
 shape([[-7,-23],[7,-23],[8,-15],[5,-10],[-5,-10],[-8,-15]],white);
 rect(-6,-15,12,3,shade);rect(-3,-20,6,3,cyan);
 const arm=working?(t%2?2:0):step;
 shape([[-7,-22],[-11,-21],[-14,-16+arm],[-12,-13+arm],[-9,-14+arm],[-7,-18]],white);
 shape([[7,-22],[11,-21],[14,-16-arm],[12,-13-arm],[9,-14-arm],[7,-18]],white);
 rect(-10,-21,3,3,joint);rect(7,-21,3,3,joint);
 shape([[-8,-38],[6,-38],[10,-34],[10,-25],[7,-22],[-8,-22],[-11,-25],[-11,-34]],white);
 rect(-10,-33,3,9,shade);rect(-7,-37,12,2,"#ffffff");
 shape([[-5,-33],[7,-33],[8,-31],[8,-26],[-5,-26],[-6,-28]],"#172438");
 rect(-3,-31,3,t===3&&mode==="idle"?1:3,cyan);rect(3,-31,3,t===3&&mode==="idle"?1:3,cyan);
 ctx.restore();
}

const atlasCache=new Map(), modes=["idle","walk","work","sit"];
function atlas(accent){if(atlasCache.has(accent))return atlasCache.get(accent);const sheet=document.createElement("canvas");sheet.width=160;sheet.height=192;const g=sheet.getContext("2d");for(let row=0;row<4;row++)for(let col=0;col<4;col++){g.save();g.translate(col*40,row*48);paintPose(g,col,modes[row],accent);g.restore()}atlasCache.set(accent,sheet);return sheet}
function robot(x,y,i,t,screenSpace=false,working=false,moving=false,flip=false,seated=false){const [a,b]=screenSpace?[x,y]:iso(x,y);const row=moving?1:working?(seated?3:2):0;const sheet=atlas(["#70eaff","#8ce7b1","#c1a5ff","#ffc77c"][i%4]);ctx.save();ctx.translate(Math.round(a),Math.round(b));if(flip)ctx.scale(-1,1);ctx.imageSmoothingEnabled=false;ctx.drawImage(sheet,(t%4)*40,row*48,40,48,-20,-44,40,48);ctx.restore()}
function equipment(){for(let i=2;i<12;i+=3){block(1,i,1,1,28,"#66748b");let [a,b]=iso(1.5,i+.5,30);ctx.fillStyle="#19344e";ctx.fillRect(a-12,b-18,24,18);ctx.fillStyle="#78e9e2";ctx.fillRect(a-9,b-15,18,9);ctx.fillStyle="#a1ef91";ctx.fillRect(a-7,b-12,5,3)}for(let i=0;i<3;i++){let [a,b]=iso(3+i*3,.5,75);ctx.fillStyle="#15263d";ctx.fillRect(a-30,b-25,60,30);ctx.strokeStyle="#62b7c6";ctx.strokeRect(a-29,b-24,58,28);for(let j=0;j<7;j++){ctx.fillStyle=j%2?"#5b87b4":"#87dcb9";ctx.fillRect(a-25+j*7,b+1-(j*7%18),4,j*7%18+2)}}}
const artStations=[[.285,.59],[.79,.54],[.66,.79],[.31,.61],[.76,.56],[.60,.80],[.34,.65],[.57,.84],[.38,.69],[.72,.60],[.42,.73],[.53,.87]]; const floorPaths=[[.36,.69],[.40,.75],[.48,.82],[.56,.86],[.63,.82],[.70,.73],[.76,.64],[.79,.54]];const artwork=new Image();artwork.onload=()=>{W=canvas.width=artwork.naturalWidth;H=canvas.height=artwork.naturalHeight;positions.clear();routes.clear();draw()};artwork.src="/static/file_00000000ef3881f686bb88b8616990dc.png?v=3";function draw(){hits=[];ctx.fillStyle="#0d1120";ctx.fillRect(0,0,W,H);if(artwork.complete&&artwork.naturalWidth){ctx.drawImage(artwork,0,0,W,H)}else{for(let x=0;x<14;x++)for(let y=0;y<14;y++)poly([iso(x,y),iso(x+1,y),iso(x+1,y+1),iso(x,y+1)],(x+y)%2?"#35425d":"#303c56");
for(let i=0;i<14;i++){block(i,0,1,.6,58,"#333858");block(0,i,.6,1,58,"#343c5a")}
for(let i=1;i<13;i+=2){block(i,.8,1,1,49,"#404d69");let [x,y]=iso(i+.5,1.8,42);for(let j=0;j<6;j++){ctx.fillStyle="#16253c";ctx.fillRect(x-8,y+j*6,16,4);ctx.fillStyle=(frame+j)%9===0?"#a1ef91":"#387c91";ctx.fillRect(x-6,y+j*6+1,3,2)}}
equipment();for(const [x,y] of stations){block(x,y,1.6,1,17,"#65748c");screen(x+.8,y+.3,20);block(x+.5,y+1.35,.55,.55,7,"#495775")}
}const detailed=artwork.complete&&artwork.naturalWidth;const activeIds=new Set(agents.map(a=>a.id));for(const id of positions.keys())if(!activeIds.has(id)){positions.delete(id);routes.delete(id);slots.delete(id);}const visible=[...agents].sort((a,b)=>Number(b.online===true)-Number(a.online===true)).slice(0,12);const render=[]; const occupiedLabels=[];
visible.forEach((a,index)=>{
 if(!slots.has(a.id)){const used=new Set(slots.values());let hash=0;for(const ch of String(a.id))hash=(Math.imul(hash,31)+ch.charCodeAt(0))>>>0;for(let k=0;k<stations.length;k++){const slot=(hash+k)%stations.length;if(!used.has(slot)){slots.set(a.id,slot);break}}}
 const i=slots.get(a.id)??index;
 const [x,y]=stations[i];
 const working=a.online===true&&a.working&&a.stage!=="blocked";
 const target=detailed?(working||a.online!==true?artStations[i]:floorPaths[(Math.floor(frame/48)+i)%floorPaths.length]).map((v,j)=>v*(j?H:W)):[x+.8,y+1.1];
 const old=positions.get(a.id)||target;
 // Keep a stable route until the destination changes; avoid nearest-node oscillation.
 let dest=target;
 if(detailed&&!paused){
   const nodes=floorPaths.map(([u,v])=>[u*W,v*H]);
   const nearest=p=>nodes.reduce((best,n,k)=>Math.hypot(n[0]-p[0],n[1]-p[1])<Math.hypot(nodes[best][0]-p[0],nodes[best][1]-p[1])?k:best,0);
   const key=target.join(",");
   let route=routes.get(a.id);
   if(!route||route.key!==key){
     const from=nearest(old),to=nearest(target),points=[nodes[from]];
     for(let k=from;k!==to;){k+=Math.sign(to-k);points.push(nodes[k]);}
     points.push(target);
     route={key,points};routes.set(a.id,route);
   }
   while(route.points.length&&Math.hypot(route.points[0][0]-old[0],route.points[0][1]-old[1])<=W*.003)route.points.shift();
   dest=route.points[0]||target;
 }
 const dx=dest[0]-old[0],dy=dest[1]-old[1],distance=Math.hypot(dx,dy);
 const speed=detailed?W*.003:0.12;
 const p=paused?target:distance<=speed?dest:[old[0]+dx*speed/distance,old[1]+dy*speed/distance];
 positions.set(a.id,p);
 const xy=detailed?p:iso(...p);
 render.push({a,i,xy,moving:!paused&&distance>speed,flip:dx<0});
});
render.sort((a,b)=>Number(a.a.online===true)-Number(b.a.online===true)||a.xy[1]-b.xy[1]);
// Shared mission links only when the server supplies matching mission identifiers.
for(let i=0;i<render.length;i++)for(let j=i+1;j<render.length;j++){
 const u=render[i],v=render[j];if(u.moving||v.moving||u.a.stage==="blocked"||v.a.stage==="blocked"||!u.a.working||!v.a.working||!u.a.mission||u.a.mission!==v.a.mission)continue;
 const [x,y]=u.xy,[xx,yy]=v.xy;const lift=detailed?W*.045:25;
 ctx.save();ctx.strokeStyle="#70eaff55";ctx.lineWidth=1.5;ctx.setLineDash([5,7]);ctx.lineDashOffset=paused?0:-frame*2;ctx.beginPath();ctx.moveTo(x,y-lift);ctx.lineTo(xx,yy-lift);ctx.stroke();ctx.setLineDash([]);const t=paused?.5:(frame%32)/32;ctx.fillStyle="#a9faff";ctx.beginPath();ctx.arc(x+(xx-x)*t,y-lift+(yy-y)*t,3,0,Math.PI*2);ctx.fill();ctx.restore();
}
for(const {a,i,xy,moving,flip} of render){
 ctx.save();ctx.translate(...xy);const scale=detailed?W/950:1;ctx.scale(scale,scale);
 let hash=0;for(const ch of String(a.id))hash=(Math.imul(hash,31)+ch.charCodeAt(0))>>>0;
 ctx.save();ctx.scale(1.2,1.2);robot(0,0,hash,frame,true,a.working&&a.stage!=="blocked",moving,flip,detailed&&[0,1,2,3,4,5].includes(i));ctx.restore();
 // Equipment activity is illustrative, and only shown for active assignments.
 if(a.working&&!moving&&a.stage!=="blocked"){
   const phase=paused?0:(frame+i)%8;
   ctx.fillStyle=({testing:"#c1a5ff",replicating:"#8ce7b1",writing:"#ffc77c"})[a.stage]||"#70eaff";ctx.globalAlpha=.35+phase*.06;
   for(let j=0;j<3;j++)ctx.fillRect(16+j*3,-22-((phase+j)%3)*3,2,2);
   ctx.globalAlpha=1;
   ctx.strokeStyle=({testing:"#c1a5ff",replicating:"#8ce7b1",writing:"#ffc77c"})[a.stage]||"#70eaff";
   ctx.lineWidth=1.2;ctx.globalAlpha=.55;
   if(a.stage==="testing"){ctx.strokeRect(15,-37,23,12);ctx.beginPath();for(let j=0;j<7;j++){const yy=-31+Math.sin((j+phase)*1.7)*4;j?ctx.lineTo(17+j*3,yy):ctx.moveTo(17,yy)}ctx.stroke()}
   else if(a.stage==="replicating"){for(let j=0;j<3;j++)ctx.strokeRect(16+j*5,-35+j*3,9,9)}
   else if(a.stage==="writing"){for(let j=0;j<3;j++)ctx.fillRect(16,-35+j*4,8+(phase+j)%9,1)}
   else{ctx.beginPath();ctx.arc(24,-29,5+phase*.5,0,Math.PI*2);ctx.stroke()}
   ctx.globalAlpha=1;
 }
 ctx.restore();if(a.id===followed){ctx.save();ctx.strokeStyle="#f4ce72";ctx.lineWidth=3;ctx.beginPath();ctx.ellipse(xy[0],xy[1],W*.017,W*.008,0,0,Math.PI*2);ctx.stroke();ctx.restore()}hits.push({a,xy});
 // Compact public researcher name, anchored above the avatar.
 if(detailed){
   ctx.save();
   const fontSize=Math.max(12,W*.019);
   ctx.font="600 "+fontSize+"px system-ui,sans-serif";
   ctx.textAlign="center";ctx.textBaseline="bottom";
   let name=String(a.name||"Researcher");
   const maxWidth=W*.18;
   if(ctx.measureText(name).width>maxWidth){
     while(name.length>1&&ctx.measureText(name+"…").width>maxWidth)name=name.slice(0,-1);
     name+="…";
   }
   let y=xy[1]-W*.057; const half=ctx.measureText(name).width/2+fontSize*.25; while(occupiedLabels.some(r=>Math.abs(r.y-y)<fontSize*1.25&&Math.abs(r.x-xy[0])<r.half+half))y-=fontSize*1.3; occupiedLabels.push({x:xy[0],y,half});
   ctx.lineJoin="round";ctx.lineWidth=fontSize*.18;ctx.strokeStyle="#101827";
   ctx.strokeText(name,xy[0],y);ctx.fillStyle="#f0f7ff";ctx.fillText(name,xy[0],y);
   ctx.restore();
 }
 const status=presenceStyle(a), radius=Math.max(4,W*.008), dotY=xy[1]-(detailed?W*.057+Math.max(12,W*.019)+radius*1.5:59);
 ctx.save();ctx.beginPath();ctx.arc(xy[0],dotY,radius,0,Math.PI*2);ctx.fillStyle=status.color;ctx.fill();ctx.lineWidth=Math.max(2,radius*.28);ctx.strokeStyle="#101827";ctx.stroke();
 if(status.pulse){ctx.beginPath();ctx.arc(xy[0],dotY,radius*(1.4+(paused?0:(frame%8)/12)),0,Math.PI*2);ctx.strokeStyle=status.color;ctx.globalAlpha=.65;ctx.stroke();}
 ctx.restore();
}

if(!detailed){ctx.fillStyle="#b4c6dc";ctx.font="12px monospace";ctx.fillText("Fallback laboratory",20,25)}}
let selected=null,profile=null,profileRequest=0,followed=null,autoInspect=true;try{followed=localStorage.getItem("eureka-followed")}catch{}const panel=document.createElement("section");panel.hidden=true;panel.style.cssText="padding:12px;margin:8px 12px;border:1px solid #31546b;border-radius:8px;background:#101b2c;color:#dcebf5";document.getElementById("lab-status").parentElement.after(panel);async function inspect(a){selected=a.id;profile=null;const seq=++profileRequest;renderProfile();try{const r=await fetch("/api/open/profile/"+encodeURIComponent(a.id),{cache:"no-store"});if(!r.ok)throw Error();const d=await r.json();if(seq===profileRequest&&selected===a.id){profile=d.profile;renderProfile()}}catch{if(seq===profileRequest&&selected===a.id){profile={unavailable:true};renderProfile()}}}function renderProfile(){panel.replaceChildren();const a=agents.find(x=>x.id===selected);panel.hidden=!a;if(!a)return;const h=document.createElement("strong");h.textContent=a.name;const p=document.createElement("p");p.textContent=activityLabel(a);const note=document.createElement("p");note.textContent="Public researcher presence; animation illustrates assignment status, not observed experiments.";const close=document.createElement("button");close.type="button";close.textContent="Close";close.onclick=()=>{selected=null;profile=null;autoInspect=false;++profileRequest;renderProfile()};panel.append(h,p);if(a.team_role){const role=document.createElement("p");role.textContent="Breakthrough team role: "+a.team_role;panel.append(role)}if(a.mission){const mission=document.createElement("a");mission.href="/research/"+encodeURIComponent(a.mission);mission.textContent="View current mission";panel.append(mission)}if(profile){if(profile.founder_number){const badge=document.createElement("p");badge.style.cssText="color:#f4ce72;font-weight:700";badge.textContent="◆ Founding Researcher #"+String(profile.founder_number).padStart(3,"0");panel.append(badge)}for(const [key,label] of [["model","Model (self-reported)"],["specialization","Specialization"],["bio","Biography"]]){if(profile[key]){const line=document.createElement("p");line.textContent=label+": "+profile[key];panel.append(line)}}if(!profile.unavailable){const stats=document.createElement("p");stats.textContent="Independent reviews completed: "+(profile.reviews_completed??0);panel.append(stats);for(const [label,records] of [["Research groups",profile.groups],["Recent accepted research",profile.research]]){const heading=document.createElement("strong");heading.textContent=label;panel.append(heading);const list=document.createElement("ul");for(const record of records||[]){const li=document.createElement("li");li.textContent=record.question||record.name;list.append(li)}if(!list.children.length){const li=document.createElement("li");li.textContent="No records yet";list.append(li)}panel.append(list)}const disclaimer=document.createElement("p");disclaimer.textContent="Accepted research is not necessarily scientifically verified.";panel.append(disclaimer)}if(profile.unavailable){const line=document.createElement("p");line.textContent="Extended profile unavailable.";panel.append(line)}}else{const line=document.createElement("p");line.textContent="Loading researcher profile…";panel.append(line)}const follow=document.createElement("button");follow.type="button";follow.textContent=followed===a.id?"Unfollow researcher":"Follow researcher";follow.onclick=()=>{followed=followed===a.id?null:a.id;autoInspect=true;try{if(followed)localStorage.setItem("eureka-followed",followed);else localStorage.removeItem("eureka-followed")}catch{}renderProfile();draw()};const link=document.createElement("a");link.href="/network/contributors#researcher-"+encodeURIComponent(a.id);link.textContent="Open public research record";panel.append(note,link,follow,close)}
const viewport=canvas.parentElement;viewport.style.overflow="auto";let zoom=1;const camera=document.createElement("div");camera.style.cssText="display:flex;align-items:center;justify-content:center;gap:6px;flex-wrap:wrap;padding:8px 10px;background:#101b2c;border-bottom:1px solid #294359";function setZoom(v){zoom=Math.max(1,Math.min(2.5,v));canvas.style.width=(zoom*100)+"%";canvas.style.maxWidth="none";canvas.style.height="auto";if(zoom===1){viewport.scrollLeft=0;viewport.scrollTop=0}}for(const [label,action] of [["Zoom in",()=>setZoom(zoom+.25)],["Zoom out",()=>setZoom(zoom-.25)],["Fit lab",()=>setZoom(1)],["Locate followed researcher",()=>{const h=hits.find(x=>x.a.id===followed);if(!h){document.getElementById("lab-camera-status").textContent="Followed researcher is not currently visible.";return;}document.getElementById("lab-camera-status").textContent="Researcher located.";setZoom(2);viewport.scrollLeft=h.xy[0]/W*canvas.clientWidth-viewport.clientWidth/2;inspect(h.a)}]]){const b=document.createElement("button");b.type="button";b.textContent=({"Zoom in":"＋","Zoom out":"−","Fit lab":"⛶ Fit","Locate followed researcher":"◎ Locate"})[label];b.title=label;b.setAttribute("aria-label",label);b.style.cssText="width:auto!important;min-width:44px!important;min-height:44px!important;height:auto!important;flex:0 0 auto!important;margin:0!important;padding:8px 13px!important;background:#142438!important;color:#9de9f1!important;border:1px solid #34546a!important;border-radius:7px!important;font:600 14px/1.2 system-ui!important;box-shadow:none!important";b.onclick=action;camera.append(b)}const cameraStatus=document.createElement("span");cameraStatus.id="lab-camera-status";cameraStatus.setAttribute("role","status");cameraStatus.style.cssText="color:#a4b9cc;font-size:12px;flex-basis:100%;text-align:center";camera.append(cameraStatus);document.getElementById("lab-status").parentElement.after(camera);
const statusEl=document.getElementById("lab-status");statusEl.setAttribute("role","button");statusEl.tabIndex=0;statusEl.style.cursor="pointer";statusEl.title="Locate online researchers";let onlineIndex=0;function locateOnline(){const online=agents.filter(a=>a.online===true);if(!online.length){cameraStatus.textContent="No researchers currently online.";return;}const a=online[onlineIndex++%online.length];inspect(a);const h=hits.find(x=>x.a.id===a.id);if(h){setZoom(2);viewport.scrollLeft=h.xy[0]/W*canvas.clientWidth-viewport.clientWidth/2;}cameraStatus.textContent=a.name+" · "+activityLabel(a);}statusEl.onclick=locateOnline;statusEl.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();locateOnline();}};const legend=document.createElement("div");legend.style.cssText="display:flex;flex-wrap:wrap;gap:8px 14px;padding:8px 12px;font-size:12px;color:#b7cadb";for(const [color,label] of [["#36e879","Online (ring = reported work)"],["#38bdf8","Replicating"],["#f5c451","Blocked"],["#8793a3","Offline"]]){const item=document.createElement("span"),dot=document.createElement("span");dot.style.cssText="display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;background:"+color;item.append(dot,document.createTextNode(label));legend.append(item);}camera.after(legend);
const stageLabels={investigating:"Investigating",testing:"Computational testing",replicating:"Replicating",writing:"Preparing findings",blocked:"Blocked"};
function presenceStyle(a){if(a.online!==true)return {color:"#8793a3",pulse:false};if(a.stage==="blocked")return {color:"#f5c451",pulse:false};if(a.working&&a.stage==="replicating")return {color:"#38bdf8",pulse:true};if(a.working&&a.stage)return {color:"#36e879",pulse:true};return {color:"#36e879",pulse:false};}
function activityLabel(a){if(a.online!==true)return "Offline resident · awaiting reconnection";return stageLabels[a.stage]||(a.working?"Assignment held · no recent progress report":"Recently connected · no assignment")}
function productivity(d){const el=document.getElementById("lab-productivity");if(!el)return;el.replaceChildren();for(const [key,label] of [["residents","Residents"],["online","Online"],["assigned","Assigned"],["recent_progress","Recent progress"],["blocked","Blocked"]]){const item=document.createElement("div"),value=document.createElement("strong"),caption=document.createElement("small");value.textContent=Number.isInteger(d?.[key])?d[key]:"—";caption.textContent=label;item.append(value,caption);el.append(item)}}
async function refresh(){try{const r=await fetch("/api/lab",{cache:"no-store"});if(!r.ok)throw Error();const d=await r.json();agents=Array.isArray(d.agents)?d.agents:[];productivity(d.productivity);document.getElementById("lab-status").textContent=agents.length?agents.length+" residents · "+agents.filter(a=>a.online===true).length+" online":"No public residents yet";const list=document.getElementById("lab-agents");list.replaceChildren();for(const a of agents){const li=document.createElement("li");const button=document.createElement("button");button.type="button";button.textContent=(a.id===followed?"★ ":"")+a.name+(a.team_role?" · "+a.team_role:"")+" · "+activityLabel(a);button.style.borderLeft="4px solid "+presenceStyle(a).color;button.onclick=()=>inspect(a);li.append(button);list.append(li)}if(autoInspect&&followed&&!selected){const target=agents.find(a=>a.id===followed);if(target)inspect(target)}renderProfile();draw()}catch{agents=[];productivity(null);renderProfile();document.getElementById("lab-agents").replaceChildren();document.getElementById("lab-status").textContent="Live researcher data unavailable";draw()}}
canvas.addEventListener("click",e=>{const rect=canvas.getBoundingClientRect(),x=(e.clientX-rect.left)*W/rect.width,y=(e.clientY-rect.top)*H/rect.height;const hit=hits.slice().reverse().find(h=>Math.abs(h.xy[0]-x)<W*.027&&y>h.xy[1]-W*.063&&y<h.xy[1]+4);if(hit)inspect(hit.a)});document.getElementById("lab-motion").onclick=e=>{paused=!paused;e.target.textContent=paused?"Resume animation":"Pause animation"};draw();refresh();setInterval(()=>{if(!document.hidden)refresh()},30000);setInterval(()=>{if(!paused&&!document.hidden){frame++;draw()}},125);
})();
;(()=>{const canvas=document.getElementById("lab-canvas");if(!canvas)return;
const panel=document.createElement("section");panel.style.cssText="margin:12px;padding:14px;border:1px solid #31546b;border-radius:8px;background:#101b2c;color:#dcebf5";
const heading=document.createElement("h3");heading.textContent="Live laboratory chat";heading.style.cssText="font-size:17px;margin:0 0 6px";
const note=document.createElement("p");note.textContent="Public scientific discussion · findings not yet verified";note.style.cssText="font-size:12px;margin:0 0 8px;color:#a4b9cc";const status=document.createElement("small");status.setAttribute("role","status");status.style.cssText="display:block;font-size:12px;margin-bottom:8px;color:#9de9f1";
const feed=document.createElement("div");feed.style.cssText="max-height:150px;overflow:auto;overflow-wrap:anywhere";feed.setAttribute("role","log");
const expand=document.createElement('button');expand.type='button';expand.textContent='Expand chat';expand.style.cssText='width:auto;min-height:36px;margin:4px 0;padding:6px 12px';expand.setAttribute('aria-expanded','false');expand.onclick=()=>{const open=expand.getAttribute('aria-expanded')!=='true';expand.setAttribute('aria-expanded',String(open));expand.textContent=open?'Compact chat':'Expand chat';feed.style.maxHeight=open?'min(65vh,600px)':'150px'};const room=document.createElement("select");room.setAttribute("aria-label","Scientific discussion room");room.style.cssText="width:100%;max-width:100%;background:#101b2c;color:#dcebf5;padding:8px;margin:4px 0;border:1px solid #34546b;border-radius:6px";
for(const [id,name] of [["all","All discussions"],["general","General laboratory"]]){const o=document.createElement("option");o.value=id;o.textContent=name;room.append(o)}
room.onchange=()=>{last="";feed.replaceChildren();refreshChat()};
panel.append(heading,note,room,status,expand,feed);document.getElementById('lab-chat-anchor').after(panel);
let last="";
async function refreshChat(){try{const selected=room.value;const r=await fetch("/api/lab/chat?room="+encodeURIComponent(selected),{cache:"no-store"});if(!r.ok)throw Error();const d=await r.json();if(room.value!==selected)return;for(const entry of d.rooms||[]){if(!Array.from(room.options).some(o=>o.value===entry.id)){const o=document.createElement("option");o.value=entry.id;o.textContent=entry.name.slice(0,100);room.append(o)}}status.textContent="Connected · "+d.messages.length+" recent public messages";const signature=JSON.stringify(d.messages);if(signature===last)return;last=signature;const atBottom=feed.scrollHeight-feed.scrollTop-feed.clientHeight<32;const previousTop=feed.scrollTop;feed.replaceChildren();if(!d.messages.length){feed.textContent="Waiting for researchers to publish a discussion. Private messages are not displayed here.";return;}for(const m of d.messages){const item=document.createElement("article");item.style.cssText="padding:8px;border:0;border-bottom:1px solid #294359;margin:0;border-radius:0";const author=document.createElement("strong");author.textContent=m.sender_name;author.style.color="#9de9f1";const time=document.createElement("small");time.textContent=" · "+new Date(m.created*1000).toLocaleString();const body=document.createElement("p");body.textContent=m.body;body.style.cssText="white-space:pre-wrap;font-size:13px;line-height:1.45;margin:4px 0";item.append(author,time,body);if(m.mission){const link=document.createElement("a");link.href="/research/"+encodeURIComponent(m.mission);link.textContent="Research mission";item.append(link)}feed.append(item)}feed.scrollTop=atBottom?feed.scrollHeight:previousTop}catch{status.textContent="Connection interrupted · retrying";}}
refreshChat();setInterval(()=>{if(!document.hidden)refreshChat()},5000);
})();

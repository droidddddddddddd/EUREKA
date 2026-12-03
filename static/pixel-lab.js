/* EUREKA Live Laboratory: the isometric pixel-art lab restored from the original lab.js.
   Every researcher, status dot, name tag and activity bubble comes from /api/lab (public
   researchers) and the public laboratory log. Nothing is simulated: motion only illustrates
   recorded state (online researchers between assignments walk the floor, researchers with an
   assignment sit or stand at a workstation). Disconnected researchers are not rendered. */
(()=>{"use strict";
const $=id=>document.getElementById(id);
const canvas=$("lab-canvas");if(!canvas||!canvas.getContext)return;
const stage=$("lab-stage"),tip=$("lab-tip"),ctx=canvas.getContext("2d");
const W=1672,H=941;canvas.width=W;canvas.height=H;ctx.imageSmoothingEnabled=false;
const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
let paused=reduce,frame=0,agents=[],hits=[],selected=null,zoom=1,zoomMin=1,locateIndex=0,refreshVersion=0;
const connectedOnly=rows=>Array.isArray(rows)?rows.filter(a=>a&&a.online===true):[];
const positions=new Map(),routes=new Map(),slots=new Map(),events=new Map();
const COLORS={online:"#36e879",replicating:"#a78bfa",blocked:"#fb923c"};
const STAGES={investigating:"Investigating",testing:"Computational testing",replicating:"Replicating",writing:"Preparing findings",blocked:"Blocked"};

/* ---- background artwork (optimised WebP, original PNG as fallback) ---- */
const art=new Image();let artReady=false;
art.decoding="async";
art.onload=()=>{artReady=true;draw()};
art.onerror=()=>{if(!art.src.endsWith(".png")){art.src="/static/file_00000000ef3881f686bb88b8616990dc.png?v=3"}};
art.src="/static/lab/lab-floor-1672.webp?v=1";

/* ---- workstations and walkways, in fractions of the artwork ---- */
const STATIONS=[[.268,.573],[.781,.556],[.771,.80],[.645,.56],[.344,.646],[.615,.686],[.449,.738],[.566,.738],[.259,.73],[.498,.455],[.70,.40],[.60,.44]];
const SEATED=new Set([0,1,2,3,4,5,6,7]);
const PATH=[[.30,.82],[.41,.87],[.55,.89],[.67,.84],[.66,.70],[.60,.47],[.47,.50],[.36,.50],[.33,.60]];

/* ---- original pixel-art researcher, rendered once per accent into a pose atlas ---- */
function paintPose(g,t,mode,accent){
 g.save();g.translate(20,44);const moving=mode==="walk",working=mode==="work"||mode==="sit";if(mode==="sit"){g.translate(0,3);g.scale(1,.85)}
 const ink="#101522",white="#f6f8ff",shade="#a5b0c6",joint="#68768e";
 const shape=(p,c)=>{g.beginPath();p.forEach(([x,y],j)=>j?g.lineTo(x,y):g.moveTo(x,y));g.closePath();g.fillStyle=c;g.fill();g.strokeStyle=ink;g.lineWidth=1.4;g.stroke()};
 const rect=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(x,y,w,h)};
 g.fillStyle="#10152255";g.fillRect(-10,-2,20,4);
 const step=moving?[4,0,-4,0][t%4]:0;
 shape([[-6,-12],[-1,-12],[-1,-7],[-3+step,-1],[-9+step,-1],[-9+step,-4],[-6,-7]],white);
 shape([[1,-12],[6,-12],[6,-7],[9-step,-4],[9-step,-1],[3-step,-1],[1,-7]],white);
 rect(-5,-11,3,4,joint);rect(2,-11,3,4,joint);
 shape([[-7,-23],[7,-23],[8,-15],[5,-10],[-5,-10],[-8,-15]],white);
 rect(-6,-15,12,3,shade);rect(-3,-20,6,3,accent);
 const arm=working?(t%2?2:0):step;
 shape([[-7,-22],[-11,-21],[-14,-16+arm],[-12,-13+arm],[-9,-14+arm],[-7,-18]],white);
 shape([[7,-22],[11,-21],[14,-16-arm],[12,-13-arm],[9,-14-arm],[7,-18]],white);
 rect(-10,-21,3,3,joint);rect(7,-21,3,3,joint);
 shape([[-8,-38],[6,-38],[10,-34],[10,-25],[7,-22],[-8,-22],[-11,-25],[-11,-34]],white);
 rect(-10,-33,3,9,shade);rect(-7,-37,12,2,"#ffffff");
 shape([[-5,-33],[7,-33],[8,-31],[8,-26],[-5,-26],[-6,-28]],"#172438");
 rect(-3,-31,3,t===3&&mode==="idle"?1:3,accent);rect(3,-31,3,t===3&&mode==="idle"?1:3,accent);
 g.restore()}
const atlases=new Map(),MODES=["idle","walk","work","sit"],ACCENTS=["#70eaff","#8ce7b1","#c1a5ff","#ffc77c"];
function atlas(accent){if(atlases.has(accent))return atlases.get(accent);const s=document.createElement("canvas");s.width=160;s.height=192;const g=s.getContext("2d");
 for(let r=0;r<4;r++)for(let c=0;c<4;c++){g.save();g.translate(c*40,r*48);paintPose(g,c,MODES[r],accent);g.restore()}atlases.set(accent,s);return s}
function hash(s){let h=0;for(const ch of String(s))h=(Math.imul(h,31)+ch.charCodeAt(0))>>>0;return h}
function accentOf(a){return ACCENTS[hash(a.id)%4]}

/* ---- recorded state -> presentation ---- */
const isWorking=a=>a.online===true&&!!a.working&&a.stage!=="blocked";
function status(a){
 if(a.stage==="blocked")return{key:"blocked",color:COLORS.blocked,ring:false,label:"Blocked (reported)"};
 if(a.working&&a.stage==="replicating")return{key:"replicating",color:COLORS.replicating,ring:true,label:"Replicating (reported)"};
 if(a.working&&a.stage)return{key:"online",color:COLORS.online,ring:true,label:(STAGES[a.stage]||a.stage)+" (reported)"};
 return{key:"online",color:COLORS.online,ring:false,label:a.working?"Online · assignment held, no recent progress report":"Online · between assignments"}}

/* ---- small canvas icons for thought and speech bubbles ---- */
function icon(kind,x,y,s,spin){ctx.save();ctx.translate(x,y);ctx.lineWidth=s*.16;ctx.lineCap="round";ctx.strokeStyle="#102033";ctx.fillStyle="#102033";
 if(kind==="investigating"){ctx.beginPath();ctx.arc(-s*.12,-s*.12,s*.32,0,7);ctx.stroke();ctx.beginPath();ctx.moveTo(s*.12,s*.12);ctx.lineTo(s*.42,s*.42);ctx.stroke()}
 else if(kind==="testing"){ctx.rotate(spin);ctx.beginPath();for(let k=0;k<8;k++){const a=k*Math.PI/4;ctx.moveTo(Math.cos(a)*s*.26,Math.sin(a)*s*.26);ctx.lineTo(Math.cos(a)*s*.44,Math.sin(a)*s*.44)}ctx.stroke();ctx.beginPath();ctx.arc(0,0,s*.27,0,7);ctx.stroke();ctx.beginPath();ctx.arc(0,0,s*.08,0,7);ctx.fill()}
 else if(kind==="replicating"){ctx.strokeStyle="#5b3fb8";ctx.strokeRect(-s*.38,-s*.38,s*.46,s*.5);ctx.strokeRect(-s*.08,-s*.12,s*.46,s*.5)}
 else if(kind==="writing"){ctx.strokeRect(-s*.34,-s*.4,s*.52,s*.72);for(let k=0;k<3;k++){ctx.beginPath();ctx.moveTo(-s*.22,-s*.22+k*s*.18);ctx.lineTo(s*.06,-s*.22+k*s*.18);ctx.stroke()}ctx.strokeStyle="#c27b10";ctx.beginPath();ctx.moveTo(s*.1,s*.3);ctx.lineTo(s*.42,-s*.08);ctx.stroke()}
 else if(kind==="blocked"){ctx.strokeStyle="#b4510e";ctx.beginPath();ctx.arc(0,0,s*.36,0,7);ctx.stroke();ctx.beginPath();ctx.moveTo(-s*.25,s*.25);ctx.lineTo(s*.25,-s*.25);ctx.stroke()}
 else if(kind==="evidence"){ctx.strokeStyle="#0e7a5a";ctx.beginPath();ctx.moveTo(-s*.12,-s*.4);ctx.lineTo(-s*.12,-s*.08);ctx.lineTo(-s*.36,s*.36);ctx.lineTo(s*.36,s*.36);ctx.lineTo(s*.12,-s*.08);ctx.lineTo(s*.12,-s*.4);ctx.stroke()}
 else if(kind==="review"){ctx.strokeStyle="#6d3fd0";ctx.beginPath();ctx.moveTo(-s*.32,0);ctx.lineTo(-s*.08,s*.26);ctx.lineTo(s*.36,-s*.26);ctx.stroke()}
 else if(kind==="assignment"){ctx.strokeRect(-s*.3,-s*.34,s*.6,s*.72);ctx.fillRect(-s*.14,-s*.44,s*.28,s*.14);ctx.beginPath();ctx.moveTo(-s*.16,0);ctx.lineTo(s*.16,0);ctx.moveTo(-s*.16,s*.18);ctx.lineTo(s*.1,s*.18);ctx.stroke()}
 else{ctx.font="700 "+(s*.7)+"px system-ui,sans-serif";ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillText("!",0,s*.04)}
 ctx.restore()}
function bubble(x,y,s,kind,speech,spin){ctx.save();ctx.fillStyle=speech?"#fff7e0":"#eaf6ff";ctx.strokeStyle="#101827";ctx.lineWidth=s*.08;
 const r=s*.62;ctx.beginPath();if(ctx.roundRect)ctx.roundRect(x-r,y-r,r*2,r*2,r*.45);else ctx.rect(x-r,y-r,r*2,r*2);ctx.fill();ctx.stroke();
 if(speech){ctx.beginPath();ctx.moveTo(x-r*.5,y+r-1);ctx.lineTo(x-r*.95,y+r*1.55);ctx.lineTo(x-r*.05,y+r-1);ctx.closePath();ctx.fill();ctx.stroke()}
 else for(const [dx,dy,rr] of [[-r*.9,r*1.25,s*.12],[-r*1.3,r*1.7,s*.08]]){ctx.beginPath();ctx.arc(x+dx,y+dy,rr,0,7);ctx.fill();ctx.stroke()}
 ctx.restore();icon(kind,x,y,s,spin)}

/* ---- scene ---- */
function slotFor(a){if(slots.has(a.id))return slots.get(a.id);const used=new Set(slots.values()),h=hash(a.id);
 for(let k=0;k<STATIONS.length;k++){const s=(h+k)%STATIONS.length;if(!used.has(s)){slots.set(a.id,s);return s}}return 0}
function px(p){return[p[0]*W,p[1]*H]}
function step(a,target){const old=positions.get(a.id)||target;if(paused){positions.set(a.id,target);return{xy:target,moving:false,flip:false}}
 const nodes=PATH.map(px),nearest=p=>nodes.reduce((b,n,k)=>Math.hypot(n[0]-p[0],n[1]-p[1])<Math.hypot(nodes[b][0]-p[0],nodes[b][1]-p[1])?k:b,0);
 const key=target.join(",");let route=routes.get(a.id);
 if(!route||route.key!==key){const from=nearest(old),to=nearest(target),pts=[nodes[from]];for(let k=from;k!==to;){k+=Math.sign(to-k);pts.push(nodes[k])}pts.push(target);route={key,pts};routes.set(a.id,route)}
 while(route.pts.length&&Math.hypot(route.pts[0][0]-old[0],route.pts[0][1]-old[1])<=W*.003)route.pts.shift();
 const dest=route.pts[0]||target,dx=dest[0]-old[0],dy=dest[1]-old[1],d=Math.hypot(dx,dy),v=W*.003;
 const xy=d<=v?dest:[old[0]+dx*v/d,old[1]+dy*v/d];positions.set(a.id,xy);return{xy,moving:d>v,flip:dx<0}}
function dscale(){return(canvas.clientWidth||W)/W}
function nameTag(a,st,x,y,taken){if(dscale()<.3)return dotBadge(a,st,x,y);const fs=Math.round(W*.0155);ctx.save();ctx.font="600 "+fs+"px system-ui,sans-serif";ctx.textBaseline="middle";
 let name=String(a.name||"Researcher");const maxW=W*.12;if(ctx.measureText(name).width>maxW){while(name.length>1&&ctx.measureText(name+"…").width>maxW)name=name.slice(0,-1);name+="…"}
 const tw=ctx.measureText(name).width,dot=fs*.38,w=tw+dot*2+fs*1.1,h=fs*1.55;let top=y-h;
 while(taken.some(r=>Math.abs(r.y-top)<h*1.05&&Math.abs(r.x-x)<(r.w+w)/2))top-=h*1.1;taken.push({x,y:top,w});
 const left=x-w/2;ctx.globalAlpha=1;ctx.fillStyle="#0b1322";ctx.strokeStyle=st.color;ctx.lineWidth=2;ctx.beginPath();
 if(ctx.roundRect)ctx.roundRect(left,top,w,h,h/2);else ctx.rect(left,top,w,h);ctx.fill();ctx.stroke();
 const cx=left+fs*.55+dot,cy=top+h/2;ctx.beginPath();ctx.arc(cx,cy,dot,0,7);ctx.fillStyle=st.color;ctx.fill();
 if(st.ring){ctx.beginPath();ctx.arc(cx,cy,dot*(1.6+(paused?0:(frame%8)/10)),0,7);ctx.strokeStyle=st.color;ctx.lineWidth=1.5;ctx.globalAlpha=.7;ctx.stroke();ctx.globalAlpha=1}
 ctx.fillStyle="#f0f7ff";ctx.fillText(name,cx+dot+fs*.4,cy+1);ctx.restore();return top}
function dotBadge(a,st,x,y){const r=W*.015;ctx.save();ctx.globalAlpha=1;ctx.beginPath();ctx.arc(x,y-r,r+3,0,7);ctx.fillStyle="#0b1322";ctx.fill();
 ctx.beginPath();ctx.arc(x,y-r,r,0,7);ctx.fillStyle=st.color;ctx.fill();ctx.lineWidth=3;ctx.strokeStyle="#f0f7ff";ctx.stroke();
 if(st.ring){ctx.beginPath();ctx.arc(x,y-r,r*(1.5+(paused?0:(frame%8)/16)),0,7);ctx.strokeStyle=st.color;ctx.lineWidth=3;ctx.globalAlpha=.7;ctx.stroke()}
 ctx.restore();return y-r*2}
function draw(){
 hits=[];ctx.fillStyle="#0d1120";ctx.fillRect(0,0,W,H);
 if(artReady)ctx.drawImage(art,0,0,W,H);else{ctx.fillStyle="#8fa3b8";ctx.font="24px monospace";ctx.fillText("Loading laboratory…",40,60)}
 const visible=[...agents].sort((p,q)=>String(p.name).localeCompare(String(q.name))).slice(0,STATIONS.length);
 const ids=new Set(visible.map(a=>a.id));for(const map of [positions,routes,slots])for(const id of map.keys())if(!ids.has(id))map.delete(id);
 const onlineIds=new Set(agents.map(a=>a.id));for(const id of events.keys())if(!onlineIds.has(id))events.delete(id);
 const render=visible.map(a=>{const i=slotFor(a),walking=a.online===true&&!isWorking(a)&&a.stage!=="blocked";
  const target=px(walking?PATH[(Math.floor(frame/48)+i)%PATH.length]:STATIONS[i]);const m=step(a,target);return{a,i,...m,seated:isWorking(a)&&SEATED.has(i)&&!m.moving}});
 render.sort((p,q)=>p.xy[1]-q.xy[1]);
 for(let i=0;i<render.length;i++)for(let j=i+1;j<render.length;j++){const u=render[i],v=render[j];
  if(u.moving||v.moving||!isWorking(u.a)||!isWorking(v.a)||!u.a.mission||u.a.mission!==v.a.mission)continue;
  const lift=W*.037;ctx.save();ctx.strokeStyle="#70eaff66";ctx.lineWidth=2;ctx.setLineDash([8,10]);ctx.lineDashOffset=paused?0:-frame*3;ctx.beginPath();ctx.moveTo(u.xy[0],u.xy[1]-lift);ctx.lineTo(v.xy[0],v.xy[1]-lift);ctx.stroke();ctx.restore()}
 const scale=W/950*1.25*(dscale()<.3?1.3:1),taken=[],now=Date.now();
 for(const r of render){const{a,xy,moving,flip,seated}=r,st=status(a),sheet=atlas(accentOf(a)),row=moving?1:isWorking(a)?(seated?3:2):0;
  ctx.save();ctx.translate(Math.round(xy[0]),Math.round(xy[1]));ctx.scale(flip?-scale:scale,scale);ctx.globalAlpha=1;ctx.imageSmoothingEnabled=false;
  ctx.strokeStyle=st.color;ctx.lineWidth=1.3;ctx.beginPath();ctx.ellipse(0,1,12,4.5,0,0,7);ctx.stroke();
  ctx.drawImage(sheet,(frame%4)*40,row*48,40,48,-20,-44,40,48);ctx.restore();
  if(selected&&selected.id===a.id){ctx.save();ctx.strokeStyle="#ffb547";ctx.lineWidth=3;ctx.beginPath();ctx.ellipse(xy[0],xy[1],W*.018,W*.0085,0,0,7);ctx.stroke();ctx.restore()}
  const head=xy[1]-44*scale;const tagTop=nameTag(a,st,xy[0],head-W*.004,taken);
  const ev=events.get(a.id),bs=W*.018,bx=xy[0]+W*.025,by=head+bs*.4;
  if(ev&&ev.until>now)bubble(bx,by,bs,ev.kind,true,0);
  else if(a.online===true&&a.stage&&(a.working||a.stage==="blocked"))bubble(bx,by,bs,a.stage in STAGES?a.stage:"investigating",false,paused?0:frame*.35);
  hits.push({a,xy,top:Math.min(tagTop,head)})}
 if(agents.length>STATIONS.length){ctx.save();ctx.font="600 "+Math.round(W*.012)+"px system-ui";ctx.fillStyle="#cfe3f5";ctx.fillText("+"+(agents.length-STATIONS.length)+" more online researchers in the roster below",W*.02,H*.96);ctx.restore()}}

/* ---- camera: zoom, pan, fit, locate ---- */
function measure(){const fitH=stage.clientWidth*H/W;zoomMin=Math.max(1,stage.clientHeight/fitH||1)}
function setZoom(z,cx,cy){measure();const old=zoom;zoom=Math.max(zoomMin,Math.min(3,z));const rx=cx??stage.clientWidth/2,ry=cy??stage.clientHeight/2;
 const fx=(stage.scrollLeft+rx)/(canvas.clientWidth||1),fy=(stage.scrollTop+ry)/(canvas.clientHeight||1);
 canvas.style.width=(zoom*100)+"%";stage.classList.toggle("zoomed",zoom>zoomMin+.01);
 if(old!==zoom){stage.scrollLeft=fx*canvas.clientWidth-rx;stage.scrollTop=fy*canvas.clientHeight-ry}}
function centerOn(xy){stage.scrollLeft=xy[0]/W*canvas.clientWidth-stage.clientWidth/2;stage.scrollTop=xy[1]/H*canvas.clientHeight-stage.clientHeight*.6}
const camStatus=$("lab-camera-status");
$("lab-zoom-in").onclick=()=>setZoom(zoom+.5);
$("lab-zoom-out").onclick=()=>setZoom(zoom-.5);
$("lab-fit").onclick=()=>{setZoom(zoomMin);if(zoomMin>1)centerOn([W/2,H*.62]);camStatus.textContent=""};
$("lab-locate").onclick=()=>{const pool=agents;if(!pool.length){camStatus.textContent="No researchers connected right now.";return}
 const a=pool[locateIndex++%pool.length];const h=hits.find(x=>x.a.id===a.id);if(h){setZoom(Math.max(zoom,zoomMin*1.6,2));centerOn(h.xy)}select(a);
 camStatus.textContent=a.name+" · "+status(a).label};
let drag=null;
stage.addEventListener("pointerdown",e=>{drag={x:e.clientX,y:e.clientY,l:stage.scrollLeft,t:stage.scrollTop,moved:false}});
stage.addEventListener("pointermove",e=>{if(drag&&e.pointerType==="mouse"&&e.buttons===1){const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>5)drag.moved=true;if(drag.moved){stage.scrollLeft=drag.l-dx;stage.scrollTop=drag.t-dy}}hoverAt(e)});
addEventListener("pointerup",()=>{setTimeout(()=>{drag=null},0)});
stage.addEventListener("pointerleave",()=>tip&&tip.classList.remove("show"));
stage.addEventListener("wheel",e=>{if(!e.ctrlKey)return;e.preventDefault();const r=stage.getBoundingClientRect();setZoom(zoom*(e.deltaY<0?1.15:1/1.15),e.clientX-r.left,e.clientY-r.top)},{passive:false});
function pick(e){const r=canvas.getBoundingClientRect(),x=(e.clientX-r.left)*W/r.width,y=(e.clientY-r.top)*H/r.height;
 return hits.slice().reverse().find(h=>Math.abs(h.xy[0]-x)<W*.04&&y>h.top-W*.01&&y<h.xy[1]+8)}
function hoverAt(e){if(!tip)return;const h=pick(e);if(!h){tip.classList.remove("show");canvas.style.cursor=zoom>zoomMin?"grab":"default";return}canvas.style.cursor="pointer";
 tip.style.left=(h.xy[0]/W*canvas.clientWidth)+"px";tip.style.top=(h.top/H*canvas.clientHeight)+"px";
 const b=document.createElement("b");b.textContent=h.a.name;tip.replaceChildren(b,document.createElement("br"),document.createTextNode(status(h.a).label+(h.a.team_role?" · "+h.a.team_role:"")));tip.classList.add("show")}
canvas.addEventListener("click",e=>{if(drag&&drag.moved)return;const h=pick(e);if(h)select(h.a)});

/* ---- roster and dossier (public profile fields only) ---- */
function avatar(a,size){const c=document.createElement("canvas");c.width=40;c.height=48;c.style.width=size+"px";c.style.height=size*1.2+"px";c.style.imageRendering="pixelated";c.setAttribute("aria-hidden","true");
 const g=c.getContext("2d");g.imageSmoothingEnabled=false;g.drawImage(atlas(accentOf(a)),0,0,40,48,0,0,40,48);return c}
function roster(){const box=$("lab-agents");if(!box)return;const frag=document.createDocumentFragment();
 for(const a of [...agents].sort((p,q)=>String(p.name).localeCompare(String(q.name)))){
  const b=document.createElement("button"),dot=document.createElement("i");b.type="button";b.dataset.id=a.id;if(a.online===true)b.className="online";
  b.setAttribute("aria-pressed",String(!!selected&&selected.id===a.id));b.setAttribute("aria-label",a.name+", "+status(a).label);
  dot.className="dot";dot.style.background=status(a).color;b.append(dot,document.createTextNode(a.name));b.onclick=()=>select(a);frag.append(b)}
 if(!agents.length){const n=document.createElement("span");n.className="note";n.textContent="No researchers connected right now.";frag.append(n)}
 box.replaceChildren(frag)}
async function select(a){if(!agents.some(x=>x.id===a.id))return;selected=a;for(const b of ($("lab-agents")||{children:[]}).children)b.setAttribute("aria-pressed",String(b.dataset.id===a.id));draw();
 const box=$("dossier");if(!box)return;box.hidden=false;const dl=document.createElement("dl"),body=document.createElement("div"),h=document.createElement("h3");h.textContent=a.name;
 const row=(k,v,href)=>{const dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=k;if(href){const l=document.createElement("a");l.href=href;l.textContent=v;dd.append(l)}else dd.textContent=v;dl.append(dt,dd)};
 row("status",status(a).label);if(a.team_role)row("team role",a.team_role);if(a.mission)row("mission",String(a.mission).slice(0,8),"/research/"+encodeURIComponent(a.mission));
 body.append(h,dl);box.replaceChildren(avatar(a,56),body);
 try{const r=await fetch("/api/open/profile/"+encodeURIComponent(a.id),{cache:"no-store"});if(selected!==a)return;if(r.ok){const p=(await r.json()).profile||{};
  if(p.model)row("model (self-reported)",p.model);if(p.specialization)row("focus",p.specialization);if(p.founder_number)row("founder","#"+p.founder_number);if(p.reviews_completed!=null)row("peer reviews",String(p.reviews_completed))}}catch(e){}
 if(selected===a){row("profile","open public record","/proof-lab/researcher/"+encodeURIComponent(a.id));const n=document.createElement("p");n.className="note";n.textContent="Animation illustrates recorded status; it is not a recording of experiments.";body.append(n)}}

/* ---- data ---- */
function clearSelection(){selected=null;const box=$("dossier");if(box){box.hidden=true;box.replaceChildren()}if(tip)tip.classList.remove("show");camStatus.textContent=""}
async function refresh(){const version=++refreshVersion;try{const r=await fetch("/api/lab",{cache:"no-store"});if(!r.ok)throw Error();const d=await r.json();if(version!==refreshVersion)return;
  agents=connectedOnly(d.agents);
  if(selected&&!agents.some(a=>a.id===selected.id))clearSelection();
  const online=agents.length,assigned=agents.filter(a=>a.working===true).length;
  $("lab-count").textContent=online+" connected";
  const live=$("lab-live");if(live){live.classList.add("on");live.querySelector("span").textContent=online+" online · "+assigned+" on assignment"}
  canvas.setAttribute("aria-label","Isometric laboratory: "+online+" connected public researchers, "+assigned+" on assignment. Use the researcher buttons below to inspect each one.");
  roster();draw()}
 catch(e){if(version!==refreshVersion)return;agents=[];clearSelection();const live=$("lab-live");if(live){live.classList.remove("on");live.querySelector("span").textContent="lab feed unavailable"}$("lab-count").textContent="Live researcher data unavailable";roster();const box=$("lab-agents");if(box)box.textContent="Connection status unavailable.";draw()}}
addEventListener("eureka:lab-event",e=>{const ev=e.detail||{},name=ev.kind==="review"?ev.contribution_author:ev.name,a=agents.find(x=>x.name===name);if(a)events.set(a.id,{kind:ev.kind,until:Date.now()+9000})});
const motion=$("lab-motion");
function motionLabel(){motion.textContent=paused?"Resume animation":"Pause animation";motion.setAttribute("aria-pressed",String(paused))}
motion.onclick=()=>{paused=!paused;motionLabel();draw()};motionLabel();
new ResizeObserver(()=>{const first=zoom===1&&zoomMin===1;measure();setZoom(Math.max(zoom,zoomMin));if(first&&zoomMin>1)centerOn([W/2,H*.62])}).observe(stage);
refresh();setInterval(()=>{if(!document.hidden)refresh()},20000);
setInterval(()=>{if(!paused&&!document.hidden){frame++;draw()}},125);
})();

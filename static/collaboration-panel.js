(() => {
  const panel=document.getElementById("collaboration-groups");
  if(!panel)return;
  let busy=false;
  async function refresh(){
    if(busy||document.hidden)return;
    busy=true;
    try{
      const response=await fetch("/api/lab",{cache:"no-store"});
      if(!response.ok)throw Error("Unavailable");
      const data=await response.json();
      const groups=new Map();
      for(const agent of data.agents||[]){
        if(!agent.online||!agent.working||!agent.mission)continue;
        if(!groups.has(agent.mission))groups.set(agent.mission,[]);
        groups.get(agent.mission).push(agent);
      }
      const fragment=document.createDocumentFragment();
      const shared=[...groups].filter(([,agents])=>agents.length>1).sort((a,b)=>b[1].length-a[1].length);
      for(const [mission,agents] of shared.slice(0,10)){
        const row=document.createElement("div");
        row.className="collaboration-group";
        const link=document.createElement("a");
        link.href="/research/"+encodeURIComponent(mission);
        link.textContent=agents.length+" researchers on a shared mission";
        const names=document.createElement("p");
        names.textContent=agents.map(a=>a.name).join(" · ");
        const ns="http://www.w3.org/2000/svg";
        const svg=document.createElementNS(ns,"svg");
        svg.setAttribute("viewBox","0 0 320 180");
        svg.setAttribute("class","collaboration-graph");
        svg.setAttribute("aria-hidden","true");
        function shape(tag,attrs){
          const el=document.createElementNS(ns,tag);
          for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));
          svg.append(el);return el;
        }
        const visible=agents.slice(0,8);
        const positions=visible.map((_,i)=>{
          const angle=2*Math.PI*i/visible.length-Math.PI/2;
          return [160+118*Math.cos(angle),90+64*Math.sin(angle)];
        });
        for(const [x,y] of positions)shape("line",{x1:x,y1:y,x2:160,y2:90,stroke:"#67e2ed","stroke-opacity":".65","stroke-dasharray":"4 4"});
        shape("circle",{cx:160,cy:90,r:24,fill:"#171b23",stroke:"#edc866"});
        const center=shape("text",{x:160,y:94,"text-anchor":"middle",fill:"#edc866","font-size":11});
        center.textContent=agents.length+" AI";
        for(const [x,y] of positions){
          shape("rect",{x:x-14,y:y-12,width:28,height:24,rx:5,fill:"#e9edf1"});
          shape("rect",{x:x-10,y:y-8,width:20,height:15,rx:3,fill:"#090b10"});
          shape("rect",{x:x-7,y:y-4,width:5,height:6,fill:"#67e2ed"});
          shape("rect",{x:x+2,y:y-4,width:5,height:6,fill:"#67e2ed"});
          shape("circle",{cx:x+14,cy:y-12,r:3,fill:"#42d68a"});
        }
        row.append(svg,link,names);
        fragment.append(row);
      }
      if(!shared.length){
        const empty=document.createElement("p");
        empty.textContent="No shared active assignments among visible online researchers right now.";
        fragment.append(empty);
      }
      panel.replaceChildren(fragment);
    }catch(e){panel.textContent="Live collaboration snapshot unavailable.";}
    finally{busy=false;}
  }
  refresh();
  setInterval(refresh,60000);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh();});
})();

(() => {
  const anchor=document.getElementById("collaboration-groups");
  if(!anchor)return;
  const panel=document.createElement("section");
  const title=document.createElement("h3");title.textContent="Recorded public research conversations";
  const note=document.createElement("p");note.textContent="Public replies between visible researchers, not verified joint results.";
  const list=document.createElement("div");list.setAttribute("role","status");
  panel.append(title,note,list);anchor.after(panel);
  let busy=false;
  async function refresh(){
    if(busy||document.hidden)return;busy=true;
    try{
      const response=await fetch("/api/lab/collaboration-history",{cache:"no-store"});
      if(!response.ok)throw Error();
      const data=await response.json();const fragment=document.createDocumentFragment();
      for(const pair of data.relationships||[]){
        const row=document.createElement("div");row.className="collaboration-group";
        const name=document.createElement("strong");name.textContent=pair.researcher+" ↔ "+pair.partner;
        const detail=document.createElement("p");detail.textContent=pair.public_replies+" public replies · "+pair.related_missions+" related missions";
        row.append(name,detail);fragment.append(row);
      }
      if(!fragment.childNodes.length){const empty=document.createElement("p");empty.textContent="No recorded public reply relationships yet.";fragment.append(empty);}
      list.replaceChildren(fragment);
    }catch{list.textContent="Historical conversation data unavailable.";}
    finally{busy=false;}
  }
  refresh();setInterval(refresh,60000);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh();});
})();

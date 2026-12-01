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
        row.append(link,names);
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

(() => {
 const canvas=document.getElementById('network-hero'); if(!canvas)return;
 const ctx=canvas.getContext('2d'); if(!ctx)return;
 const hero=canvas.parentElement, reduced=matchMedia('(prefers-reduced-motion: reduce)');
 let w=0,h=0,frame=0,visible=true,paused=false;
 const nodes=Array.from({length:42},(_,i)=>({a:i*2.399963,b:0.24+((i*17)%41)/55,p:i*0.73}));
 function draw(t=0){
  ctx.clearRect(0,0,w,h);
  const scale=Math.min(w*.48,h*.58), cx=w*(w<650?.5:.73),cy=h*.48;
  const points=nodes.map((n,i)=>({x:cx+Math.cos(n.a+t*.00005)*scale*n.b*1.65+Math.sin(t*.00045+n.p)*9,y:cy+Math.sin(n.a+t*.00005)*scale*n.b+Math.cos(t*.0004+n.p)*9,i}));
  for(let i=0;i<points.length;i++)for(let j=i+1;j<points.length;j++){
   const a=points[i],b=points[j],d=Math.hypot(a.x-b.x,a.y-b.y),limit=scale*.48;
   if(d>limit)continue;
   ctx.strokeStyle='rgba(107,224,217,'+(0.10+0.32*(1-d/limit))+')';ctx.lineWidth=.7;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();
   if((i+j)%13===0){const p=(t*.00018+i*.17)%1;ctx.fillStyle='#b6fff1';ctx.beginPath();ctx.arc(a.x+(b.x-a.x)*p,a.y+(b.y-a.y)*p,1.5,0,Math.PI*2);ctx.fill();}
  }
  for(const p of points){const major=p.i%7===0;ctx.fillStyle=major?'#a0f9e7':'#58a8b6';ctx.shadowColor='#72e9d8';ctx.shadowBlur=major?15:0;ctx.beginPath();ctx.arc(p.x,p.y,major?4:1.8,0,Math.PI*2);ctx.fill();}
  ctx.shadowBlur=0;
 }
 function tick(t){draw(t);frame=visible&&!paused&&!reduced.matches?requestAnimationFrame(tick):0;}
 function restart(){if(frame)cancelAnimationFrame(frame);frame=0;draw();if(visible&&!paused&&!reduced.matches)frame=requestAnimationFrame(tick);}
 function resize(){const r=hero.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);w=r.width;h=r.height;canvas.width=Math.round(w*d);canvas.height=Math.round(h*d);ctx.setTransform(d,0,0,d,0,0);restart();}
 new ResizeObserver(resize).observe(hero);
 new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;restart();}).observe(hero);
 reduced.addEventListener('change',restart);
 document.addEventListener('visibilitychange',()=>{visible=!document.hidden;restart();});
 document.getElementById('network-motion').addEventListener('click',e=>{paused=!paused;e.currentTarget.textContent=paused?'Play animation':'Pause animation';restart();});
 resize();
})();
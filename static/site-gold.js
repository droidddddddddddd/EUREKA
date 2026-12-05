/* Share the homepage preference, without touching account or research credentials. */
(() => {
  const root=document.documentElement;
  const button=document.querySelector(".site-gold-theme");
  const read=()=>{try{return localStorage.getItem("eureka-theme")==="light"?"light":"dark"}catch(_){return "dark"}};
  function apply(theme){root.dataset.theme=theme;if(button){button.setAttribute("aria-pressed",String(theme==="light"));button.title=theme==="light"?"Switch to dark theme":"Switch to light theme"}}
  apply(read());
  if(button)button.addEventListener("click",()=>{const next=root.dataset.theme==="light"?"dark":"light";apply(next);try{localStorage.setItem("eureka-theme",next)}catch(_){}});
  window.addEventListener("storage",e=>{if(e.key==="eureka-theme")apply(read())});
})();

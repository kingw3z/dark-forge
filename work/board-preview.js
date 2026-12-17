(() => {
  const list=document.getElementById('shots');
  if(!list||!window.DF)return;
  const style=document.createElement('style');
  style.textContent=`
    .df-board-strip{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin:12px 0 20px}
    .df-board-card{display:flex;flex-direction:column;gap:6px;text-align:left;padding:8px;min-width:0}
    .df-board-card svg,.df-board-card img{width:100%;aspect-ratio:16/9;display:block;border-radius:5px;object-fit:cover}
    .df-board-card small{font-weight:400;overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
  `;document.head.append(style);
  const section=document.createElement('section');section.className='panel';
  const heading=document.createElement('h3');heading.textContent='Visão geral do storyboard';
  const hint=document.createElement('p');hint.className='hint';hint.textContent='Os esquemas ilustram o enquadramento. Clique em um quadro para editar seus detalhes.';
  const strip=document.createElement('div');strip.className='df-board-strip';
  section.append(heading,hint,strip);list.before(section);
  function diagram(size){
    const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
    svg.setAttribute('viewBox','0 0 160 90');svg.setAttribute('aria-hidden','true');
    const scale={'Plano geral':0.55,'Plano médio':1,'Close-up':2,'Plano detalhe':2.8,'POV':0,'Outro':0.8}[size]??0.8;
    const figure=scale?`<g transform="translate(80 69) scale(${scale})" fill="#c6d5e8" stroke="#172332" stroke-width="1.5">
      <circle cx="0" cy="-31" r="8"/><path d="M-13 -2 L-10 -19 Q0 -26 10 -19 L13 -2 Z"/></g>`:'';
    svg.innerHTML=`<rect width="160" height="90" fill="#1d3045"/>
      <path d="M0 54 L160 54 M0 90 L67 54 M160 90 L93 54 M39 90 L75 54 M121 90 L85 54" stroke="#617d99" fill="none"/>
      <path d="M0 31 L24 22 L40 35 L58 26 L78 38 L102 23 L127 34 L145 25 L160 33" fill="none" stroke="#45617d"/>
      ${figure}<rect x="5" y="5" width="150" height="80" rx="2" fill="none" stroke="#8fa6bf" stroke-dasharray="4 4"/>`;
    return svg;
  }
  function render(){
    const shots=window.DF.getProject().shots;
    section.hidden=!shots.length;strip.replaceChildren();
    shots.forEach((s,i)=>{
      const card=document.createElement('button');card.type='button';card.className='df-board-card';
      const reference=list.querySelectorAll('[data-shot]')[i]?.querySelector('img');
      if(reference){const image=reference.cloneNode();image.alt='Referência do quadro '+(i+1);card.append(image);}
      else card.append(diagram(s.size));
      const title=document.createElement('span');title.textContent='Quadro '+(i+1)+' · '+s.start+'–'+s.end+' s';
      const detail=document.createElement('small');detail.textContent=s.size+' · '+(s.action||'Sem ação definida');
      card.append(title,detail);card.onclick=()=>{const target=list.querySelectorAll('[data-shot]')[i];target?.scrollIntoView?.({behavior:'smooth',block:'start'});target?.querySelector('[data-s="action"]')?.focus();};
      strip.append(card);
    });
  }
  let timer;
  function schedule(){clearTimeout(timer);timer=setTimeout(render,100);}
  new MutationObserver(schedule).observe(list,{childList:true,subtree:true});
  list.addEventListener('input',schedule);list.addEventListener('change',schedule);
  document.addEventListener('change',schedule);render();
})();

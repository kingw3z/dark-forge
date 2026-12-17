(() => {
  const $=id=>document.getElementById(id), im=id=>$('im-'+id), studio=window.DFImageStudio;
  const local=location.protocol==='http:'&&location.hostname==='127.0.0.1';
  const token=()=>document.querySelector('meta[name="df-token"]')?.content||'';
  async function post(path,data){
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Dark-Forge':token()},body:JSON.stringify(data)});
    if(!r.ok){let msg='Falha no servidor local.';try{msg=(await r.json()).error||msg}catch(e){}throw Error(msg);}
    return r;
  }
  document.querySelectorAll('[data-studio]').forEach(b=>b.onclick=()=>{
    const name=b.dataset.studio;
    $('videoStudio').hidden=name!=='video';$('mangaPromptStudio').hidden=name!=='manga';$('studioHelp').hidden=name!=='help';
    document.querySelectorAll('[data-studio]').forEach(x=>{x.classList.toggle('primary',x===b);x.setAttribute('aria-pressed',String(x===b));});
  });
  if(!studio)return;
  const root=$('mangaPromptStudio'), tools=studio.controls;
  const panel=document.createElement('div');panel.className='im-panel';
  panel.innerHTML='<h3>Direção e sequência</h3><p class="im-muted">Descreva a cena abaixo e sugira os quadros. Ajuste cada instante antes de gerar os prompts.</p><div class="im-actions"><button id="suggestPanels">Sugerir quadros</button><button id="blueGold">Preset noite azul e dourado</button><button id="actionExample">Exemplo de ação</button><button id="sendVideo">Enviar quadros ao vídeo</button></div><p id="suggestStatus" class="im-status" role="status"></p>';
  root.prepend(panel);
  let aiReady=false;
  if(local)fetch('/api/status').then(r=>r.json()).then(s=>{aiReady=!!s.ready}).catch(()=>{});
  window.addEventListener('df-provider-ready',e=>{aiReady=e.detail===true;});
  $('blueGold').onclick=()=>{
    if((im('style').value||im('lighting').value)&&!confirm('Substituir estilo e iluminação pelos valores do preset?'))return;
    im('style').value='Anime 2D cinematográfico, contornos de tinta, silhuetas legíveis, fundos detalhados e efeitos desenhados.';
    im('lighting').value='Noite azul profunda, luz dourada de recorte, contraste entre planos e brilho localizado.';
    save();$('suggestStatus').textContent='Preset aplicado. Personalize os campos.';
  };
  $('actionExample').onclick=()=>{
    if(im('concept').value&&!confirm('Substituir os campos da cena pelo exemplo de ação?'))return;
    im('concept').value='Dois personagens se encaram em uma praça à noite. Uma onda de luz azul atravessa a cena e o segundo personagem reage com um brilho dourado.';
    im('characters').value='A tem cabelo curto e casaco azul. B tem cabelo longo preso e casaco escuro com detalhes dourados.';
    im('setting').value='Praça de pedra à noite, edifícios ao fundo e névoa leve.';
    im('geography').value='A à esquerda e B à direita. Manter a direção da ação entre cortes.';
    im('style').value='Anime 2D cinematográfico, contornos de tinta e sombras com formas bem definidas.';
    im('lighting').value='Azul profundo na atmosfera, luz dourada de recorte e brilho localizado.';
    im('count').value='4';im('count').dispatchEvent(new Event('change'));
    studio.setPanels([
      {action:'A e B aparecem em lados opostos da praça, com silhuetas legíveis.',camera:'Plano geral lateral, câmera fixa.',moment:'Estabelecer a posição e criar expectativa.'},
      {action:'O brilho azul cresce ao redor de A, iluminando o rosto.',camera:'Plano médio de A, leve aproximação.',moment:'Preparação, manter a direção da luz.'},
      {action:'Uma onda azul atravessa o quadro enquanto B reage com brilho dourado.',camera:'Plano aberto lateral, acompanhar a direção da onda.',moment:'Momento de ação, contraste entre azul e dourado.'},
      {action:'A névoa iluminada se dispersa e B permanece visível à direita.',camera:'Plano geral fixo, recuperar a geografia.',moment:'Reação e consequência, sustentar a composição.'}
    ]);
    save();$('suggestStatus').textContent='Exemplo carregado. Personalize os campos e quadros.';
  };
  $('suggestPanels').onclick=async()=>{
    const concept=im('concept').value.trim(),count=Number(im('count').value),status=$('suggestStatus');
    if(!concept){status.textContent='Escreva a cena e objetivo primeiro.';return;}
    if(root.querySelector('[data-im-field="action"]')?.value&&!confirm('Substituir a direção dos quadros desta aba?'))return;
    $('suggestPanels').disabled=true;status.textContent='Preparando sequência…';
    const p={concept,script:'',setting:im('setting').value,geography:im('geography').value,style:im('style').value,characters:[],duration:count,
      custom:'Planejar quadros estáticos para referências de animação. Identidade visual '+im('characters').value+' Luz '+im('lighting').value};
    try{
      let shots;
      if(local&&aiReady){
        const r=await post('/api/storyboard',{project:p,count});shots=(await r.json()).shots;
      }else{
        shots=window.DFStoryboard.localDraft(p,count);
      }
      studio.setPanels(shots);save();status.textContent=aiReady?'Sequência sugerida pela IA. Revise cada quadro.':'Rascunho por regras criado. Revise cada quadro.';
    }catch(e){status.textContent=e.message;}
    finally{$('suggestPanels').disabled=false;}
  };
  $('sendVideo').onclick=()=>{
    const panels=[...root.querySelectorAll('[data-im-panel]')].map(el=>{
      const val=k=>el.querySelector('[data-im-field="'+k+'"]').value.trim();
      return {action:val('action'),camera:val('camera'),motion:val('moment')};
    });
    if(panels.some(p=>!p.action)){$('suggestStatus').textContent='Preencha as ações dos quadros primeiro.';return;}
    const project=window.DF.getProject();
    if(project.shots.length&&!confirm('Substituir os quadros do storyboard do vídeo?'))return;
    const duration=Math.max(1,Number(project.duration)||15);
    const shots=panels.map((p,i)=>({...p,id:crypto.randomUUID(),start:Math.round(i*duration*10/panels.length)/10,end:Math.round((i+1)*duration*10/panels.length)/10,size:'Outro',sound:'',ref:null}));
    for(const key of ['concept','setting','geography','style'])if(!$(key).value.trim())$(key).value=im(key).value;
    window.DF.replaceShots(shots);
    window.DFExport.invalidate();
    document.querySelector('[data-studio="video"]').click();window.DF.showStage(2);
  };

  const controlsHtml=document.createElement('div');controlsHtml.className='im-panel';
  controlsHtml.innerHTML='<h3>Revisão opcional com IA</h3><div class="im-actions"><button id="refineImages">Refinar prompts com IA</button><button id="restoreImages" hidden>Restaurar prompts anteriores</button></div><p id="renderStatus" class="im-status" role="status"></p>';
  tools.after(controlsHtml);
  const generate=im('generate').onclick;
  im('generate').onclick=async()=>{await generate();save();};
  let previous='';
  $('refineImages').onclick=async()=>{
    const text=im('output').value.trim();
    if(!local||!aiReady){$('renderStatus').textContent='Configure o Ollama em Modelos e conexões.';return;}
    if(!text){$('renderStatus').textContent='Gere os prompts primeiro.';return;}
    $('refineImages').disabled=true;$('renderStatus').textContent='Refinando os prompts…';
    try{const d=await (await post('/api/refine-images',{text})).json();
      if(d.prompt.split('\n\n--------------------\n\n').length!==studio.getPrompts().length)throw Error('A IA alterou a divisão dos prompts. Tente novamente.');
      previous=text;studio.setPrompts(d.prompt);$('restoreImages').hidden=false;save();$('renderStatus').textContent='Refinado. Confira a ordem e os detalhes.';
    }catch(e){$('renderStatus').textContent=e.message;}
    finally{$('refineImages').disabled=false;}
  };
  $('restoreImages').onclick=()=>{studio.setPrompts(previous);$('restoreImages').hidden=true;save();};
  const keys=['concept','characters','setting','geography','style','avoid','lighting','refs','count','layout','ratio','direction','output'];
  function save(){
    try{
      const state=Object.fromEntries(keys.map(k=>[k,im(k).value]));
      state.panels=[...root.querySelectorAll('[data-im-panel]')].map(e=>Object.fromEntries([...e.querySelectorAll('[data-im-field]')].map(f=>[f.dataset.imField,f.value])));
      localStorage.setItem('dark-forge-manga-v1',JSON.stringify(state));
    }catch(e){}
  }
  try{
    const s=JSON.parse(localStorage.getItem('dark-forge-manga-v1')||'null');
    if(s){keys.forEach(k=>{if(typeof s[k]==='string')im(k).value=s[k]});studio.setPanels(s.panels||[]);}
  }catch(e){}
  root.addEventListener('input',save);root.addEventListener('change',save);root.addEventListener('click',()=>setTimeout(save,0));
})();

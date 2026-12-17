(() => {
  const $=id=>document.getElementById(id);
  if(!window.DF||!$('script'))return;
  const panel=document.createElement('div');panel.className='panel';
  panel.innerHTML=`<h3>Direção enriquecida com Ollama</h3>
    <label><input type="checkbox" id="useEnrichment" checked> Enriquecer automaticamente ao criar o storyboard</label>
    <p class="hint">O conceito original fica preservado. Revise e edite a direção sugerida antes de gerar os quadros.</p>
    <div class="field"><label for="conceptEnriched">Direção criativa editável</label>
    <textarea id="conceptEnriched" placeholder="A direção sugerida pelo Ollama aparecerá aqui."></textarea></div>
    <div class="actions"><button type="button" id="enrichConcept">Enriquecer com Ollama</button>
    <button type="button" id="undoEnrich" hidden>Restaurar direção anterior</button></div>
    <p id="enrichStatus" class="hint" role="status"></p>`;
  $('script').closest('.field').after(panel);
  const originalGet=window.DF.getProject, originalSet=window.DF.setProject;
  let source='', previous=null, busy=false;
  function key(p){
    const fields=['concept','script','setting','style','aspect','duration','geography','audio','avoid','custom'];
    return JSON.stringify([fields.map(k=>p[k]||''),(p.characters||[]).map(c=>[c.name,c.source,c.appearance,c.voice,c.continuity]),$('draftCount')?.value||'5']);
  }
  function restore(p={}){
    $('conceptEnriched').value=typeof p.enriched==='string'?p.enriched:'';
    $('useEnrichment').checked=p.enrichEnabled!==false;
    source=typeof p.enrichedSource==='string'?p.enrichedSource:'';
    previous=null;$('undoEnrich').hidden=true;showState();
  }
  window.DF.getProject=()=>({...originalGet(),enriched:$('conceptEnriched').value.trim(),
    enrichedSource:source,enrichEnabled:$('useEnrichment').checked});
  window.DF.setProject=p=>{originalSet(p);restore(p);};
  function showState(){
    const p=window.DF.getProject();
    $('enrichStatus').textContent=!p.enrichEnabled?'Enriquecimento automático desativado.':
      p.enriched&&source===key(p)?'Direção pronta para revisão.':
      p.enriched?'O conceito mudou. A direção será atualizada ao gerar.':'O Ollama preparará a direção ao gerar o storyboard.';
  }
  async function post(path,data){
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json',
      'X-Dark-Forge':document.querySelector('meta[name="df-token"]')?.content||''},body:JSON.stringify(data)});
    const d=await r.json();if(!r.ok)throw Error(d.error||'Falha no Ollama.');return d;
  }
  async function ready(){
    if(location.protocol!=='http:'||location.hostname!=='127.0.0.1')throw Error('Abra DarkForge.exe para usar o Ollama.');
    let r=await fetch('/api/status');if(!r.ok)throw Error('Não foi possível verificar o Ollama.');
    let s=await r.json();
    if(!s.running&&s.installed){
      await post('/api/setup/start',{});
      for(let i=0;i<20&&!s.running;i++){
        await new Promise(resolve=>setTimeout(resolve,750));s=await (await fetch('/api/status')).json();
      }
    }
    if(!s.ready)throw Error(s.running?'O modelo Qwen3 4B não foi encontrado. Confira Modelos e conexões.':'O Ollama não respondeu. Confira Modelos e conexões.');
    return s;
  }
  async function ensure(p,force=false){
    if(!p.enrichEnabled&&!force)return p;
    if(!force&&p.enriched&&source===key(p))return p;
    if(busy)throw Error('O enriquecimento já está em andamento.');
    if(!p.concept&&!p.script)throw Error('Escreva o conceito ou roteiro primeiro.');
    busy=true;$('enrichConcept').disabled=true;
    const fingerprint=key(p);
    $('enrichStatus').textContent='Ollama está enriquecendo a direção…';
    try{
      await ready();
      const count=Number($('draftCount')?.value)||5;
      const d=await post('/api/enrich',{project:p,count});
      if(typeof d.brief!=='string'||!d.brief.trim())throw Error('Direção incompleta.');
      if(key(window.DF.getProject())!==fingerprint)throw Error('O conceito mudou durante a geração. Tente novamente.');
      previous={text:$('conceptEnriched').value,source};
      $('conceptEnriched').value=d.brief;source=fingerprint;
      $('undoEnrich').hidden=!previous.text;
      $('conceptEnriched').dispatchEvent(new Event('input',{bubbles:true}));
      showState();return window.DF.getProject();
    }finally{busy=false;$('enrichConcept').disabled=false;}
  }
  $('enrichConcept').onclick=async()=>{
    $('useEnrichment').checked=true;
    try{await ensure(window.DF.getProject(),true);}
    catch(e){$('enrichStatus').textContent=e.message;}
  };
  $('conceptEnriched').addEventListener('input',()=>{
    source=$('conceptEnriched').value.trim()?key(window.DF.getProject()):'';showState();
  });
  $('useEnrichment').addEventListener('change',showState);
  $('undoEnrich').onclick=()=>{
    if(!previous)return;
    const old=previous;$('conceptEnriched').value=old.text;previous=null;
    $('undoEnrich').hidden=true;$('conceptEnriched').dispatchEvent(new Event('input',{bubbles:true}));source=old.source;showState();
  };
  document.addEventListener('input',e=>{if(!panel.contains(e.target))showState();});
  document.addEventListener('change',e=>{if(!panel.contains(e.target))showState();});
  $('newProject').addEventListener('click',()=>setTimeout(()=>restore({}),0));
  try{restore(JSON.parse(localStorage.getItem('dark-forge-preproducao-v1')||'{}')||{});}catch(e){restore({});}
  window.DFEnrich={ensure,ready};
})();

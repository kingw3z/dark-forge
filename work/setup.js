(() => {
  const $=id=>document.getElementById(id);
  const local=location.protocol==='http:'&&location.hostname==='127.0.0.1';
  const banner=document.createElement('div');
  banner.className='panel';banner.id='localAI';
  banner.innerHTML='<h3>Assistente local</h3><p id="aiState" role="status">Verificando conexão…</p><div class="actions"><button class="primary" id="aiAction">Verificar</button><button id="aiSettings">Configurações</button></div><progress id="aiProgress" max="100" value="0" hidden></progress>';
  document.querySelector('.studio-nav').before(banner);
  let state=null, lastReady=false, timer;
  async function post(path,data={}){
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Dark-Forge':document.querySelector('meta[name="df-token"]')?.content||''},body:JSON.stringify(data)});
    const d=await r.json();if(!r.ok)throw Error(d.error||'Falha na conexão.');return d;
  }
  window.DFLocalTranslate=async fields=>{
    if(!state?.ready)return null;
    const d=await post('/api/translate',{fields});
    if(!Array.isArray(d.fields)||d.fields.length!==fields.length)throw Error('Tradução local incompleta.');
    return d.fields.map((v,i)=>fields[i]?v:'');
  };
  function schedule(){clearTimeout(timer);timer=setTimeout(check, state?.ready?30000:4000);}
  async function check(){
    if(!local){
      $('aiState').textContent='Para usar IA local e baixar modelos, extraia o ZIP e abra DarkForge.exe. O HTML funciona com rascunhos por regras.';
      $('aiAction').hidden=true;return;
    }
    try{
      const r=await fetch('/api/setup/status');if(!r.ok)throw Error();state=await r.json();
      const rt=state.runtime||{}, dl=state.download||{}, active=rt.running?rt:dl.running?dl:null;
      $('aiProgress').hidden=!active;if(active)$('aiProgress').value=active.progress||0;
      const button=$('aiAction');button.disabled=!!active;button.hidden=false;
      if(active){$('aiState').textContent=active.status+' · '+(active.progress||0)+'%';button.textContent='Aguarde…';}
      else if(state.ready){$('aiState').textContent='Ollama conectado · Qwen3 4B pronto para criar storyboards.';button.hidden=true;}
      else if(!state.running&&!state.installed){$('aiState').textContent=rt.status?.startsWith('Falha')?rt.status:'Instale o Ollama portátil pelo aplicativo. O download oficial pode ocupar cerca de 1,8 GB.';button.textContent='Instalar Ollama';}
      else if(!state.running){$('aiState').textContent='Ollama instalado. Clique para iniciar a conexão local.';button.textContent='Iniciar Ollama';}
      else{$('aiState').textContent=dl.status?.startsWith('Falha')?dl.status:'Baixe o Qwen3 4B (cerca de 2,5 GB) para gerar storyboards com IA.';button.textContent='Baixar Qwen3 4B';}
      $('pullModel').disabled=!state.running||!!active||state.ready;
      $('pullStatus').textContent=state.ready?'Modelo pronto.':active?active.status+' · '+active.progress+'%':$('aiState').textContent;
      if(state.ready!==lastReady){lastReady=state.ready;window.dispatchEvent(new CustomEvent('df-provider-ready',{detail:state.ready}));}
    }catch(e){$('aiState').textContent='Não foi possível conectar ao aplicativo local. Abra DarkForge.exe novamente.';$('aiAction').textContent='Verificar';}
    schedule();
  }
  async function pull(){
    $('aiAction').disabled=true;$('pullModel').disabled=true;
    try{await post('/api/ollama/pull',{model:'qwen3:4b'});await check();}
    catch(e){$('aiState').textContent=e.message;$('pullStatus').textContent=e.message;$('aiAction').disabled=false;$('pullModel').disabled=false;}
  }
  $('aiAction').onclick=async()=>{
    if(!state){await check();return;}
    if(state.running&&!state.ready){await pull();return;}
    $('aiAction').disabled=true;
    try{await post(state.installed?'/api/setup/start':'/api/setup/runtime');await check();}
    catch(e){$('aiState').textContent=e.message;$('aiAction').disabled=false;}
  };
  $('aiSettings').onclick=()=>document.querySelector('[data-studio="help"]').click();
  $('checkSetup').onclick=check;
  $('pullModel').onclick=()=>local?pull():check();
  $('exitApp').onclick=async()=>{
    if(!local){window.close();return;}
    if(!confirm('Encerrar o servidor do Dark Forge?'))return;
    try{await post('/api/setup/exit');clearTimeout(timer);$('aiState').textContent='Dark Forge encerrado. Você pode fechar esta aba.';}
    catch(e){$('pullStatus').textContent=e.message;}
  };
  window.addEventListener('focus',()=>{if(local)check();});
  check();
})();

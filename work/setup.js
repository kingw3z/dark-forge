(() => {
  const $=id=>document.getElementById(id);
  const local=location.protocol==='http:'&&location.hostname==='127.0.0.1';
  const banner=document.createElement('div');banner.className='panel';banner.id='localAI';
  banner.innerHTML='<h3>Assistente local</h3><p id="aiState" role="status">Verificando instalação…</p><div class="actions"><button class="primary" id="aiAction">Configurar IA local</button><button id="aiSettings">Configurações</button></div><p class="hint" id="aiHint"></p><progress id="aiProgress" max="100" value="0" hidden></progress>';
  document.querySelector('.studio-nav').before(banner);
  const external=$('allowExternalTranslation');
  try{external.checked=localStorage.getItem('df-allow-external-translation')==='true';}catch(e){}
  external.addEventListener('change',()=>{try{localStorage.setItem('df-allow-external-translation',String(external.checked));}catch(e){}});
  let state=null,lastReady=false,timer,checking=false,starting=false;
  async function post(path,data={}){
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Dark-Forge':document.querySelector('meta[name="df-token"]')?.content||''},body:JSON.stringify(data)});
    const d=await r.json();if(!r.ok)throw Error(d.error||'Falha na conexão.');return d;
  }
  window.DFLocalTranslate=async fields=>{
    if(!state?.ready)return null;
    const d=await post('/api/translate',{fields});
    if(!Array.isArray(d.fields)||d.fields.length!==fields.length)throw Error('Tradução local incompleta.');
    return d.fields;
  };
  function schedule(){clearTimeout(timer);timer=setTimeout(check,state?.ready?30000:3000);}
  async function check(){
    if(!local){$('aiState').textContent='Abra DarkForge.exe para configurar a IA local.';$('aiAction').hidden=true;$('pullModel').disabled=true;return;}
    if(checking)return;checking=true;
    try{
      const r=await fetch('/api/setup/status');if(!r.ok)throw Error();state=await r.json();
      const setup=state.setup||{},rt=state.runtime||{},dl=state.download||{};
      const busy=!!(setup.running||rt.running||dl.running||starting),active=rt.running?rt:dl.running?dl:null;
      const button=$('aiAction');button.hidden=!!state.ready&&!busy;button.disabled=busy;
      $('pullModel').disabled=busy||!!state.ready;$('pullModel').textContent=state.ready?'IA pronta':'Configurar IA local';
      $('aiProgress').hidden=!active;if(active)$('aiProgress').value=active.progress||0;
      if(busy){$('aiState').textContent=(setup.message||'Configurando IA')+(active?' · '+(active.progress||0)+'%':'');button.textContent='Configurando…';}
      else if(state.ready){$('aiState').textContent='Ollama conectado · Qwen3 4B pronto.';}
      else{
        button.textContent='Configurar IA local';
        $('aiState').textContent=setup.stage==='error'?setup.message:state.running?'Ollama conectado. Falta baixar o modelo.':state.installed?'Ollama instalado. O aplicativo pode iniciá-lo.':'Ollama ainda não encontrado.';
      }
      $('aiHint').textContent=state.ready?'Nenhum download necessário.':'O botão reutiliza instalações existentes e baixa somente o que faltar. Ollama pode ocupar cerca de 1,8 GB e Qwen3 4B cerca de 2,5 GB.';
      $('pullStatus').textContent=$('aiState').textContent;
      if(state.ready!==lastReady){lastReady=state.ready;window.dispatchEvent(new CustomEvent('df-provider-ready',{detail:state.ready}));}
    }catch(e){$('aiState').textContent='Não foi possível conectar ao servidor local. Abra DarkForge.exe novamente.';$('aiAction').textContent='Verificar novamente';$('pullStatus').textContent=$('aiState').textContent;}
    finally{checking=false;schedule();}
  }
  async function configure(){
    if(!local||starting||state?.setup?.running)return;
    if(!state){await check();return;}
    if(state.ready)return;
    starting=true;$('aiAction').disabled=true;$('pullModel').disabled=true;
    let error='';
    try{await post('/api/setup/configure');state.setup={running:true,message:'Verificando instalações existentes'};}
    catch(e){error=e.message;}
    finally{starting=false;await check();if(error){$('aiState').textContent=error;$('pullStatus').textContent=error;}}
  }
  $('aiAction').onclick=configure;$('pullModel').onclick=configure;
  $('aiSettings').onclick=()=>document.querySelector('[data-studio="help"]').click();
  $('checkSetup').onclick=check;
  $('exitApp').onclick=async()=>{
    if(!local){window.close();return;}
    if(!confirm('Encerrar o servidor do Dark Forge?'))return;
    try{await post('/api/setup/exit');clearTimeout(timer);$('aiState').textContent='Dark Forge encerrado. Você pode fechar esta aba.';}
    catch(e){$('pullStatus').textContent=e.message;}
  };
  window.addEventListener('focus',()=>{if(local)check();});check();
})();

(() => {
  const local=location.protocol==='http:'&&location.hostname==='127.0.0.1';
  if(!local)return;
  const panel=document.createElement('div');panel.className='panel';
  panel.innerHTML='<h3>Atualizações</h3><p id="updateState" role="status">Verificando versão…</p><div class="actions"><button id="checkUpdate">Verificar agora</button><button id="installUpdate" class="primary" hidden>Instalar e reiniciar</button></div>';
  document.getElementById('studioHelp').append(panel);
  const status=panel.querySelector('#updateState'),check=panel.querySelector('#checkUpdate'),install=panel.querySelector('#installUpdate');
  let timer;
  async function post(path){
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Dark-Forge':document.querySelector('meta[name="df-token"]')?.content||''},body:'{}'});
    const d=await r.json();if(!r.ok)throw Error(d.error||'Falha na atualização.');return d;
  }
  async function refresh(){
    try{
      const r=await fetch('/api/update/status');if(!r.ok)throw Error();
      const s=await r.json();status.textContent='Versão '+s.version+' · '+s.message+(s.status==='downloading'?' '+s.progress+'%':'');
      install.hidden=s.status!=='ready';check.disabled=['checking','downloading'].includes(s.status);
      if(s.status==='ready')document.getElementById('localAI').querySelector('h3').textContent='Assistente local · atualização disponível';
      clearTimeout(timer);timer=setTimeout(refresh,['checking','downloading','idle'].includes(s.status)?2000:30000);
    }catch(e){status.textContent='Atualizador indisponível.';clearTimeout(timer);timer=setTimeout(refresh,30000);}
  }
  check.onclick=async()=>{try{await post('/api/update/check');await refresh();}catch(e){status.textContent=e.message;}};
  install.onclick=async()=>{
    if(!confirm('Salvar seu trabalho e reiniciar o Dark Forge para instalar a atualização verificada?'))return;
    install.disabled=true;
    try{await post('/api/update/install');clearTimeout(timer);status.textContent='Reiniciando com a atualização.';}
    catch(e){status.textContent=e.message;install.disabled=false;}
  };
  refresh();
})();

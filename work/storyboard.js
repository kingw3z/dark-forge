(() => {
  const $=id=>document.getElementById(id);
  const fields=['action','camera','motion','sound'];
  const cameras=['Plano geral, câmera fixa, mostrar o espaço e a posição dos personagens.','Plano médio, leve aproximação, manter a direção de tela.','Close-up do detalhe principal, câmera estável.','Plano aberto lateral, acompanhar a ação sem cruzar o eixo.','Plano detalhe, câmera fixa, mostrar o resultado da ação.'];
  const beats=['Estabelecer o ambiente e a situação inicial','Desenvolver a ação principal','Mostrar a reação ou mudança','Concluir a ação principal','Mostrar o resultado e encerrar'];
  function localDraft(p,count){
    const text=(p.script||p.concept).trim();
    let clauses=text.match(/[^.!?;\n]+[.!?;]?/g)?.map(x=>x.trim()).filter(Boolean)||[text];
    if(clauses.length===1) {
      const split=text.split(/\s+(?:e depois|em seguida|depois|por fim|finalmente)\s+/i).filter(Boolean);
      if(split.length>1)clauses=split;
    }
    return Array.from({length:count},(_,i)=>{
      const phase=count===1?1:Math.round(i*4/(count-1));
      const piece=clauses.length>=count?clauses.slice(Math.floor(i*clauses.length/count),Math.floor((i+1)*clauses.length/count)).join(' '):(clauses[i]||'');
      const focus=[
        'Mostrar a situação inicial antes do movimento',
        'Executar a ação principal em sequência visível',
        'Acompanhar o momento de mudança da ação',
        'Mostrar a conclusão e suas consequências visíveis',
        'Sustentar o resultado por um instante'
      ][phase];
      return {action:piece||'[Descrever ação específica deste plano: '+focus+']',camera:cameras[phase],motion:['Movimento discreto antes da ação.','Ação contínua, com início e fim legíveis.','Marcar a mudança de ritmo no momento principal.','Acompanhar o movimento até sua conclusão.','Desacelerar e sustentar o último quadro.'][phase],sound:'Seguir a direção de áudio do projeto.',size:['Plano geral','Plano médio','Close-up','Plano geral','Plano detalhe'][phase]};
    });
  }
  function timed(items,duration){
    return items.map((s,i)=>({...s,start:Math.round(i*duration*10/items.length)/10,end:Math.round((i+1)*duration*10/items.length)/10, id:crypto.randomUUID?.()||String(Date.now()+Math.random()),ref:null}));
  }
  let backend=false;
  async function detect(){
    if(location.protocol!=='http:'||location.hostname!=='127.0.0.1')return;
    try{const r=await fetch('/api/status');if(!r.ok)return;const s=await r.json();const changed=backend!==s.ready;backend=s.ready===true;
      $('draftMode').options[1].disabled=false;
      if(backend){if(changed||!$('draftMode').dataset.initialized)$('draftMode').value='ai';$('draftStatus').textContent='Ollama conectado · '+s.model;}
      else if(!$('draftMode').dataset.initialized){$('draftMode').value='ai';$('draftStatus').textContent='Configure o Ollama em Modelos e conexões para gerar com IA.';}
      $('draftMode').dataset.initialized='1';
    }catch(e){}
  }
  async function draft(advance=false){
    let p=window.DF.getProject();const status=$('draftStatus'),btn=$('draftStoryboard');
    if(!p.concept&&!p.script){status.textContent='Escreva o conceito ou roteiro primeiro.';return;}
    if(!Number.isFinite(p.duration)||p.duration<1||p.duration>3600){status.textContent='Informe uma duração entre 1 e 3600 segundos.';return;}
    if(p.shots.length&&!confirm('Substituir os quadros atuais pelo novo storyboard?'))return;
    const count=Math.min(Number($('draftCount').value)||5,Math.max(1,Math.floor(p.duration)));
    btn.disabled=true;status.textContent='Preparando storyboard…';
    try{
      let items;
      if($('draftMode').value==='ai'){
        status.textContent=p.enrichEnabled?'Enriquecendo a direção e criando o storyboard…':'Criando o storyboard com Ollama…';
        await window.DFEnrich.ready();
        p=await window.DFEnrich.ensure(p);
        const r=await fetch('/api/storyboard',{method:'POST',headers:{'Content-Type':'application/json','X-Dark-Forge':document.querySelector('meta[name="df-token"]')?.content||''},body:JSON.stringify({project:p,count})});
        const data=await r.json();if(!r.ok)throw Error(data.error||'Falha na IA.');
        items=data.shots;
        if(!Array.isArray(items)||items.length!==count||items.some(s=>!s||fields.some(k=>typeof s[k]!=='string')))throw Error('A IA retornou quadros inválidos.');
      }else items=localDraft(p,count);
      const sizes=['Plano geral','Plano médio','Close-up','Plano detalhe','POV','Outro'];
      items=items.map(s=>({...s,size:sizes.includes(s.size)?s.size:'Outro'}));
      window.DF.replaceShots(timed(items,p.duration));window.DF.showStage(advance?1:2);
      status.textContent='Storyboard criado. Revise ações, câmera e tempos.';
    }catch(e){status.textContent='Não foi possível gerar o storyboard. '+e.message;}
    finally{btn.disabled=false;}
  }
  $('draftStoryboard').onclick=()=>draft();
  $('next').addEventListener('click',e=>{
    if(document.querySelector('[data-panel="0"]').classList.contains('active')&&
       !window.DF.getProject().shots.length&&(window.DF.getProject().concept||window.DF.getProject().script)){
      e.stopImmediatePropagation();draft(true);
    }
  },true);
  const aiPrompt=document.createElement('button');
  aiPrompt.textContent='Gerar prompt com IA';aiPrompt.className='primary';aiPrompt.hidden=true;
  $('generate').addEventListener('click',e=>{
    if(backend){e.stopImmediatePropagation();aiPrompt.click();}
  },true);
  aiPrompt.onclick=async()=>{
    const status=$('status'),p=window.DF.getProject();
    if(!p.shots.length){status.textContent='Crie e revise pelo menos um quadro primeiro.';return;}
    aiPrompt.disabled=true;status.textContent='Gerando o prompt em inglês…';
    try{
      const r=await fetch('/api/prompt',{method:'POST',headers:{'Content-Type':'application/json','X-Dark-Forge':document.querySelector('meta[name="df-token"]')?.content||''},body:JSON.stringify({project:p})});
      const data=await r.json();if(!r.ok||typeof data.prompt!=='string'||!data.prompt.trim())throw Error(data.error||'Resposta inválida.');
      window.DFExport.acceptPrompt(p,data.prompt);
      status.textContent=data.warnings?.length ? 'Revise o storyboard: '+data.warnings.join(' ') : 'Prompt gerado com IA. Revise e edite antes de exportar.';
    }catch(e){status.textContent='Falha na geração com IA. '+e.message;}
    finally{aiPrompt.disabled=false;}
  };
  detect();
  window.addEventListener('df-provider-ready',detect);
  window.DFStoryboard={localDraft,timed,draft};
})();

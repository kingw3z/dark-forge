/* Dark Forge manga image prompt studio. Mount in #mangaPromptStudio. */
(() => {
  const root=document.getElementById('mangaPromptStudio');
  if(!root)return;
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const $=id=>root.querySelector('#im-'+id);
  const style=document.createElement('style');
  style.textContent=`
  #mangaPromptStudio .im-panel{background:var(--panel,#191b25);border:1px solid var(--line,#393c4d);border-radius:14px;padding:18px;margin:14px 0}
  #mangaPromptStudio .im-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}
  #mangaPromptStudio .im-field{display:flex;flex-direction:column;gap:5px;margin:8px 0}
  #mangaPromptStudio label{font-weight:700;font-size:12px}
  #mangaPromptStudio input,#mangaPromptStudio textarea,#mangaPromptStudio select{width:100%;background:#101119;color:#f3f1fa;border:1px solid #393c4d;border-radius:8px;padding:10px;font:inherit}
  #mangaPromptStudio textarea{min-height:74px;resize:vertical}
  #mangaPromptStudio .im-out{min-height:210px;font:12px/1.55 ui-monospace,Consolas,monospace}
  #mangaPromptStudio .im-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
  #mangaPromptStudio .im-muted{font-size:12px;color:var(--muted,#aaa9bb)}
  #mangaPromptStudio h2,#mangaPromptStudio h3{margin:0 0 8px}
  #mangaPromptStudio .im-status{min-height:20px;color:#d4c4ff;font-size:12px}
  `;
  document.head.append(style);
  const field=(id,label,placeholder='',type='text')=>`<div class="im-field"><label for="im-${id}">${label}</label>${type==='area'? `<textarea id="im-${id}" placeholder="${esc(placeholder)}"></textarea>`:`<input id="im-${id}" placeholder="${esc(placeholder)}">`}</div>`;
  root.innerHTML=`
  <div class="im-panel"><div class="eyebrow">Imagens de referência</div><h2>Estúdio de quadros de mangá</h2>
  <p class="im-muted">Crie prompts de imagens sequenciais para orientar a animação. Cada quadro representa um instante visível. Use as mesmas referências de personagem em todas as gerações.</p>
  <div class="im-actions"><button id="im-import">Importar do storyboard</button><button id="im-example">Carregar exemplo</button></div>
  <div class="im-grid">${field('concept','Cena e objetivo','Descreva a cena','area')}${field('characters','Identidade dos personagens','Rosto, cabelo, roupa, cores e objetos','area')}</div>
  <div class="im-grid">${field('setting','Cenário','Local, luz e elementos fixos','area')}${field('geography','Geografia e continuidade','A à esquerda, B à direita; eixo da cena','area')}</div>
  <div class="im-grid">${field('style','Estilo visual','Mangá em preto e branco, hachuras, retículas','area')}${field('avoid','Restrições','Sem texto, sem marcas, sem trocar roupas','area')}</div>
  <div class="im-grid">${field('lighting','Luz e cor','Ex.: noite azul, luz dourada de recorte','area')}${field('refs','Referências e elementos fixos','Ex.: referência A para rosto, B para cenário','area')}</div>
  <div class="im-grid"><div class="im-field"><label for="im-count">Quantidade</label><select id="im-count"><option>3</option><option selected>4</option></select></div>
  <div class="im-field"><label for="im-layout">Formato</label><select id="im-layout"><option value="individual">Quadros individuais</option><option value="sheet">Página com quadros</option><option value="both">Ambos</option></select></div>
  <div class="im-field"><label for="im-ratio">Proporção</label><select id="im-ratio"><option>16:9</option><option>9:16</option><option>1:1</option><option>4:3</option><option>3:4</option></select></div>
  <div class="im-field"><label for="im-direction">Leitura da página</label><select id="im-direction"><option value="rtl">Direita para esquerda</option><option value="ltr">Esquerda para direita</option></select></div></div></div>
  <div class="im-panel"><h3>Direção de cada quadro</h3><p class="im-muted">Defina ação e enquadramento. Para lutas, mostre preparação, ação e reação com posições legíveis.</p><div id="im-panels"></div></div>
  <div class="im-panel"><h3>Prompts de imagem</h3><div class="im-actions"><button id="im-generate" class="primary">Gerar prompts</button><button id="im-copy">Copiar</button><button id="im-download">Baixar TXT</button></div><div id="im-extra-controls" class="im-actions"></div>
  <p id="im-status" class="im-status" role="status"></p><textarea id="im-output" class="im-out" aria-label="Prompts de imagem editáveis" placeholder="Os prompts aparecerão aqui."></textarea>
  <p class="im-muted">O resultado é editável. Anexe a mesma imagem de referência ao gerador de imagens e use o prompt correspondente a cada quadro.</p></div>`;
  const value=id=>$(id).value.trim();
  let panels=Array.from({length:4},()=>({action:'',camera:'',moment:''}));
  function readPanels(){
    root.querySelectorAll('[data-im-panel]').forEach(el=>{
      const p=panels[Number(el.dataset.imPanel)];
      el.querySelectorAll('[data-im-field]').forEach(input=>p[input.dataset.imField]=input.value);
    });
  }
  function renderPanels(){
    $('panels').innerHTML=panels.slice(0,Number(value('count'))).map((p,i)=>`
      <div class="im-panel" data-im-panel="${i}"><h3>Quadro ${i+1}</h3>
      <div class="im-field"><label>Ação visível</label><textarea data-im-field="action" placeholder="O que acontece neste instante?">${esc(p.action)}</textarea></div>
      <div class="im-grid"><div class="im-field"><label>Enquadramento e câmera</label><input data-im-field="camera" value="${esc(p.camera)}" placeholder="Ex.: close-up lateral"></div>
      <div class="im-field"><label>Momento e continuidade</label><input data-im-field="moment" value="${esc(p.moment)}" placeholder="Ex.: preparação, impacto ou reação"></div></div></div>`).join('');
  }
  function fill(project){
    const p=project||{};
    $('concept').value=p.concept||p.script||'';
    $('characters').value=typeof p.characters==='string'?p.characters:(p.characters||[]).map(c=>[c.name,c.appearance,c.continuity].filter(Boolean).join(' · ')).join('\n');
    $('setting').value=p.setting||'';$('geography').value=p.geography||'';
    $('style').value=p.style||'';$('avoid').value=p.avoid||'';
    $('lighting').value=p.lighting||'';$('refs').value='';
    if([...$('ratio').options].some(o=>o.value===p.aspect))$('ratio').value=p.aspect;
    const shots=[...(p.shots||[])].sort((a,b)=>Number(a.start)-Number(b.start)).slice(0,4);
    if(shots.length>=3)$('count').value=String(shots.length);
    panels=Array.from({length:4},(_,i)=>({action:shots[i]?.action||'',camera:shots[i]?.camera||'',moment:shots[i]?.motion||''}));
    renderPanels();
  }
  $('import').onclick=()=>{
    const p=window.DF?.getProject?.();
    if(!p){$('status').textContent='Projeto principal indisponível.';return;}
    if((value('concept')||panels.some(p=>p.action))&&!confirm('Substituir os campos desta aba pelos dados do projeto?'))return;
    fill(p);$('status').textContent='Dados importados. Revise os quadros antes de gerar.';
  };
  $('example').onclick=()=>{
    if((value('concept')||panels.some(p=>p.action))&&!confirm('Substituir os campos pelo exemplo?'))return;
    fill({concept:'Dois dançarinos atravessam uma praça em uma sequência de movimentos.',
      characters:'A: cabelo curto, casaco claro. B: cabelo longo preso, casaco escuro.',
      setting:'Praça de pedra à noite, luz azul ambiente e recorte dourado.',geography:'A à esquerda, B à direita. Manter o eixo.',
      style:'Mangá preto e branco, tinta nítida, retículas e hachuras.',avoid:'Sem balões, sem letras, sem marcas.',aspect:'16:9',
      shots:[{action:'Os dois começam em posições opostas.',camera:'Plano geral lateral',motion:'Preparação'},
      {action:'A avança um passo e estende o braço.',camera:'Plano médio lateral',motion:'Avanço'},
      {action:'B gira e recua enquanto A passa.',camera:'Plano detalhe dos pés',motion:'Giro'},
      {action:'Ambos terminam lado a lado.',camera:'Plano geral lateral',motion:'Conclusão'}]});
    $('status').textContent='Exemplo carregado.';
  };
  $('count').onchange=()=>{readPanels();renderPanels();};
  const cache=new Map();
  async function en(text){
    const s=String(text||'').trim();if(!s)return '';
    if(cache.has(s))return cache.get(s);
    if(window.DFExport?.translate)return window.DFExport.translate(s);
    const chunks=[];let remaining=s;
    while(remaining.length>180){let n=remaining.lastIndexOf(' ',180);if(n<80)n=180;chunks.push(remaining.slice(0,n));remaining=remaining.slice(n).trim();}
    if(remaining)chunks.push(remaining);
    const translated=[];
    for(const chunk of chunks){
      const r=await fetch('https://api.mymemory.translated.net/get?q='+encodeURIComponent(chunk)+'&langpair=pt-BR|en');
      if(!r.ok)throw Error('Tradução indisponível.');
      const d=await r.json();if(d.responseStatus!==200||!d.responseData?.translatedText)throw Error('Limite ou falha na tradução.');
      const t=document.createElement('textarea');t.innerHTML=d.responseData.translatedText;translated.push(t.value.trim());
    }
    const result=translated.join(' ');cache.set(s,result);return result;
  }
  function build(data){
    const common=[
      'Keep the same character designs, clothing, proportions, environment and lighting across all related images.',
      data.style&&'Visual style: '+data.style,
      data.characters&&'Character identity: '+data.characters,
      data.setting&&'Setting: '+data.setting,
      data.lighting&&'Lighting and palette: '+data.lighting,
      data.refs&&'Reference guidance: '+data.refs,
      data.geography&&'Screen geography: '+data.geography,
      data.concept&&'Scene context, for continuity only: '+data.concept,
      'Prioritize clear silhouettes, readable poses, natural anatomy, consistent perspective and a clear line of action.',
      'No captions, speech balloons, lettering, logos or watermarks.',
      data.avoid&&'Additional restrictions: '+data.avoid
    ].filter(Boolean);
    const sections=[];
    if(data.layout!=='sheet')data.panels.forEach((p,i)=>sections.push(
      'IMAGE '+(i+1)+' · '+data.ratio+'\n'+['Create one manga keyframe for an animation reference. Use a single full-frame composition without panels.',...common,'Visible moment: '+p.action,p.camera&&'Framing: '+p.camera,p.moment&&'Beat: '+p.moment,
      'Depict only the specified instant, without showing later events or multiple poses of the same character. Use the supplied character reference images when available.'].filter(Boolean).join('\n')));
    if(data.layout!=='individual')sections.push('MANGA PAGE · '+data.ratio+'\n'+[
      'Create a manga page with distinct gutters and readable panel composition.',...common,'Compose a page with exactly '+data.panels.length+' clearly separated panels, read '+(data.direction==='ltr'?'from left to right':'from right to left')+'. Keep the panel order below. Do not merge moments.',
      ...data.panels.map((p,i)=>'Panel '+(i+1)+'. '+[p.action,p.camera,p.moment].filter(Boolean).join(' | '))
    ].join('\n'));
    return sections.join('\n\n--------------------\n\n');
  }
  async function getData(){
    readPanels();const selected=panels.slice(0,Number(value('count')));
    if(selected.some(p=>!p.action.trim()))throw Error('Preencha a ação de cada quadro.');
    const data={layout:value('layout'),ratio:value('ratio'),direction:value('direction')};
    const keys=['concept','characters','setting','geography','style','avoid','lighting','refs'];
    const fields=[...keys.map(value),...selected.flatMap(p=>[p.action,p.camera,p.moment])];
    const translated=await window.DFLocalTranslate?.(fields);
    if(translated){
      keys.forEach((k,i)=>data[k]=translated[i]);
      data.panels=selected.map((p,i)=>({action:translated[keys.length+i*3],camera:translated[keys.length+i*3+1],moment:translated[keys.length+i*3+2]}));
      return data;
    }
    for(const k of keys)data[k]=await en(value(k));
    data.panels=[];
    for(const p of selected)data.panels.push({action:await en(p.action),camera:await en(p.camera),moment:await en(p.moment)});
    return data;
  }
  const separator='\n\n--------------------\n\n';
  function buildPanel(data,index){
    if(!data.panels?.[index])throw Error('Quadro inválido.');
    return build({...data,layout:'individual',panels:[data.panels[index]]}).replace(/^IMAGE 1 /,'IMAGE '+(index+1)+' ');
  }
  function getPrompts(){return $('output').value.split(separator).map(s=>s.trim()).filter(Boolean);}
  function setPrompts(prompts){$('output').value=Array.isArray(prompts)?prompts.join(separator):String(prompts||'');}
  $('generate').onclick=async()=>{
    $('generate').disabled=true;$('status').textContent='Preparando os prompts em inglês…';
    try{
      const data=await getData();setPrompts(build(data));$('status').textContent='Prompts prontos. Revise a tradução e a continuidade.';
    }catch(e){$('status').textContent=e.message+' Verifique a conexão e tente novamente.';}
    finally{$('generate').disabled=false;}
  };
  $('copy').onclick=async()=>{
    if(!value('output'))return;
    try{await navigator.clipboard.writeText(value('output'));$('status').textContent='Copiado.';}
    catch(e){$('output').focus();$('output').select();$('status').textContent='Selecione e copie o texto.';}
  };
  $('download').onclick=()=>{
    if(!value('output'))return;
    const url=URL.createObjectURL(new Blob([value('output')],{type:'text/plain;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download='dark-forge-manga-prompts.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  };
  function setPanels(items){
    panels=Array.from({length:4},(_,i)=>({action:items[i]?.action||'',camera:items[i]?.camera||'',moment:items[i]?.motion||items[i]?.moment||''}));
    renderPanels();
  }
  window.DFImageStudio={build,buildPanel,getData,getPrompts,setPrompts,setPanels,controls:$('extra-controls'),status:$('status')};
  renderPanels();
})();

/* Dark Forge prompt and delivery module. Requires window.DF.getProject(). */
(() => {
  const $ = id => document.getElementById(id);
  const clean = value => String(value ?? '').trim();
  let packageData = null;
  const translations = new Map();
  const glossary = new Map(Object.entries({
    'plano geral':'Wide shot', 'plano médio':'Medium shot', 'plano detalhe':'Detail shot',
    'close-up':'Close-up', 'pov':'Point of view', 'outro':'Unspecified shot size',
    'câmera fixa':'Locked-off camera', 'câmera estática':'Static camera',
    'aproximação lenta':'Slow push-in', 'sem música':'No music', 'sem diálogo':'No dialogue',
    'sem diálogos':'No dialogue', 'sem texto ou logotipos':'No text or logos',
    'sem texto':'No text', 'sem pessoas':'No people', 'à esquerda':'Screen left',
    'à direita':'Screen right', 'somente efeitos sonoros':'Sound effects only'
  }));
  const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');

  async function translate(value, names=[]) {
    const source = clean(value);
    if (!source) return source;
    const key=source.toLocaleLowerCase('pt-BR').replace(/[.!?]+$/,'');
    if(glossary.has(key))return glossary.get(key);
    let protectedText=source;
    const labels=[];
    for(const name of [...new Set(names.map(clean).filter(n=>n.length>=3))].sort((a,b)=>b.length-a.length)){
      const re=new RegExp('(?<![\\p{L}\\p{N}_])'+escapeRe(name)+'(?![\\p{L}\\p{N}_])','gu');
      if(re.test(protectedText)){
        re.lastIndex=0;
        const label='Personagem '+String.fromCharCode(65+labels.length);
        protectedText=protectedText.replace(re,label);labels.push({label,name});
      }
    }
    const cacheKey=protectedText+'|'+JSON.stringify(labels);
    if (translations.has(cacheKey)) return translations.get(cacheKey);
    let localResult=window.DFLocalTranslate ? await window.DFLocalTranslate([protectedText]) : null;
    if(localResult){
      let translated=localResult[0];
      for(const {label,name} of labels){
        translated=translated.replace(new RegExp(escapeRe(label.replace('Personagem','Character')),'gi'),()=>name)
          .replace(new RegExp(escapeRe(label),'gi'),()=>name);
      }
      translations.set(cacheKey,translated);return translated;
    }
    if(!$('allowExternalTranslation')?.checked)throw new Error('Configure o Ollama em Modelos e conexões ou autorize a tradução externa nessa tela.');
    // MyMemory accepts at most 500 UTF-8 bytes per request.
    const chunks=[];let remaining=protectedText;
    while(new TextEncoder().encode(remaining).length>400){
      let cut=Math.min(remaining.length,400);
      while(new TextEncoder().encode(remaining.slice(0,cut)).length>400)cut--;
      const space=remaining.lastIndexOf(' ',cut);
      if(space>cut/2)cut=space;
      chunks.push(remaining.slice(0,cut).trim());remaining=remaining.slice(cut).trim();
    }
    if(remaining)chunks.push(remaining);
    const parts=[];
    for(const chunk of chunks){
    const url = 'https://api.mymemory.translated.net/get?q=' + encodeURIComponent(chunk) + '&langpair=pt-BR|en';
    const response = await fetch(url);
    if (!response.ok) throw new Error('A tradução ficou indisponível. Revise os campos em inglês e tente novamente.');
    const data = await response.json();
    if (!data.responseData?.translatedText || data.responseStatus !== 200) throw new Error('A tradução falhou. Revise os campos em inglês e tente novamente.');
    const el = document.createElement('textarea'); el.innerHTML = data.responseData.translatedText;
    parts.push(el.value.trim());
    }
    let translated=parts.join(' ');
    for(const {label,name} of labels){
      const english=label.replace('Personagem','Character');
      translated=translated.replace(new RegExp(escapeRe(english),'gi'),()=>name);
    }
    translations.set(cacheKey,translated);
    return translated;
  }

  async function createPackage(project) {
    const names=(project.characters||[]).map(c=>c.name);
    const windowScene=/\bjanela\b/i.test([project.concept,project.script,project.setting].join(' '));
    const tr = async v => {
      if(windowScene && /^a mão empurra a folha[.!]?$/i.test(clean(v)))return 'The hand pushes the window sash';
      return translate(v,names);
    };
    const shots = [...(project.shots || [])].sort((a,b) => Number(a.start) - Number(b.start));
    const lines = [
      'DARK FORGE — ANIMATION PRODUCTION PROMPT',
      'Create a coherent animated sequence. Follow the timed shot list precisely. Show each action in causal order, including its visible preparation, movement, impact and reaction when specified. Maintain character identity, screen geography, visual continuity and readable action between cuts. Keep each shot focused on its named subject and movement. Keep action non-graphic.',
      'TITLE: ' + (clean(project.title) || 'Untitled'),
      ...(project.includeContext ? ['CONCEPT: ' + (await tr(project.concept) || 'Use the shot list as the source of action.'), 'STORY: ' + (await tr(project.script) || 'Follow the chronological storyboard.')] : []),
      'VISUAL STYLE: ' + (await tr(project.style) || 'Maintain a consistent visual style throughout.'),
      'SETTING: ' + (await tr(project.setting) || 'Maintain a consistent environment.'),
      'GEOGRAPHY LOCK: ' + (await tr(project.geography) || 'Keep character screen positions and movement directions consistent across cuts.'),
      'FORMAT: ' + (clean(project.aspect) || '16:9') + '; target duration ' + (clean(project.duration) || 'as defined by the shot list') + ' seconds.',
      ...((project.characters||[]).length ? ["CHARACTERS: Use the supplied visual references to preserve each character's face, hair, outfit, proportions and colors. Attach the reference images separately in the generation service."] : [])
    ];
    for (const [i,c] of (project.characters || []).entries()) {
      lines.push(`${i+1}. ${clean(c.name) || 'Unnamed character'}${c.source ? ` (reference: ${clean(c.source)})` : ''}. Appearance and identity: ${await tr(c.appearance) || 'Follow supplied visual references.'} Performance and voice: ${await tr(c.voice) || 'No specified voice.'} Position and continuity: ${await tr(c.continuity) || 'Follow the geography lock.'} Visual reference files: ${(c.refs || []).map(r => clean(r.name)).join(', ') || 'none supplied'}.`);
    }
    lines.push('TIMED STORYBOARD:');
    for (const [i,s] of shots.entries()) {
      lines.push(`SHOT ${String(i+1).padStart(2,'0')} | ${clean(s.start) || '0'}–${clean(s.end) || '?'}s\nShot size: ${await tr(s.size) || 'As storyboarded.'}\nCamera and composition: ${await tr(s.camera) || 'Keep the subject readable.'}\nAction: ${await tr(s.action) || 'Hold the scene.'}\nMovement / animation: ${await tr(s.motion) || 'Preserve continuity.'}\nSound: ${await tr(s.sound) || 'As in the audio direction.'}${s.ref?.name ? '\nStoryboard reference: ' + clean(s.ref.name) : ''}`);
    }
    lines.push('AUDIO DIRECTION: ' + (await tr(project.audio) || 'Use only sounds explicitly specified in the storyboard.'));
    if (clean(project.custom)) lines.push('ADDITIONAL CREATIVE DIRECTION: ' + await tr(project.custom));
    lines.push('AVOID: ' + (await tr(project.avoid) || 'No unrequested characters, text, logos, style drift, identity changes or contradictory geography.'));
    if(Number(project.duration)>45)lines.push('For production, divide the storyboard into contiguous segments of at most 45 seconds and preserve continuity when assembling them.');
    return {version:'Dark Forge — Pré-Produção 1.0', target:'Kling 4.5', createdAt:new Date().toISOString(), project, prompt:lines.join('\n\n')};
  }
  function download(name, content, type) {
    const url = URL.createObjectURL(new Blob([content], {type}));
    const a = document.createElement('a'); a.href=url; a.download=name; document.body.append(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function slug(s) { return clean(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/gi,'-').replace(/^-|-$/g,'').toLowerCase() || 'dark-forge'; }
  function shotPrompts(prompt) {
    const blocks=String(prompt||'').split(/\n\s*\n/).map(s=>s.trim()).filter(Boolean);
    const first=blocks.findIndex(s=>/^SHOT\s+\d+\s*\|/i.test(s));
    if(first<0)return [];
    const shared=blocks.slice(0,first).filter(s=>! /^(CONCEPT|STORY|TIMED STORYBOARD|TIMED STORYBOARD:)\s*:?/i.test(s));
    const shots=blocks.filter(s=>/^SHOT\s+\d+\s*\|/i.test(s));
    const ending=blocks.filter(s=>/^(AUDIO DIRECTION|AVOID|ADDITIONAL DIRECTION|ADDITIONAL CREATIVE DIRECTION):/i.test(s));
    return shots.map(shot=>{
      const range=shot.match(/^SHOT\s+\d+\s*\|\s*([\d.]+)\s*[–-]\s*([\d.]+)s/i);
      const context=shared.map(s=>range&&s.startsWith('FORMAT:') ? s.replace(/Target duration:\s*[\d.]+\s*seconds/i,'Target duration: '+Math.round((Number(range[2])-Number(range[1]))*100)/100+' seconds') : s);
      return [...context,shot,...ending].join('\n\n');
    });
  }
  function refreshShots() {
    const select=$('shotPromptSelect'),copy=$('copyShotPrompt');
    if(!select||!copy)return;
    const shots=shotPrompts(packageData?.prompt);
    select.replaceChildren();
    shots.forEach((_,i)=>{const option=document.createElement('option');option.value=String(i);option.textContent='Plano '+String(i+1).padStart(2,'0');select.append(option);});
    select.disabled=copy.disabled=!shots.length;
  }
  async function generate() {
    const status=$('status'), button=$('generate');
    try {
      button && (button.disabled=true);
      status && (status.textContent='Montando o pacote e traduzindo os campos em português…');
      packageData=await createPackage(window.DF.getProject());
      if ($('result')) $('result').textContent=packageData.prompt;
      refreshShots();
      const warnings=review(window.DF.getProject());
      status && (status.textContent=warnings.length ? 'Revise o storyboard: '+warnings.join(' ') : 'Prompt pronto. Revise a tradução e anexe as referências no serviço de geração.');
      return packageData;
    } catch (error) {
      status && (status.textContent=error.message);
      throw error;
    } finally { button && (button.disabled=false); }
  }
  async function ensure() { return packageData || generate(); }
  function bind(id, fn) { const el=$(id); if(el) el.addEventListener('click', () => Promise.resolve(fn()).catch(()=>{})); }
  bind('generate',generate);
  bind('copy',async()=>{const p=await ensure();await navigator.clipboard.writeText(p.prompt);$('status').textContent='Prompt copiado.';});
  bind('copyShotPrompt',async()=>{const p=await ensure();const shot=shotPrompts(p.prompt)[Number($('shotPromptSelect').value)];if(!shot)throw Error('Plano indisponível.');await navigator.clipboard.writeText(shot);$('status').textContent='Prompt do plano copiado.';});
  bind('downloadTxt',async()=>{const p=await ensure();download(slug(p.project.title)+'.txt',p.prompt,'text/plain;charset=utf-8');});
  bind('downloadJson',async()=>{const project=window.DF.getProject();download(slug(project.title)+'.json',JSON.stringify({version:'Dark Forge — Pré-Produção 1.0',target:'Kling 4.5',project,prompt:packageData?.prompt||null},null,2),'application/json;charset=utf-8');});
  bind('downloadPdf',async()=>{const p=await ensure(); const w=window.open('','_blank'); if(!w) throw new Error('Permita janelas para imprimir o PDF.'); const safe=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c])); w.document.write('<!doctype html><html><head><meta charset="utf-8"><title>'+safe(p.project.title||'Dark Forge')+'</title><style>body{font:12pt/1.5 Arial;margin:22mm;color:#111}pre{white-space:pre-wrap;font:10pt/1.5 Arial}h1{font-size:18pt}@media print{button{display:none}}</style></head><body><h1>Dark Forge — Pacote para Kling 4.5</h1><p>Use Imprimir → Salvar como PDF.</p><pre>'+safe(p.prompt)+'</pre><button onclick="print()">Salvar como PDF</button></body></html>');w.document.close();w.focus();w.print();});
  $('result')?.addEventListener('input',()=>{if(packageData){packageData.prompt=$('result').innerText;refreshShots();}});
  function acceptPrompt(project,prompt){
    packageData={version:'Dark Forge — Pré-Produção 2.0',target:'Kling 4.5',createdAt:new Date().toISOString(),project,prompt};
    $('result').textContent=prompt;
    refreshShots();
  }
  function review(project){
    const norm=s=>clean(s).toLocaleLowerCase('pt-BR').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
    const context=[norm(project.concept),norm(project.script)],seen=[],warnings=[];
    (project.shots||[]).forEach((s,i)=>{
      const action=norm(s.action);
      if(!action)warnings.push(`Plano ${i+1} sem ação visível.`);
      else if(action.split(' ').length>=6){
        if(context.some(c=>c&&action.includes(c)))warnings.push(`Plano ${i+1} repete o conceito ou roteiro completo.`);
        if(seen.includes(action))warnings.push(`Plano ${i+1} repete um plano anterior.`);
      }
      seen.push(action);
    });
    return warnings;
  }
  window.DFExport={generate,createPackage,acceptPrompt,translate,review,shotPrompts,invalidate:()=>{packageData=null;refreshShots();}};
})();

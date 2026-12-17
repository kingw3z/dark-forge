const fs=require('fs'),assert=require('assert');
const {JSDOM,VirtualConsole}=require('./qa-dom/node_modules/jsdom');
const html=fs.readFileSync('outputs/Dark_Forge_3_3.html','utf8');
const errors=[],vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
const requests=[];let ready=false,installed=false,running=false;
const dom=new JSDOM(html,{url:'http://127.0.0.1:8765/',runScripts:'dangerously',virtualConsole:vc,pretendToBeVisual:true,
 beforeParse(w){
  w.confirm=()=>true;w.alert=()=>{};
  w.fetch=async(url,opt={})=>{
    requests.push(String(url));const body=opt.body?JSON.parse(opt.body):{};
    let data={};
    if(url==='/api/status'||url==='/api/setup/status')data={ready,installed,running,provider:'ollama',model:'qwen3:4b',runtime:{},download:{}};
    if(url==='/api/setup/runtime'){installed=true;running=true;}
    if(url==='/api/ollama/pull'){ready=true;}
    if(url==='/api/enrich')data={brief:'Plano 1: A luz aparece. Plano 2: A personagem reage.'};
    if(url==='/api/storyboard')data={shots:Array.from({length:body.count},(_,i)=>({action:'Ação '+i,camera:'Plano geral',motion:'Movimento',sound:'Vento',size:'Plano geral'}))};
    if(url==='/api/refine-images')data={prompt:body.text};
    if(url==='/api/translate')data={fields:body.fields};
    if(url==='/api/update/status')data={version:'3.2.0',status:'current',message:'Você está na versão atual.'};
    if(url==='/api/prompt')data={prompt:'English prompt'};
    if(String(url).includes('mymemory'))data={responseStatus:200,responseData:{translatedText:decodeURIComponent(String(url).split('q=')[1].split('&')[0])}};
    return {ok:true,json:async()=>data};
  };
 }});
const w=dom.window,d=w.document,$=id=>d.getElementById(id);
const tick=()=>new Promise(r=>setTimeout(r,30));
(async()=>{
 await tick();assert.equal($('aiAction').textContent,'Instalar Ollama');
 $('aiAction').click();await tick();assert.equal($('aiAction').textContent,'Baixar Qwen3 4B');
 $('aiAction').click();await tick();assert($('aiState').textContent.includes('pronto'));
 $('title').value='Teste';$('concept').value='Luz azul atravessa a praça.';
 $('next').click();await tick();assert.equal(w.DF.getProject().shots.length,5);
 assert(requests.includes('/api/enrich'));assert(w.DF.getProject().enriched.includes('Plano 1'));
 assert(requests.includes('/api/storyboard'));
 w.DF.showStage(2);assert.equal(d.querySelectorAll('[data-shot]').length>0,true);
 await new Promise(r=>setTimeout(r,120));assert.equal(d.querySelectorAll('.df-board-card').length,5);
 $('generate').click();await tick();assert(requests.includes('/api/prompt'));
 assert($('result').textContent.includes('English prompt'));
 d.querySelector('[data-studio="manga"]').click();assert.equal($('videoStudio').hidden,true);
 $('im-import').click();assert($('im-concept').value);
 $('actionExample').click();assert.equal(d.querySelectorAll('[data-im-panel]').length,4);
 $('im-generate').click();await tick();assert($('im-output').value.includes('IMAGE 4'));
 assert(requests.includes('/api/translate'));
 $('refineImages').click();await tick();assert.equal($('restoreImages').hidden,false);
 $('restoreImages').click();$('sendVideo').click();await tick();assert.equal(w.DF.getProject().shots.length,4);
 assert(requests.includes('/api/setup/runtime')&&requests.includes('/api/ollama/pull'));
 assert(!html.toLowerCase().includes('comfyui'));
 assert.equal(errors.length,0,errors.join('\n'));
 console.log('Instalação simulada, storyboard automático, edição e prompts de imagem verificados.');
 dom.window.close();
})().catch(e=>{console.error(e);dom.window.close();process.exitCode=1});

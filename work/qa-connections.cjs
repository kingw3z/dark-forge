const fs=require('fs'),assert=require('assert');
const {JSDOM,VirtualConsole}=require('./qa-dom/node_modules/jsdom');
const html=fs.readFileSync('outputs/Dark_Forge_3_4.html','utf8');
const tick=()=>new Promise(r=>setTimeout(r,40));
function create(ready){
  const calls=[],errors=[],vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
  const dom=new JSDOM(html,{url:'http://127.0.0.1:8765/',runScripts:'dangerously',virtualConsole:vc,
    beforeParse(w){w.fetch=async(url,opt={})=>{
      calls.push(String(url));let data={};
      if(url==='/api/status'||url==='/api/setup/status')data={ready,installed:true,running:true,model:'qwen3:4b',setup:{stage:'idle'}};
      else if(url==='/api/translate')data={fields:JSON.parse(opt.body).fields.map(()=> 'Local English text')};
      else if(String(url).includes('mymemory'))data={responseStatus:200,responseData:{translatedText:'External English text'}};
      return {ok:true,json:async()=>data};
    };}});
  return {dom,calls,errors};
}
(async()=>{
  const local=create(true);await tick();
  assert(local.dom.window.document.getElementById('aiState').textContent.includes('pronto'));
  assert.equal(await local.dom.window.DFExport.translate('Uma frase de teste'),'Local English text');
  assert(local.calls.includes('/api/translate'));assert(!local.calls.some(x=>x.includes('mymemory')||x.includes('/configure')));
  assert.equal(local.errors.length,0);local.dom.window.close();
  const offline=create(false);await tick();
  await assert.rejects(offline.dom.window.DFExport.translate('Outra frase de teste'),/Configure o Ollama/);
  assert(!offline.calls.some(x=>x.includes('mymemory')));
  const box=offline.dom.window.document.getElementById('allowExternalTranslation');box.checked=true;box.dispatchEvent(new offline.dom.window.Event('change'));
  assert.equal(await offline.dom.window.DFExport.translate('Outra frase de teste'),'External English text');
  assert.equal(offline.errors.length,0);offline.dom.window.close();
  console.log('Ollama existente e tradução externa com consentimento verificados.');
})().catch(e=>{console.error(e);process.exitCode=1});

(() => {
  const $=id=>document.getElementById(id);
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function plain(s){return String(s||'').replace(/<br\s*\/?>/gi,' ').replace(/<[^>]+>/g,' ').replace(/~!/g,'').replace(/!~/g,'').replace(/\s+/g,' ').trim()}
  async function search(){
    const q=$('animeQuery').value.trim(),status=$('animeStatus'),box=$('animeResults');
    if(q.length<2){status.textContent='Digite pelo menos 2 letras.';return}
    $('animeSearch').disabled=true;status.textContent='Pesquisando personagens…';box.innerHTML='';
    try{
      const query='query($search:String){Page(page:1,perPage:8){characters(search:$search,sort:SEARCH_MATCH){id name{full native} description(asHtml:false) media(type:ANIME,perPage:2){nodes{title{romaji english}}}}}}';
      const res=await fetch('https://graphql.anilist.co',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query,variables:{search:q}})});
      if(res.status===429)throw Error('Limite de consultas atingido. Tente novamente em um minuto.');
      if(!res.ok)throw Error('Busca indisponível no momento.');
      const data=await res.json();if(data.errors?.length)throw Error(data.errors[0].message||'Falha na busca.');
      const list=data.data?.Page?.characters||[];
      status.textContent=list.length?`${list.length} resultado(s). Revise a obra e a descrição antes de adicionar.`:'Nenhum personagem encontrado.';
      box.innerHTML=list.map((c,i)=>{const work=c.media?.nodes?.[0]?.title?.english||c.media?.nodes?.[0]?.title?.romaji||'';return `<div class="card"><div class="card-head"><h3>${esc(c.name?.full||'Sem nome')}</h3><button data-add-anime="${i}">Adicionar</button></div><div class="hint">${esc(work)}</div><p class="hint">${esc(plain(c.description).slice(0,340))}</p></div>`}).join('');
      box.querySelectorAll('[data-add-anime]').forEach(b=>b.onclick=()=>{const c=list[Number(b.dataset.addAnime)],work=c.media?.nodes?.[0]?.title?.english||c.media?.nodes?.[0]?.title?.romaji||'';window.DF.addCharacterFromSearch({name:c.name?.full||'',source:work,appearance:''});status.textContent='Personagem adicionado. Confira e personalize os detalhes.'});
    }catch(e){status.textContent=e.message+' Você ainda pode adicionar o personagem manualmente.'}
    finally{$('animeSearch').disabled=false}
  }
  $('animeSearch').addEventListener('click',search);
  $('animeQuery').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();search()}});
})();


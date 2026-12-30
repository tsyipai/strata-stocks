(() => {
  let data;
  async function unpack(){
    const raw=atob('__PHASE2_GZIP__');
    const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
    const reader=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Response(reader).json();
  }
  window.showPhase2=async function(root){
    const slot=document.createElement('div');
    root.replaceChildren(slot);
    slot.textContent='Loading 100 simulated portfolios…';
    try{
      const payload=await (data??=unpack());
      if(slot.isConnected)window.renderPhase2(slot,payload);
    }catch(err){
      slot.textContent='This study requires a modern browser with gzip support. CSV results are also in the project archive.';
      console.error(err);
    }
  };
})();

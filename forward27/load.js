(() => {
  const initial=__SNAPSHOT__;
  window.showForward27=async function(root){
    const container=document.createElement('div');
    root.replaceChildren(container);
    const live=/^https?:$/.test(location.protocol)&&!window.STRATA&&!window.OFFLINE_PAPER;
    async function refresh(){
      const response=await fetch('forward27.json',{cache:'no-store',signal:AbortSignal.timeout(15000)});
      if(!response.ok)throw Error('Snapshot unavailable');
      const data=await response.json();
      if(!Array.isArray(data.accounts)||data.accounts.length!==7||data.mandate!==initial.mandate)throw Error('Snapshot failed validation');
      if(!Number.isFinite(Date.parse(data.asOf))||Date.parse(data.asOf)<Date.parse(current.asOf))
        throw Error('Outdated response');
      current=data;
      return data;
    }
    let current=initial;
    function show(data){
      if(container.isConnected){
        current=data;
        window.renderForward27(container,current,live?refresh:null);
      }
    }
    async function update(){
      try{
        const prior=current;
        const data=await refresh();
        if(data.asOf!==prior.asOf||prior.failed)show(data);
      }catch(e){
        show({...current,failed:true,warnings:['Refresh failed. Showing the last saved snapshot.',...current.warnings]});
      }
    }
    show(initial);
    if(!live)return;
    await update();
    const timer=setInterval(()=>{
      if(!container.isConnected)clearInterval(timer);
      else if(!document.hidden)update();
    },60000);
  };
})();

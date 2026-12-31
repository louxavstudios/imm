(() => {
  const toggle=document.querySelector('#mute_sounds');
  const clips=['https://api.louxav.com/cdn/louxav/bucket/assets/100026.mp3',
               'https://api.louxav.com/cdn/louxav/bucket/assets/100027.mp3'].map(url=>{
    const clip=new Audio(url);
    clip.preload='auto';
    return clip;
  });
  let muted=true;
  function setMuted(value){
    muted=value;
    if(muted)for(const clip of clips)clip.pause();
    if(toggle){
      toggle.setAttribute('aria-checked',String(value));
      toggle.textContent=value?'On':'Off';
    }
  }
  async function preferences(value){
    if(toggle)toggle.disabled=true;
    const previous=muted;
    if(value!==undefined)setMuted(value);
    try{
      const reply=await window.invokeBridge(value===undefined?{action:'sounds'}:{action:'sounds',muted:value});
      const response=typeof reply==='string'?JSON.parse(reply):reply;
      if(response.error||typeof response.result!=='boolean')throw Error('Could not load sound preferences.');
      setMuted(response.result);
    }catch(error){
      setMuted(previous);
      if(toggle)toggle.title=error.message;
    }finally{if(toggle)toggle.disabled=false;}
  }
  if(toggle)toggle.onclick=()=>preferences(!muted);
  preferences();
  function play(index){
    if(muted)return;
    const clip=clips[index];
    try{clip.currentTime=0;clip.play().catch(()=>{});}catch{}
  }
  function clickable(node){
    const target=node?.closest?.('button,a[href],summary,select,label,input,[role=button],[role=switch],canvas');
    if(!target||target.matches(':disabled,[aria-disabled=true]'))return null;
    return target.closest('label')||target;
  }
  document.addEventListener('pointerover',event=>{
    const target=clickable(event.target);
    if(target&&target!==clickable(event.relatedTarget)&&event.pointerType!=='touch')play(0);
  },true);
  let forwarded_label=null;
  document.addEventListener('click',event=>{
    const target=clickable(event.target);
    if(!target||target===toggle||!event.isTrusted)return;
    if(target.matches('label')){
      if(event.target.matches('input')&&target===forwarded_label)return;
      forwarded_label=target;
      setTimeout(()=>{forwarded_label=null;},0);
    }
    play(1);
  },true);
})();

/**
 * Notification.js by Shawnyxx, Ecxo Interactive.
 * Adapted for EDK classic scripts and plain-text game item names.
 */
'use strict';
const EcxoNotification = class Notification {
  constructor(message='Notification', color='white', closeable=true, timeout=5000) {
    this.Message=message;
    this.Color=color;
    this.Closeable=closeable;
    this.Timeout=timeout;
    this.Initialize();
  }
  Initialize(){
    if(!this.Container('check'))this.Container('create');
    this.Notification(this.Message,this.Color,this.Closeable,this.Timeout);
  }
  Container(action){
    const container=document.getElementById('通知容器');
    if(action==='check')return container;
    if(action==='clean')return container?.remove();
    if(action!=='create')throw Error('Invalid container action');
    const node=document.createElement('div');
    node.id='通知容器';
    node.setAttribute('aria-live','polite');
    document.body.appendChild(node);
    return node;
  }
  Sound(url='https://cdn.ecxogames.ca/ecxogames/assets/libraries/sounds/notification.mp3'){
    const audio=new Audio(url);
    audio.volume=0.5;
    audio.preload='auto';
    audio.play().catch(()=>{});
  }
  Notification(message,color,closeable,timeout){
    const notice=document.createElement('div');
    notice.style.borderLeftColor=color;
    const label=document.createElement('span');
    label.textContent=message;
    notice.appendChild(label);
    if(closeable){
      const close=document.createElement('button');
      close.textContent='×';
      close.title='Dismiss notification';
      close.setAttribute('aria-label',close.title);
      close.onclick=()=>notice.remove();
      notice.appendChild(close);
    }
    this.Container('check').appendChild(notice);
    if(timeout>0)setTimeout(()=>notice.remove(),timeout);
    this.Sound();
  }
};

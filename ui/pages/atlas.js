'use strict';
// UE4 stores each visual minimap tile as BC1 with the north edge on the left.
function decodeTile(encoded) {
  const bytes=atob(encoded), size=Math.sqrt(bytes.length*2);
  if (![512,1024].includes(size)) throw Error('Invalid minimap tile.');
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=size;
  const context=canvas.getContext('2d'), image=context.createImageData(size,size);
  const pixels=new Uint32Array(image.data.buffer), colors=new Uint32Array(4);
  const rgb=(r,g,b)=>0xff000000|(b<<16)|(g<<8)|r;
  let offset=0;
  const word=()=>bytes.charCodeAt(offset++)|(bytes.charCodeAt(offset++)<<8);
  for(let y=0;y<size;y+=4) for(let x=0;x<size;x+=4) {
    const a=word(), b=word();
    const r=(a>>11)*255/31|0, g=((a>>5)&63)*255/63|0, blue=(a&31)*255/31|0;
    const u=(b>>11)*255/31|0, v=((b>>5)&63)*255/63|0, w=(b&31)*255/31|0;
    colors[0]=rgb(r,g,blue);colors[1]=rgb(u,v,w);
    colors[2]=a>b?rgb((2*r+u)/3,(2*g+v)/3,(2*blue+w)/3):rgb((r+u)/2,(g+v)/2,(blue+w)/2);
    colors[3]=a>b?rgb((r+2*u)/3,(g+2*v)/3,(blue+2*w)/3):0xff000000;
    for(let i=0;i<4;i++){
      let bits=bytes.charCodeAt(offset++);
      for(let j=0;j<4;j++,bits>>=2) pixels[(x+j)*size+size-1-y-i]=colors[bits&3];
    }
  }
  context.putImageData(image,0,0);
  return canvas;
}

function createAtlas(find,request) {
  const terrain=find('#terrain'), surface=find('#map_surface'), canvas=find('#world_map');
  const ctx=canvas.getContext('2d'), layers=find('#layers'), status=find('#map_status');
  const types={
    cave:['Cave entrances','#81532e','M1 17L4 9L7 7L10 2L13 7L15 6L19 17H13Q13 11 10 10Q7 11 7 17Z'],
    eden:['Eden Station','#61d6bc','M2 9L10 2L18 9H16V17H12V11H8V17H4V9Z'],
    boss:['Bosses','#a22043','M3 11V9A7 7 0 1 1 17 9V11Q17 13 14 13V17H12V15H11V17H9V15H8V17H6V13Q3 13 3 11ZM5 9H9V12H5ZM11 9H15V12H11Z'],
    den:['Great Hunt dens','#bf2926','M10 2L12 8H18L13 11L15 17L10 13L5 17L7 11L2 8H8Z'],
    zone:['Drop zones','#2477b9','M6 13V7Q6 3 10 1Q14 3 14 7V13L17 18L13 16L12 14H8L7 16L3 18ZM9 5V7H11V5Z'],
    drop:['Landing sites','#435369','M6 13V7Q6 3 10 1Q14 3 14 7V13L17 18L13 16L12 14H8L7 16L3 18ZM9 5V7H11V5Z','#b9bec2'],
    respawn:['Respawn locations','#35424a','M5 7H15L10 15Z','#b9bec2'],
    exotic:['Exotic deposits','#903fc8','M10 1L17 7L12 13L3 7ZM3 8.5L11 14L10 19L5 15ZM13 14L17 9L16 15L11.5 19Z'],
    ore:['Deep mining','#606873','M4 4H16V16H4Z'],
    uranium:['Uranium','#a0d158','M10 1L18 6V14L10 19L2 14V6ZM10 6L6 10L10 14L14 10Z'],
    oil:['Oil wells','#3e4143','M10 6Q1 17 10 17Q19 17 10 6ZM3 7H5V10H3ZM5 3H7V5H5ZM10 2H12V4H10ZM14 5H16V7H14ZM16 9H18V11H16Z'],
    geyser:['Enzyme geysers','#b35b06','M4 10A6 6 0 1 0 16 10A6 6 0 1 0 4 10Z'],
    crevasse:['Crevasses','#73351d','M5 7H15L10 15Z','#c3bcb6'],
    mission:['Missions','#8040a3','M5 2H7V3H16L13 7L16 11H7V18H5Z']
  };
  const shapes=Object.fromEntries(Object.entries(types).map(([key,v])=>[key,new Path2D(v[2])]));
  const pin=new Path2D('M0 0C-3 -6 -15 -15 -15 -25A15 15 0 1 1 15 -25C15 -15 3 -6 0 0Z');
  const enabled=new Set(['cave','boss','den','eden','zone','exotic']);
  let current=null, serial=0, grid=16, tiles=[], points=[], hits=[], picked=null;
  let zoom=1, cx=.5, cy=.5, width=0, height=0, drag=null, side=0, left=0, top=0;
  const cell=(x,y)=>String.fromCharCode(65+Math.min(grid-1,Math.floor(x*grid)))+(1+Math.min(grid-1,Math.floor(y*grid)));
  function draw() {
    const ratio=window.devicePixelRatio;
    width=canvas.clientWidth;height=canvas.clientHeight;
    if(!width||!height)return;
    canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);
    ctx.scale(ratio,ratio);
    side=Math.min(width,height)*zoom;
    cx=Math.max(.5/zoom,Math.min(1-.5/zoom,cx));
    cy=Math.max(.5/zoom,Math.min(1-.5/zoom,cy));
    left=width/2-cx*side;top=height/2-cy*side;
    for(const [tile,x,y,count] of tiles){
      const d=side/count;
      ctx.drawImage(tile,left+x*d,top+y*d,d+.4,d+.4);
    }
    if(find('#map_grid').getAttribute('aria-pressed')==='true') {
      ctx.strokeStyle='#ffffff40';ctx.lineWidth=.7;
      ctx.fillStyle='white';ctx.font='bold 11px Segoe UI';ctx.textAlign='center';
      ctx.shadowColor='black';ctx.shadowBlur=3;
      for(let i=0;i<=grid;i++) {
        const pos=i*side/grid, mid=pos+side/grid/2;
        ctx.beginPath();ctx.moveTo(left+pos,top);ctx.lineTo(left+pos,top+side);
        ctx.moveTo(left,top+pos);ctx.lineTo(left+side,top+pos);ctx.stroke();
        if(i<grid){
          ctx.fillText(String.fromCharCode(65+i),left+mid,Math.max(14,top+14));
          ctx.fillText(String(i+1),Math.max(10,left+10),top+mid+4);
        }
      }
      ctx.shadowBlur=0;
    }
    hits=[];
    for(const point of points) {
      const [key,x,y]=point, px=left+x*side,py=top+y*side;
      if(!enabled.has(key)||px< -18||py<0||px>width+18||py>height+45)continue;
      const scale=Math.min(1.05,.42+.065*zoom);
      hits.push([point,px,py-25*scale,scale]);
      ctx.save();ctx.translate(px,py);ctx.scale(scale,scale);
      ctx.fillStyle=types[key][1];ctx.fill(pin);
      ctx.lineWidth=(picked===point?2:1)/scale;
      ctx.strokeStyle=picked===point?'white':'#19120ebb';ctx.stroke(pin);
      ctx.translate(-10,-35);
      ctx.fillStyle=types[key][3]||'white';ctx.fill(shapes[key],'evenodd');ctx.restore();
    }
    find('#map_fit').textContent=Math.round(zoom*100)+'%';
  }
  function buttons(){
    layers.replaceChildren();
    for(const [key,[label,color,path,ink='white']] of Object.entries(types)){
      const total=points.filter(p=>p[0]===key).length;
      if(!total)continue;
      const button=document.createElement('button');
      button.setAttribute('aria-pressed',String(enabled.has(key)));
      button.title='Show or hide '+label.toLowerCase();
      button.innerHTML='<svg viewBox="0 0 28 28"><circle cx="14" cy="14" r="14" fill="'+color+'"/><path transform="translate(4 4)" fill="'+ink+'" fill-rule="evenodd" d="'+path+'"/></svg><span>'+label+'</span><small>'+total+'</small>';
      button.onclick=()=>{
        if(enabled.has(key))enabled.delete(key);else enabled.add(key);
        button.setAttribute('aria-pressed',String(enabled.has(key)));
        if(picked?.[0]===key)select(null);
        draw();
      };
      layers.append(button);
    }
  }
  function select(point){
    picked=point;
    find('#map_info').hidden=!point;
    if(point){
      const [key,x,y,z,title]=point;
      find('#map_info').textContent=cell(x,y)+' · '+types[key][0]+(title?' · '+title:'')+' · '+z+' m';
    }
  }
  function fit(){zoom=1;cx=cy=.5;draw();}
  function scaleAt(amount,x=width/2,y=height/2){
    const next=Math.max(1,Math.min(16,zoom*amount));
    cx+=(x-width/2)/side*(1-zoom/next);cy+=(y-height/2)/side*(1-zoom/next);
    zoom=next;draw();
  }
  canvas.onwheel=e=>{e.preventDefault();scaleAt(e.deltaY<0?1.25:.8,e.offsetX,e.offsetY);};
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId);drag=[e.offsetX,e.offsetY,cx,cy];
  };
  canvas.onpointermove=e=>{
    if(drag){
      cx=drag[2]+(drag[0]-e.offsetX)/side;cy=drag[3]+(drag[1]-e.offsetY)/side;draw();
    }
    const x=(e.offsetX-left)/side,y=(e.offsetY-top)/side;
    find('#grid_ref').textContent=x>=0&&x<=1&&y>=0&&y<=1?cell(x,y):'';
    const hit=nearest(e);
    canvas.title=hit?types[hit[0]][0]+' · '+cell(hit[1],hit[2])+' '+hit[4]:'Drag to pan · Scroll to zoom';
  };
  function nearest(e){
    let best=null,distance=Infinity;
    for(const [p,x,y,scale] of hits){
      const d=Math.hypot(e.offsetX-x,e.offsetY-y);
      const tail=(e.offsetY-y)/scale;
      const on_tip=tail>0&&tail<=26&&Math.abs(e.offsetX-x)<=scale*(26-tail)*.6+1;
      if((on_tip||d<=Math.max(10,16*scale))&&d<distance){best=p;distance=d;}
    }
    return best;
  }
  canvas.onpointerup=e=>{
    if(drag&&Math.hypot(e.offsetX-drag[0],e.offsetY-drag[1])<5){
      select(nearest(e));draw();
    }
    drag=null;
  };
  canvas.onpointercancel=()=>{drag=null;};
  find('#map_in').onclick=()=>scaleAt(1.5);
  find('#map_out').onclick=()=>scaleAt(1/1.5);
  find('#map_fit').onclick=fit;
  find('#map_grid').onclick=e=>{
    const b=e.currentTarget;b.setAttribute('aria-pressed',String(b.getAttribute('aria-pressed')!=='true'));draw();
  };
  find('#layers_all').onclick=()=>{for(const k in types)enabled.add(k);buttons();draw();};
  find('#layers_none').onclick=()=>{enabled.clear();select(null);buttons();draw();};
  find('#layers_toggle').onclick=()=>{surface.classList.toggle('collapsed');};
  new ResizeObserver(draw).observe(canvas);
  async function load(reload=false){
    if(find('#atlas').hidden)return;
    const key=terrain.value;
    if(!reload&&current===key)return;
    current=key;
    const ticket=++serial;
    tiles=[];points=[];select(null);buttons();fit();
    status.hidden=false;status.textContent='Reading local game maps…';
    try {
      let data;
      while(ticket===serial && !(data=await request('map_data',{terrain:key}))){
        await new Promise(resolve=>setTimeout(resolve,350));
      }
      if(ticket!==serial)return;
      const count=data.size;
      grid=count*2;
      for(let x=0;x<count;x++)for(let y=0;y<count;y++){
        const bytes=await request('map_tile',{terrain:key,x,y,token:data.token});
        if(ticket!==serial)return;
        tiles.push([decodeTile(bytes),x,count-1-y,count]);
        if(y===count-1){status.textContent='Loading terrain · '+Math.round(100*(x+1)/count)+'%';draw();}
      }
      points=data.points;
      status.hidden=!data.skipped;
      if(data.skipped)status.textContent='Some location data was unavailable.';
      buttons();draw();
    } catch(error){
      if(ticket===serial)status.textContent=error.message+' · Try Reload or Open PinDrop.';
    }
  }
  return load;
}

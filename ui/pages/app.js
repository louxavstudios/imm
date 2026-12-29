'use strict';
const find = selector => document.querySelector(selector);
const tabs = {catalog:'Browse Mods',local:'Library'};
const search = find('#search'), list = find('#items'), panel = find('aside');
let config, preview, view='details';
let data, active = 'catalog', selected, warnings = '';
function element(tag,text,parent) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
function notice(message='') {
  find('#notice').textContent = [message,warnings].filter(Boolean).join(' · ');
}
async function request(route,body={}) {
  const reply = await window.invokeBridge({action:route,...body});
  const response = typeof reply==='string' ? JSON.parse(reply) : reply;
  if (!response || response.error) throw Error(response?.error || 'EDK backend unavailable.');
  if (route!=='library') return response.result;
  const {extracted,database,history,details,packages,warnings} = response.result;
  return {...parseLibrary(extracted,database,history,key=>details[key]),packages,warnings};
}
function safely(action) {
  return async () => {
    try {await action();} catch(error) {notice(error.message);}
  };
}

const fallback='https://static.vecteezy.com/system/resources/thumbnails/004/141/669/small/no-photo-or-blank-image-icon-loading-images-or-missing-image-mark-image-not-available-or-image-coming-soon-sign-simple-nature-silhouette-in-frame-isolated-illustration-vector.jpg';
const menu=find('#menu');
function toggleMenu(open) {
  menu.hidden=!open;
  find('#help').setAttribute('aria-expanded',String(open));
}
find('#help').onclick=()=>toggleMenu(menu.hidden);
document.addEventListener('pointerdown',event=>{
  if (!event.target.closest('#menu,#help')) toggleMenu(false);
});
menu.addEventListener('click',event=>{
  if (event.target.closest('button') && !event.target.closest('#mirror')) toggleMenu(false);
});
function button(parent,label,callback,primary=false) {
  const control=element('button',label,parent);
  if (primary) control.className='primary';
  control.onclick=safely(callback);
  return control;
}
function group(parent=panel) {
  const row=element('div','',parent);
  row.className='actions';
  return row;
}
function githubUrl(address) {
  try {
    const url=new URL(address);
    if (url.protocol==='https:' && !url.username && !url.password &&
      ['github.com','raw.githubusercontent.com'].includes(url.host)) return url;
  } catch {}
}
function link(parent,label,address,primary=false) {
  const url=githubUrl(address);
  if (!url) return;
  const anchor=element('a',label+' ↗',parent);
  if (primary) anchor.className='primary';
  anchor.href=url.href;
  anchor.target='_blank';
  anchor.rel='noopener noreferrer';
}
function thumbnail(item,parent,lazy=false) {
  const img=element('img','',parent);
  img.alt='';
  img.loading=lazy?'lazy':'eager';
  img.decoding='async';
  const url=githubUrl(item.image);
  if (url?.hostname==='github.com') {
    url.hostname='raw.githubusercontent.com';
    url.pathname=url.pathname.replace(/^\/([^/]+\/[^/]+)\/(blob|tree|raw)\//,'/$1/');
  }
  const local=/^data:image\/(png|webp|jpeg);base64,/.test(item.image);
  const sources=[local?item.image:url?.href,'missing.jpg',fallback].filter(Boolean);
  img.onerror=()=>{
    if (sources.length) img.src=sources.shift();
    else {img.onerror=null;img.removeAttribute('src');}
  };
  img.src=sources.shift();
}
function meta(item) {
  return [item.author || 'Unknown author',item.version && 'v'+item.version].filter(Boolean).join('  ·  ');
}
function details() {
  view='details';
  panel.replaceChildren();
  panel.scrollTop=0;
  const item=selected;
  if (!item) {
    element('h2','No mods to show',panel);
    element('p',search.value?'Try another title or author.':'Refresh after adding mods in the original IMM.',panel);
    return;
  }
  const identity=element('div','',panel);
  identity.className='identity';
  thumbnail(item,identity);
  const heading=element('div','',identity);
  element('h2',item.name,heading);
  element('small',meta(item),heading);
  const row=group();
  if (item.key) button(row,'Open extracted files ↗',()=>request('folder',{key:item.key}),true);
  for (const [type,href] of Object.entries(item.downloads||{}))
    link(row,'Download '+type.toUpperCase(),href,!row.children.length);
  link(row,'Readme',item.readme);
  if (!item.key) button(row,'Open IMM to import ↗',openManager);
  element('h3','Description',panel);
  element('p',item.description || 'No description provided by the author.',panel);
  const info=element('dl','',panel);
  function field(label,value) {
    if (value===undefined || value===null || value==='') return;
    const pair=element('div','',info);
    element('dt',label,pair);
    element('dd',String(value),pair);
  }
  field('Author',item.author || 'Unknown');
  field('Version',item.version || 'Unspecified');
  field('Compatibility',item.compatibility || (item.week?'Week '+item.week:'Unspecified'));
  field('Library',item.missing?'Metadata missing':item.key?'Extracted':item.local_version!==undefined?'Extracted '+item.local_version:'Not extracted');
  field('Catalog version',item.catalog_version);
  field('Available formats',Object.keys(item.downloads||{}).join(', ').toUpperCase());
  for (const [label,date] of [['Published',item.createTime],['Updated',item.updateTime]])
    if (date && Number.isFinite(Date.parse(date))) field(label,new Date(date).toLocaleDateString(undefined,{dateStyle:'medium'}));
  field('Folder',item.key);
  if (item.files?.length) {
    const box=element('details','',panel);
    element('summary','Modified files ('+item.files.length+')',box);
    element('p',item.files.join('\n'),box);
  }
}
function render() {
  for (const tab of find('nav').children) tab.setAttribute('aria-pressed',tab.dataset.tab===active);
  find('#share').hidden=active!=='local';
  find('#title').textContent=tabs[active];
  if (!data) return;
  const term=search.value.toLowerCase().trim();
  const items=data[active].filter(item=>[item.name,item.author,item.description].join(' ').toLowerCase().includes(term));
  if (!items.includes(selected)) selected=items[0];
  find('#summary').textContent=items.length;
  list.replaceChildren();
  if (!items.length) element('p',term?'No matches.':'Your library is empty.',list);
  const rows=document.createDocumentFragment();
  for (const item of items) {
    const entry=element('button','',rows);
    entry.className='item';
    entry.setAttribute('aria-pressed',item===selected);
    thumbnail(item,entry,true);
    const info=element('span','',entry);
    element('b',item.name,info);
    element('small',meta(item),info);
    if (item.local_version!==undefined) element('em',item.local_version===item.version?'In library':'Version differs',entry);
    if (item.key && config?.mods.some(mod=>sameMod(mod,item))) element('em','Selected',entry);
    entry.onclick=()=>{
      list.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
      entry.setAttribute('aria-pressed','true');
      selected=item;
      details();
    };
  }
  list.append(rows);
  details();
}
function sameMod(a,b) {
  return a.name.toLowerCase()===b.name.toLowerCase() && (a.author||'').toLowerCase()===(b.author||'').toLowerCase();
}
function line(name,subtitle) {
  const row=element('div','',panel);
  row.className='line';
  const label=element('span',name,row);
  element('small',subtitle,label);
  return row;
}
function packages() {
  if (!data) return;
  panel.replaceChildren();
  panel.scrollTop=0;
  view='packages';
  element('h2','Game files',panel);
  element('p','A single PAK can contain several merged mods.',panel);
  const actions=group();
  button(actions,'Open mods folder ↗',()=>request('folder'));
  button(actions,'Back to details',details);
  for (const item of data.packages) {
    const row=line(item.name,(item.size/1048576).toFixed(2)+' MB · '+new Date(item.modified).toLocaleString());
    button(row,item.disabled?'Enable':'Disable',async()=>{
      const result=await request('toggle',{name:item.name});
      await refresh();
      packages();
      notice(result.message);
    });
  }
  if (!data.packages.length) element('p','No PAK files found.',panel);
}
function makeConfig(items,options=[]) {
  return {format:'louxav-imm/1',mods:items.map(({name,author='',version=''})=>({name,author,version})),options};
}
function transfer(mode) {
  return request('config',{mode,config:preview});
}
function selectable() {
  return data.local.filter(item=>item.key!=='IMM_Merged_Mod');
}
function sharing(reset=false) {
  if (!data) return;
  if (reset) preview=config?structuredClone(config):makeConfig(selectable());
  view='sharing';
  const top=reset?0:panel.scrollTop;
  panel.replaceChildren();
  element('h2','Mod configuration',panel);
  element('p','Share a list of mods in order. Applying it saves your selection here. Install and merge the actual files in original IMM.',panel);
  const imports=group();
  for (const [mode,label] of [['paste','Paste from clipboard'],['open','Import .txt']])
    button(imports,label,async()=>{
      const incoming=await transfer(mode);
      if (!incoming) return;
      preview=incoming;
      sharing();
      panel.scrollTop=0;
      notice('Previewing imported configuration. Apply to save it.');
    });
  const exports=group();
  button(exports,'Copy to clipboard',async()=>{await transfer('copy');notice('Configuration copied.');});
  button(exports,'Export .txt',async()=>{if (await transfer('save')) notice('Configuration exported.');});
  const options=group();
  button(options,'All mods',()=>{preview=makeConfig(selectable());sharing();});
  button(options,'Clear',()=>{preview=makeConfig([]);sharing();});
  if (data.merged.length) button(options,'Use last merge',()=>{
    const options=data.merged.filter(mod=>mod.name.startsWith('MergeOption-')).map(mod=>mod.name);
    preview=makeConfig(data.merged.filter(mod=>!options.includes(mod.name)),options);
    sharing();
  });
  const matched=preview.mods.map(mod=>data.local.find(item=>sameMod(mod,item)));
  const missing=matched.filter(item=>!item).length;
  element('h3',preview.mods.length+' selected · '+missing+' missing',panel);
  const actions=group();
  button(actions,'Apply selection',async()=>{
    config=await transfer('apply');
    render();
    sharing(true);
    notice('Selection saved. '+missing+' missing from this library.');
  },true).disabled=!preview.mods.length;
  button(actions,'Back to details',details);
  preview.mods.forEach((mod,index)=>{
    const item=matched[index];
    const status=!item?'Missing':item.missing?'Metadata missing':mod.version && mod.version!==item.version?
      'Local version '+(item.version||'unknown'):'In library';
    const row=line((index+1)+'. '+mod.name,meta(mod)+' · '+status);
    if (!item || status.startsWith('Local version')) {
      const match=data.catalog.find(other=>sameMod(other,mod));
      if (match?.url) link(row,'EXMODZ',match.url);
      else if (match?.downloads) {
        const first=Object.entries(match.downloads)[0];
        if (first) link(row,first[0].toUpperCase(),first[1]);
      }
    }
    if (index) button(row,'↑',()=>{
      preview.mods.splice(index-1,0,preview.mods.splice(index,1)[0]);
      sharing();
    }).title='Move up';
    button(row,'Remove',()=>{preview.mods.splice(index,1);sharing();});
  });
  if (preview.options.length) {
    element('h3','Merge options',panel);
    element('p',preview.options.join('\n'),panel);
  }
  const overlaps=sharedFiles(matched.filter(Boolean));
  if (overlaps.length) element('p','Shared files\n'+overlaps.map(x=>x.file).join('\n'),panel);
  const remaining=selectable().filter(item=>!preview.mods.some(mod=>sameMod(mod,item)));
  if (remaining.length) element('h3','Other library mods',panel);
  for (const item of remaining) button(line(item.name,meta(item)),'Add',()=>{
    preview.mods.push(makeConfig([item]).mods[0]);
    sharing();
  });
  panel.scrollTop=top;
}
async function refresh() {
  const next=await request('library');
  data=next;
  warnings=data.warnings.join(' · ');
  config=null;
  try {config=await request('config',{mode:'load'});}
  catch(error) {warnings=[warnings,error.message].filter(Boolean).join(' · ');}
  selected=data[active].find(item=>item.name===selected?.name && item.author===selected?.author);
  render();
  notice();
}
async function openManager() {await request('manager');notice('Refresh after making changes in IMM.');}
const icons={catalog:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  local:'M4 4v16 M9 4v16 M14 5l5 15 M3 20h18'};
for (const [key,label] of Object.entries(tabs)) {
  const tab=element('button','',find('nav'));
  tab.dataset.tab=key;
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 24 24');
  const path=document.createElementNS(svg.namespaceURI,'path');
  path.setAttribute('d',icons[key]);
  svg.append(path);
  tab.append(svg,label);
  tab.onclick=()=>{active=key;selected=null;search.value='';list.scrollTop=0;render();};
}
find('#packages').onclick=packages;
find('#share').onclick=()=>sharing(true);
search.oninput=()=>{active='catalog';list.scrollTop=0;render();};
document.onkeydown=event=>{
  if (event.key==='Escape') toggleMenu(false);
  if (event.key==='/' && document.activeElement!==search) {event.preventDefault();search.focus();}
};
render();
find('#choose').onclick=safely(async()=>{
  if (await request('choose')) {
    config=null;preview=null;
    data=null;
    list.replaceChildren();
    panel.replaceChildren();
    await refresh();
    find('#version').textContent='Original IMM '+(await request('version')).installed;
  }
});
find('#refresh').onclick=safely(async()=>{
  const previous=view;
  await refresh();
  if (previous==='sharing') sharing();
  if (previous==='packages') packages();
});
find('#manager').onclick=safely(openManager);
find('#game').onclick=safely(()=>request('game'));
find('#updates').onclick=safely(async()=>{
  notice('Checking the IMM update feed…');
  const result=await request('updates');
  find('#version').textContent='Original IMM '+result.installed;
  notice(result.installed===result.latest?'IMM is up to date.':
    'Installed '+result.installed+' · Official feed '+result.latest+' · Open original IMM to run its updater.');
});
safely(async()=>{
  await refresh();
  find('#version').textContent='Original IMM '+(await request('version')).installed;
})();

const titlebar = find('#titlebar');
titlebar.onmousedown = event => {
  if (event.button===0 && !event.target.closest('button,label,nav')) window.dragWindow();
};
titlebar.ondblclick = event => {
  if (!event.target.closest('button,label,nav')) window.windowMaximize();
};
find('#minimize').onclick=()=>window.windowMinimize();
find('#maximize').onclick=()=>window.windowMaximize();
find('#close').onclick=()=>window.windowClose();
function syncWindowIcon() {
  const maximized = window.outerWidth >= screen.availWidth && window.outerHeight >= screen.availHeight;
  find('#maximize').textContent = maximized ? '\uE923' : '\uE922';
}
window.addEventListener('resize',syncWindowIcon);
syncWindowIcon();

const update_status = find('#update_status');
let checking = false;
async function checkMirror(manual) {
  if (checking) return;
  checking = true;
  find('#mirror').disabled=true;
  update_status.textContent = manual ? 'Checking Louxav releases…' : '';
  try {
    let operation='check';
    while (true) {
      const result = await request('mirror',{operation});
      if (result.status==='available') {
        operation='install';
        continue;
      }
      if (result.status==='ready') {
        operation='launch';
        continue;
      }
      if (result.status==='launched') {
        window.windowClose();
        return;
      }
      if (result.status==='error') throw Error(result.error);
      if (result.status==='current' || result.status==='deferred') {
        update_status.textContent = result.status==='deferred' ? 'Update postponed until the next check.' :
          manual ? 'Louxav IMM is up to date.' : '';
        return;
      }
      if (result.status==='downloading') update_status.textContent='Downloading and verifying the Louxav installer…';
      await new Promise(resolve=>setTimeout(resolve,650));
      operation='status';
    }
  } catch (error) {
    update_status.textContent=error.message+' ';
    const anchor=element('a','View releases ↗',update_status);
    anchor.href='https://github.com/louxavstudios/imm/releases/latest';
    anchor.target='_blank';
    anchor.rel='noopener noreferrer';
  } finally {
    checking=false;
    find('#mirror').disabled=false;
  }
}
find('#mirror').onclick=()=>checkMirror(true);
checkMirror(false);

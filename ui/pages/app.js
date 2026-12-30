'use strict';
const find = selector => document.querySelector(selector);
const tabs = {catalog:'Browse Mods',local:'Library'};
const search = find('#search'), list = find('#items'), panel = find('aside');
let config, preview, view='details';
let data, active = 'catalog', selected, warnings = '';
let filters_open=false;
const filter_values=Object.fromEntries(Object.keys(catalog_fields).map(key=>[key,new Set()]));
let latest_only=true;
function element(tag,text,parent) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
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
    try {await action();} catch(error) {await report(error.message,true);}
  };
}

const fallback='https://static.vecteezy.com/system/resources/thumbnails/004/141/669/small/no-photo-or-blank-image-icon-loading-images-or-missing-image-mark-image-not-available-or-image-coming-soon-sign-simple-nature-silhouette-in-frame-isolated-illustration-vector.jpg';
const menu=find('#menu');
function toggleMenu(open) {
  if (open) toggleFilters(false);
  menu.hidden=!open;
  find('#help').setAttribute('aria-expanded',String(open));
}
find('#help').onclick=()=>toggleMenu(menu.hidden);
document.addEventListener('pointerdown',event=>{
  if (!event.target.closest('#menu,#help')) toggleMenu(false);
  if (!event.target.closest('#filters,#filter_toggle')) toggleFilters(false);
});
menu.addEventListener('click',event=>{
  if (event.target.closest('button')) toggleMenu(false);
});
function button(parent,label,callback,primary=false) {
  const control=element('button',label.replace(/ ↗$/, ''),parent);
  if (label.endsWith(' ↗')) control.append(icon('external'));
  if (label==='↑') {
    control.setAttribute('aria-label','Move up');
    control.replaceChildren(icon('up'));
  }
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
  const anchor=element('a',label,parent);
  anchor.append(icon('external'));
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
  function nextImage() {
    if (!sources.length) {img.onerror=null;img.removeAttribute('src');return;}
    const source=sources.shift();
    img.classList.toggle('placeholder',source==='missing.jpg'||source===fallback);
    img.src=source;
  }
  img.onerror=nextImage;
  nextImage();
}
function meta(item) {
  if (item.package) return (item.package.disabled?'Disabled':'Installed')+' · PAK';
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
  if (item.package) {
    button(row,item.package.disabled?'Enable':'Disable',async()=>{
      const result=await request('toggle',{name:item.package.name});
      await refresh();
      await report(result.message);
    });
    button(row,'Remove from game',()=>removePackage(item.package));
    button(row,'Open mods folder ↗',()=>request('folder'));
    element('p',item.description || 'Standalone game package.',panel);
    element('p',item.package.name+' · '+(item.package.size/1048576).toFixed(2)+' MB',panel);
    return;
  }
  if (item.key) button(row,'Open extracted files ↗',()=>request('folder',{key:item.key}),true);
  for (const [type,href] of Object.entries(item.downloads||{})) {
    const caption=type==='pak'?'Install PAK':'Download '+type.toUpperCase();
    const control=button(row,caption,async()=>{
      control.disabled=true;
      control.textContent='Downloading…';
      try {await downloadMod(type,href);}
      finally {control.disabled=false;control.textContent=caption;}
    },!row.children.length);
  }
  if (item.localReadme || githubUrl(item.readme)) button(row,'Readme',()=>openReadme(item));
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
function packageItems() {
  return data.packages.map(file=>{
    const name=file.name.replace(/\.disabled$/i,'');
    const match=data.catalog.find(mod=>{
      try {return decodeURIComponent(new URL(mod.downloads.pak).pathname.split('/').pop()).toLowerCase()===name.toLowerCase();}
      catch {return false;}
    });
    return {...match,name:match?.name||name,package:file,
      description:name.toLowerCase().startsWith('imm_merged_mod')?
        'Merged game package. Use original IMM to remove individual merged mods.':match?.description||'Installed game package.'};
  });
}
function displayedItems() {
  return active==='local'?[...packageItems(),...data.local]:data.catalog;
}
let downloading=false;
async function downloadMod(kind,url) {
  if (downloading) return report('A mod download is already running.');
  downloading=true;
  try {
    const id=await request('download',{kind,url});
    if (!id) return;
    while (true) {
      const result=await request('download_status',{id});
      if (result) {
        await refresh();
        await report(result.installed?'Installed '+result.name+'.':'Downloaded '+result.name+' to:\n'+result.path+'\n\nImport this file using original IMM.');
        return;
      }
      await new Promise(resolve=>setTimeout(resolve,300));
    }
  } finally {downloading=false;}
}
async function removePackage(item) {
  const path=await request('remove_package',{name:item.name});
  if (!path) return;
  await refresh();
  await report('Removed '+item.name+' from the game. Recovery copy:\n'+path);
}
function render() {
  for (const tab of find('nav').children) tab.setAttribute('aria-pressed',tab.dataset.tab===active);
  find('#share').hidden=active!=='local';
  find('#title').textContent=tabs[active];
  find('#filter_toggle').hidden=active!=='catalog';
  if (active!=='catalog') toggleFilters(false);
  if (!data) return;
  const term=search.value.toLowerCase().trim();
  let items=displayedItems().filter(item=>[item.name,item.author,item.description].join(' ').toLowerCase().includes(term));
  if (active==='catalog') items=filterCatalog(items,readFilters());
  if (!items.includes(selected)) selected=items.find(item=>item.package&&item.package.name===selected?.package?.name)||items[0];
  find('#summary').textContent=items.length;
  positionFilters();
  list.replaceChildren();
  if (!items.length) element('p',active==='catalog'?'No matching mods.':term?'No matches.':'Your library is empty.',list);
  const rows=document.createDocumentFragment();
  for (const item of items) {
    const entry=element('button','',rows);
    entry.className='item';
    entry.setAttribute('aria-pressed',item===selected);
    thumbnail(item,entry,true);
    const info=element('span','',entry);
    element('b',item.name,info);
    element('small',meta(item),info);
    if (item.local_version!==undefined && !item.package) element('em',item.local_version===item.version?'In library':'Version differs',entry);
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
    button(row,'Remove',()=>removePackage(item));
    button(row,item.disabled?'Enable':'Disable',async()=>{
      const result=await request('toggle',{name:item.name});
      await refresh();
      packages();
      await report(result.message);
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
      await report('Configuration imported. Review missing mods and versions, then apply to save the selection.');
    });
  const exports=group();
  button(exports,'Copy to clipboard',async()=>{await transfer('copy');await report('Configuration copied to the clipboard.');});
  button(exports,'Export .txt',async()=>{if (await transfer('save')) await report('Configuration exported.');});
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
    await report('Selection saved. '+missing+' missing from this library.');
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
async function refresh(manual=false) {
  const previous_warnings=warnings;
  const next=await request('library');
  data=next;
  warnings=data.warnings.join(' · ');
  config=null;
  try {config=await request('config',{mode:'load'});}
  catch(error) {warnings=[warnings,error.message].filter(Boolean).join(' · ');}
  populateFilters();
  selected=displayedItems().find(item=>selected?.package?item.package?.name===selected.package.name:!item.package&&item.name===selected?.name&&item.author===selected?.author);
  render();
  if (warnings && (manual || warnings!==previous_warnings)) await report(warnings,true);
}
const filter_menu=find('#filters'), filter_toggle=find('#filter_toggle');
const labels={author:'Author',version:'Version',compatibility:'Compatibility',format:'Available Format'};
const category_views={};

function positionFilters() {
  if (!filters_open) return;
  const box=filter_toggle.getBoundingClientRect();
  const top=box.bottom+6;
  filter_menu.style.top=top+'px';
  filter_menu.style.maxHeight=Math.max(0,innerHeight-top-8)+'px';
  filter_menu.style.left=Math.max(8,Math.min(box.right-filter_menu.offsetWidth,innerWidth-filter_menu.offsetWidth-8))+'px';
}
function toggleFilters(open) {
  filters_open=open;
  filter_menu.hidden=!open;
  filter_toggle.setAttribute('aria-expanded',String(open));
  if (open) {toggleMenu(false);positionFilters();}
}
filter_toggle.onclick=()=>toggleFilters(!filters_open);
window.addEventListener('resize',positionFilters);

function readFilters() {
  return Object.fromEntries(Object.entries(filter_values).map(([key,values])=>[key,[...values]]));
}
function updateCategories() {
  let active_count=0;
  for (const key of Object.keys(labels)) {
    const state=category_views[key], values=filter_values[key];
    active_count+=values.size;
    state.status.textContent=values.size?values.size+' selected':'';
    state.clear.disabled=!values.size;
    for (const checkbox of state.list.querySelectorAll('input')) checkbox.checked=values.has(checkbox.value);
  }
  filter_toggle.classList.toggle('has_filters',active_count>0);
  filter_toggle.title=active_count?'Sort and filter mods ('+active_count+' active)':'Sort and filter mods';
}
function filtersChanged() {
  updateCategories();
  list.scrollTop=0;
  render();
}
function searchOptions(key,open) {
  const state=category_views[key];
  state.summary.classList.toggle('searching',open);
  state.input.hidden=!open;
  state.search.replaceChildren(icon(open?'close':'search'));
  state.search.setAttribute('aria-label',(open?'Close ':'Search ')+labels[key]+' options');
  state.search.title=state.search.getAttribute('aria-label');
  if (open) {state.category.open=true;state.input.focus();}
  else {state.input.value='';state.input.oninput();}
}
function buildCategories() {
  for (const [key,label] of Object.entries(labels)) {
    const category=element('details','',find('#filter_categories'));
    category.className='filter_category';
    category.id='category_'+key;
    const summary=element('summary','',category);
    element('span',label,summary).className='category_label';
    const status=element('span','',summary);
    status.className='category_status';
    const input=element('input','',summary);
    input.type='search';input.hidden=true;input.className='category_search';
    input.setAttribute('aria-label','Filter '+label+' options');
    input.placeholder='Find '+label.toLowerCase()+'...';
    const search=element('button','',summary);
    search.className='category_search_toggle';search.type='button';
    const content=element('div','',category);
    content.className='filter_content';
    const tools=element('div','',content);
    tools.className='filter_tools';
    const clear=element('button','Clear selection',tools);
    clear.onclick=()=>{
      if (key==='compatibility') latest_only=false;
      filter_values[key].clear();filtersChanged();
    };
    const options=element('div','',content);
    options.id='filter_'+key;options.className='filter_list';
    input.oninput=()=>{
      const term=input.value.trim().toLowerCase();
      for (const row of options.children) row.hidden=!row.textContent.toLowerCase().includes(term);
    };
    category_views[key]={category,summary,status,clear,input,search,list:options};
    searchOptions(key,false);
    search.onclick=event=>{event.preventDefault();event.stopPropagation();searchOptions(key,input.hidden);};
    input.onclick=event=>event.stopPropagation();
    input.onkeydown=event=>{
      event.stopPropagation();
      if (event.key==='Escape') {event.preventDefault();searchOptions(key,false);search.focus();}
    };
    category.addEventListener('toggle',()=>{if (!category.open) searchOptions(key,false);});
  }
}
function useLatestCompatibility() {
  const latest=data&&latestCompatibility(data.catalog);
  filter_values.compatibility=new Set(latest?[latest]:[]);
}
function populateFilters() {
  if (latest_only) useLatestCompatibility();
  for (const key of Object.keys(labels)) {
    const state=category_views[key], values=choices(data.catalog,key);
    const previous=new Set([...filter_values[key]].map(value=>value.toLowerCase()));
    filter_values[key]=new Set(values.filter(value=>previous.has(value.toLowerCase())));
    state.list.replaceChildren();
    for (const value of values) {
      const row=element('label','',state.list), checkbox=element('input','',row);
      checkbox.type='checkbox';checkbox.value=value;row.append(value);
      checkbox.onchange=()=>{
        if (key==='compatibility') latest_only=false;
        if (checkbox.checked) filter_values[key].add(value);
        else filter_values[key].delete(value);
        filtersChanged();
      };
    }
    if (!values.length) element('small','No options available',state.list);
    state.input.oninput();
  }
  updateCategories();
}
find('#reset_filters').onclick=()=>{
  latest_only=true;
  for (const key of Object.keys(labels)) {filter_values[key].clear();searchOptions(key,false);}
  useLatestCompatibility();filtersChanged();
};
buildCategories();
updateCategories();
let reader_open=false;
async function openReadme(item) {
  if (reader_open) return;
  reader_open=true;
  let id;
  try {
    id=await request('readme',{key:item.key,url:item.readme,name:item.name});
    const result=await window.openModal('readme');
    if (result?.error) throw Error(result.error);
  } finally {
    try {if (id) await request('readme_end',{id});}
    finally {reader_open=false;}
  }
}
async function openManager() {await request('manager');await report('Original IMM opened. Refresh the library after making changes.');}
for (const [key,label] of Object.entries(tabs)) {
  const tab=element('button','',find('nav'));
  tab.dataset.tab=key;
  tab.append(icon(key),label);
  tab.onclick=()=>{active=key;selected=null;search.value='';list.scrollTop=0;render();};
}
find('#packages').onclick=packages;
find('#share').onclick=()=>sharing(true);
search.oninput=()=>{active='catalog';list.scrollTop=0;render();};
document.onkeydown=event=>{
  if (event.key==='Escape') {
    if (filters_open) {toggleFilters(false);filter_toggle.focus();}
    else if (!menu.hidden) {toggleMenu(false);find('#help').focus();}
  }
  if (event.key==='/' && !filters_open && document.activeElement!==search) {event.preventDefault();search.focus();}
};
render();
find('#choose').onclick=safely(async()=>{
  if (await request('choose')) {
    config=null;preview=null;
    data=null;
    latest_only=true;
    list.replaceChildren();
    panel.replaceChildren();
    await refresh();
  }
});
find('#refresh').onclick=safely(async()=>{
  const previous=view;
  await refresh(true);
  if (previous==='sharing') sharing();
  if (previous==='packages') packages();
});
find('#manager').onclick=safely(openManager);
find('#game').onclick=safely(()=>request('game'));
function report(text,error=false) {
  return request('report',{text,error});
}
function bindCheck(selector,route,format) {
  const control=find(selector);
  control.onclick=safely(async()=>{
    control.disabled=true;
    try {
      const result=await request(route);
      await report(format(result));
    } catch (error) {
      await report('Check failed.\n\n'+error.message,true);
    } finally {control.disabled=false;}
  });
}
bindCheck('#version','version',result=>'Original IMM\nInstalled version '+result.installed);
bindCheck('#updates','updates',result=>result.installed===result.latest
  ? 'Original IMM '+result.installed+' is up to date.'
  : 'Original IMM\nInstalled version '+result.installed+'\nOfficial release '+result.latest+
    '\n\nOpen original IMM to run its updater.');
safely(refresh)();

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
  find('#maximize').replaceChildren(icon(maximized?'restore':'maximize'));
}
window.addEventListener('resize',syncWindowIcon);
syncWindowIcon();

let checking = false;
async function checkMirror(manual) {
  if (checking) return;
  checking = true;
  find('#mirror').disabled=true;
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
        if (manual && result.status==='current') await report('Louxav IMM 0.0.9 is up to date.');
        return;
      }
      await new Promise(resolve=>setTimeout(resolve,650));
      operation='status';
    }
  } catch (error) {
    if (manual) await report('Louxav update failed.\n\n'+error.message,true);
  } finally {
    checking=false;
    find('#mirror').disabled=false;
  }
}
find('#mirror').onclick=safely(()=>checkMirror(true));
checkMirror(false);

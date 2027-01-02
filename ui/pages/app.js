'use strict';
const find = selector => document.querySelector(selector);
const tabs = {catalog:'Browse Mods',installed:'Installed Mods',local:'Library',map:'Map',cheats:'Cheats'};
const search = find('#search'), list = find('#items'), panel = find('aside');
let view='details';
let data, active = 'catalog', selected, warnings = '';
let filters_open=false, favourites_only=false;
function showFavourites(on) {
  favourites_only=on;
  find('#favourites').setAttribute('aria-pressed',String(on));
  find('#favourites').title=on?'Show the full catalog with your filters':'Show favourites across all compatibility weeks';
  list.scrollTop=0;
}
find('#favourites').onclick=()=>{showFavourites(!favourites_only);render();};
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
  const {extracted,database,history,details,packages,warnings,favourites=[]} = response.result;
  return {...parseLibrary(extracted,database,history,key=>details[key]),packages,warnings,favourites:new Set(favourites)};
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
  control.title=({
    'Add to library':'Add the mod to your library for later use',
    'Install to game':"Directly install the mod to your game's mods folder",
    'Remove from library':'Remove the saved copy and keep any installed package',
    'Remove from game':'Move the installed package to recovery and keep your library copy',
    'Readme':'Read the mod instructions here',
    'Disable':'Keep this package in the mods folder but prevent it from loading',
    'Enable':'Load this package the next time you start Icarus'
  })[label]||label.replace(/ ↗$/,'');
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
    element('p',search.value?'Try another title or author.':active==='installed'?'Install a mod from Browse Mods or Library.':'Find a mod in Browse Mods.',panel);
    return;
  }
  const identity=element('div','',panel);
  identity.className='identity';
  thumbnail(item,identity);
  const heading=element('div','',identity);
  element('h2',item.name,heading);
  element('small',meta(item),heading);
  const row=group();
  const plan=updatePlan(item,data);
  function extraActions(){
    if(plan){
      const update=button(row,'Update',()=>modAction('update_mod',plan.mod,plan));
      update.title='Update '+[plan.key&&'library',plan.installed&&'game'].filter(Boolean).join(' and ')+' to v'+plan.mod.version;
      update.classList.add('mod_update');
    }
    if(item.localReadme||githubUrl(item.readme))button(row,'Readme',()=>openReadme(item));
  }
  if (item.package) {
    button(row,item.package.disabled?'Enable':'Disable',async()=>{
      const result=await request('toggle',{name:item.package.name});
      await refresh();
      await report(result.message);
    });
    button(row,'Remove from game',()=>removePackage(item.package));
    button(row,'Open mods folder ↗',()=>request('folder'));
    extraActions();
    if(item.package.version)element('small','Installed v'+item.package.version,panel);
    element('p',item.description || 'Standalone game package.',panel);
    element('p',item.package.name+' · '+(item.package.size/1048576).toFixed(2)+' MB',panel);
    return;
  }
  const saved=Boolean(item.key);
  const available=saved||(!wrongCatalogFile(item)&&Object.keys(item.downloads||{}).length>0);
  button(row,saved?'Remove from library':'Add to library',()=>modAction(saved?'remove_saved':'save_mod',item)).disabled=!available;
  if (item.installed) button(row,'Remove from game',()=>removePackage(item.installed),true);
  else button(row,'Install to game',()=>modAction(saved?'install_saved':'install_mod',item),true).disabled=!available;
  if (!saved && wrongCatalogFile(item)) element('p','This catalog entry links to More Drop Ship Slots. Downloads are disabled until the catalog is corrected.',panel);
  extraActions();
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
function displayedItems() {
  return active==='installed'?data.installed:active==='local'?data.local.filter(item=>item.key!=='IMM_Merged_Mod'):data.catalog;
}
let busy=false;
function updateBatchButtons() {
  const install=find('#install_all'), uninstall=find('#uninstall_all');
  install.hidden=active!=='local';
  uninstall.hidden=active!=='installed';
  install.disabled=busy||!data?.local.some(item=>item.key!=='IMM_Merged_Mod'&&!item.installed);
  uninstall.disabled=busy||!data?.packages.length;
}
find('#install_all').onclick=safely(()=>modAction('install_all'));
find('#uninstall_all').onclick=safely(()=>modAction('uninstall_all'));
async function modAction(action,item={},plan) {
  if (busy) return report('Another mod operation is in progress.');
  const order=action==='save_mod'||(plan?.key&&!plan.installed)?['exmodz','exmod','pak','zip']:['pak','exmodz','exmod','zip'];
  const kind=order.find(type=>item.downloads?.[type]);
  busy=true;
  updateBatchButtons();
  const entries=action==='install_all'?data.local.filter(mod=>mod.key!=='IMM_Merged_Mod'&&!mod.installed)
    .map(mod=>({key:mod.key,origin:mod.catalog_item?{id:modId(mod.catalog_item),version:mod.version}:null})):undefined;
  const buttons=[...panel.querySelectorAll('.actions button:not(:disabled)')];
  try {
    const mod=item.catalog_item||item;
    const origin={id:modId(mod),version:item.version};
    const file=plan?.installed;
    const id=await request(action,{entries,key:plan?.key||item.key,kind,url:item.downloads?.[kind],origin,
      version:item.version,package:file?.name,size:file?.size,modified:file?.modified});
    if (!id) return;
    buttons.forEach(control=>control.disabled=true);
    while (true) {
      const result=await request('download_status',{id});
      if (result) {
        await refresh();
        await report(result);
        return;
      }
      await new Promise(resolve=>setTimeout(resolve,250));
    }
  } finally {busy=false;updateBatchButtons();buttons.forEach(control=>control.disabled=false);}
}
async function removePackage(item) {
  if (busy) return report('Another mod operation is in progress.');
  const path=await request('remove_package',{name:item.name});
  if (!path) return;
  await refresh();
  await report('Removed '+item.name+' from the game. Recovery copy:\n'+path);
}
function render() {
  for (const tab of tab_buttons) tab.setAttribute('aria-pressed',tab.dataset.tab===active);
  positionTabs();
  updateBatchButtons();
  find('#share').hidden=active!=='local';
  if (active!=='local') toggleZip(false);
  find('#title').textContent=tabs[active];
  find('#filter_toggle').hidden=active!=='catalog';
  find('#favourites').hidden=active!=='catalog';
  if (active!=='catalog') toggleFilters(false);
  if(active!=='cheats')closeWalletMenu();
  find('main > section').hidden=active==='map'||active==='cheats';
  find('#atlas').hidden=active!=='map';
  find('#trainer').hidden=active!=='cheats';
  if(active!=='cheats'&&cheat_settings.open)cheat_settings.close();
  if (active==='map') {layoutMap();return;}
  if (active==='cheats') {syncCheats();if(!wallet_loaded&&!saving)loadWallet();return;}
  if (!data) return;
  const term=search.value.toLowerCase().trim();
  let items=displayedItems().filter(item=>[item.name,item.author,item.description].join(' ').toLowerCase().includes(term));
  if (active==='catalog') items=favourites_only?items.filter(item=>data.favourites.has(modId(item))):filterCatalog(items,readFilters());
  if (!items.includes(selected)) selected=items.find(item=>item.package&&item.package.name===selected?.package?.name)||items[0];
  find('#summary').textContent=items.length;
  positionFilters();
  list.replaceChildren();
  if (!items.length) element('p',active==='catalog'?'No matching mods.':term?'No matches.':active==='installed'?'No installed mods.':'Your library is empty.',list);
  const rows=document.createDocumentFragment();
  for (const item of items) {
    const wrap=active==='catalog'?element('div','',rows):rows;
    if (wrap!==rows) wrap.className='catalog_row';
    const entry=element('button','',wrap);
    entry.title='View '+item.name;
    entry.className='item';
    entry.setAttribute('aria-pressed',item===selected);
    thumbnail(item,entry,true);
    const info=element('span','',entry);
    element('b',item.name,info);
    const plan=updatePlan(item,data);
    element('small',meta(item)+(plan?' · Update to v'+plan.mod.version:''),info);
    if (item.local_version!==undefined && !item.package) element('em',item.local_version===item.version?'In library':'Version differs',entry);

    if (active==='catalog') {
      const star=element('button','',wrap);
      star.className='star';
      star.append(icon('star'));
      const id=modId(item);
      const mark=()=>{
        const on=data.favourites.has(id);
        star.setAttribute('aria-pressed',String(on));
        star.title=on?'Remove from favourites':'Add to favourites';
        star.setAttribute('aria-label',star.title+' · '+item.name);
      };
      mark();
      star.onclick=safely(async()=>{
        const on=!data.favourites.has(id);
        await request('favourite',{id,on});
        if (on) data.favourites.add(id); else data.favourites.delete(id);
        mark();
        if (favourites_only) render();
      });
    }
    entry.onclick=()=>{
      list.querySelector('.item[aria-pressed=true]')?.setAttribute('aria-pressed','false');
      entry.setAttribute('aria-pressed','true');
      selected=item;
      details();
    };
  }
  list.append(rows);
  details();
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
async function refresh(manual=false) {
  const previous_warnings=warnings;
  const next=await request('library');
  data=next;
  data.installed=matchPackages(data);
  syncGame();
  warnings=data.warnings.join(' · ');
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
filter_toggle.onclick=()=>{if(favourites_only){showFavourites(false);render();}toggleFilters(!filters_open);};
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
function buildCategories() {
  for (const [key,label] of Object.entries(labels)) {
    const category=element('details','',find('#filter_categories'));
    category.className='filter_category';
    category.id='category_'+key;
    const summary=element('summary','',category);
    element('span',label,summary).className='category_label';
    const status=element('span','',summary);
    status.className='category_status';
    const content=element('div','',category);
    content.className='filter_content';
    const tools=element('div','',content);
    tools.className='filter_tools';
    const clear=element('button','Clear selection',tools);
    clear.title='Clear selected '+label.toLowerCase()+' filters';
    clear.onclick=()=>{
      if (key==='compatibility') latest_only=false;
      filter_values[key].clear();filtersChanged();
    };
    const options=element('div','',content);
    options.id='filter_'+key;options.className='filter_list';
    category_views[key]={category,summary,status,clear,list:options};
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

  }
  updateCategories();
}
find('#reset_filters').onclick=()=>{
  latest_only=true;
  for (const key of Object.keys(labels)) {filter_values[key].clear();}
  useLatestCompatibility();filtersChanged();
};
buildCategories();
updateCategories();
async function openReadme(item) {
  view='readme';
  panel.replaceChildren();
  panel.scrollTop=0;
  button(group(),'Back to details',details);
  element('h2',item.name,panel);
  const body=element('article','Loading readme…',panel);
  body.className='inline_readme';
  body.onclick=safelyLink;
  function safelyLink(event){
    const link=event.target.closest('a');
    if(!link)return;
    event.preventDefault();
    safely(()=>request('readme_link',{url:link.href}))();
  }
  try{
    const id=await request('readme',{key:item.key,url:item.readme,name:item.name});
    while(body.isConnected){
      const result=await request('readme_status',{id});
      if(result){
        body.replaceChildren();
        markdown(body,result.text,result.source);
        return;
      }
      await new Promise(resolve=>setTimeout(resolve,200));
    }
  }catch(error){body.textContent=error.message;}
}

let refreshing_catalog=false;
async function refreshCatalog(manual=false){
  if(refreshing_catalog)return;
  refreshing_catalog=true;
  const control=find('#refresh');
  control.disabled=true;
  try{
    await request('refresh_catalog');
    while(!await request('catalog_status'))await new Promise(resolve=>setTimeout(resolve,400));
    while(busy)await new Promise(resolve=>setTimeout(resolve,250));
    const reading=view==='readme'&&panel.querySelector('.inline_readme')?Array.from(panel.childNodes):null;
    const scroll=panel.scrollTop;
    await refresh(manual);
    if(reading&&selected){panel.replaceChildren(...reading);panel.scrollTop=scroll;view='readme';}
    control.title='Refresh mods';
  }catch(error){
    control.title='Catalog unavailable. Using saved mods. Click to retry.';
    if(manual){await refresh(true);await report(error.message,true);}
  }finally{control.disabled=false;refreshing_catalog=false;}
}
async function openManager() {await request('manager');await report('Original IMM opened. Refresh the library after making changes.');}
const terrain=find('#terrain');
const map_base='https://pindrop.gg/icarus/map';
const layoutMap=createAtlas(find,request);
find('#reload_map').onclick=()=>layoutMap(true);
const notes=[
  'Elysium · Find Eden Station pads for access to the mission hub.',
  'Prometheus · Look for the Hammerhead Slug in the swamps.',
  'Olympus · The Quarrite hunt starts on the base map.',
  'Styx · Black wolves roam the Arctic.'
];
let note_index=0;
function selectMap() {
  find('#map_link').href=map_base+terrain.value;
  const name=terrain.selectedOptions[0].textContent;
  note_index=notes.findIndex(note=>note.startsWith(name+' ·'));
  find('#hint').textContent=notes[note_index]||name+' · Use the map filters to show or hide points of interest.';
  layoutMap();
}
terrain.onchange=selectMap;
selectMap();
find('#next_hint').onclick=()=>{note_index=(note_index+1)%notes.length;find('#hint').textContent=notes[note_index];};

const account=find('#wallet_profile'), wallet_status=find('#wallet_status');
const balances={}, changes={};
let open_wallet=null;
function closeWalletMenu(){
  if(!open_wallet)return;
  const {menu,trigger}=open_wallet;
  open_wallet=null;
  menu.querySelector('input')?.blur();
  menu.hidden=true;
  trigger.setAttribute('aria-expanded','false');
}
function walletMenu(trigger){
  const menu=element('div','',document.body);
  menu.className='wallet_menu';
  menu.hidden=true;
  trigger.setAttribute('aria-expanded','false');
  trigger.onclick=()=>{
    const previous=open_wallet;
    closeWalletMenu();
    if(previous?.menu===menu)return;
    open_wallet={menu,trigger};
    trigger.setAttribute('aria-expanded','true');
    menu.hidden=false;
    const rect=trigger.getBoundingClientRect();
    menu.style.left=Math.max(8,rect.right-menu.offsetWidth)+'px';
    menu.style.top=Math.max(8,rect.bottom+6+menu.offsetHeight>innerHeight?rect.top-menu.offsetHeight-6:rect.bottom+6)+'px';
    menu.querySelector('button:enabled')?.focus({preventScroll:true});
  };
  return menu;
}
const profiles_menu=walletMenu(account);
document.addEventListener('pointerdown',event=>{
  if(open_wallet&&!open_wallet.menu.contains(event.target)&&!open_wallet.trigger.contains(event.target))closeWalletMenu();
});
document.addEventListener('keydown',event=>{
  if(open_wallet&&event.key==='Escape'){
    open_wallet.trigger.focus();
    closeWalletMenu();
  }
});
window.addEventListener('resize',closeWalletMenu);
find('#trainer').addEventListener('scroll',closeWalletMenu);
let wallet_loaded=false, editing_account='', saving=false;
const currencies={
  workshop:{Credits:'Ren',Exotic1:'Exotics',Exotic_Red:'Stabilized exotics',Biomass:'Legendary biomass',Exotic_Uranium:'Uranium rods'},
  biolab:{Licence:'Legendary license'}
};
function updateWallet(){
  const count=Object.keys(changes).length;
  for(const trigger of document.querySelectorAll('.wallet_trigger'))trigger.disabled=game_state!=='running'||saving;
  account.disabled=!!count||saving;
  find('#wallet_bar').hidden=!count;
  find('#wallet_clear').hidden=!count;
  wallet_status.textContent=count?'Keep IMM open. Confirm '+count+' balance '+(count===1?'change':'changes')+' after exiting Icarus.':'Select an amount to edit your local save. Changes apply after exiting Icarus.';
  for(const [key,{button,name}] of Object.entries(balances)){
    button.textContent=name+'  '+(changes[key]??balances[key].value).toLocaleString();
    button.classList.toggle('queued',Object.hasOwn(changes,key));
  }
}
function addWallet(row,group){
  if(!currencies[group])return;
  const label=group==='workshop'?'Cheat Workshop Currency':'Cheat Legendary License';
  const trigger=element('button',label,row);
  trigger.className='wallet_trigger';
  trigger.title=label;
  const wrap=walletMenu(trigger);
  for(const [key,name] of Object.entries(currencies[group])){
    const button=element('button',name,wrap);
    button.className='balance';
    button.disabled=true;
    button.title='Set '+name+' in your local profile';
    balances[key]={button,name,value:0};
    button.onclick=()=>{
      const input=document.createElement('input');
      input.setAttribute('aria-label',name);
      input.type='text';input.inputMode='numeric';input.maxLength=10;
      input.value=String(changes[key]??balances[key].value);
      input.className='amount';
      input.style.width=Math.max(112,button.offsetWidth)+'px';
      button.replaceWith(input);
      let done=false;
      function finish(save){
        if(done)return;
        done=true;
        if(save){
          if(!/^[0-9]+$/.test(input.value)||Number(input.value)>2147483647){
            report('Enter a whole number between 0 and 2,147,483,647.',true);
          }else if(Number(input.value)===balances[key].value)delete changes[key];
          else changes[key]=Number(input.value);
        }
        input.replaceWith(button);updateWallet();
      }
      input.onblur=()=>finish(true);
      input.onkeydown=e=>{
        e.stopPropagation();
        if(e.key==='Escape'||e.key==='Enter'){e.preventDefault();finish(e.key==='Enter');button.focus();}
      };
      input.focus();input.select();
    };
  }
}
find('#wallet_clear').onclick=()=>{for(const k in changes)delete changes[k];updateWallet();};
async function loadWallet(id=''){
  if(Object.keys(changes).length||saving)return;
  wallet_loaded=true;
  account.disabled=true;
  for(const entry of Object.values(balances))entry.button.disabled=true;
  try{
    const result=await request('balances',{account:id});
    profiles_menu.replaceChildren();
    editing_account=result.account;
    for(const value of result.accounts){
      const name=result.names?.[value]||'Steam •••• '+value.slice(-4);
      const item=element('button',name,profiles_menu);
      item.title=value;
      item.onclick=()=>{closeWalletMenu();loadWallet(value);};
      if(value===editing_account){
        item.setAttribute('aria-current','true');
        account.textContent=name+' ▾';
        account.title=value;
      }
    }
    for(const [key,entry] of Object.entries(balances)){
      entry.value=result.values[key];entry.button.disabled=game_state!=='running';
    }
    updateWallet();
  }catch(error){find("#wallet_bar").hidden=false;account.disabled=!profiles_menu.childElementCount;wallet_status.textContent=error.message;wallet_loaded=false;}
}

async function saveWallet(){
  if(saving||!Object.keys(changes).length)return;
  saving=true;
  try{
    const message=await request('save_balances',{account:editing_account,changes:{...changes}});
    for(const k in changes)delete changes[k];
    await report(message);
  }catch(error){await report(error.message,true);}
  finally{saving=false;wallet_loaded=false;if(active==="cheats")loadWallet();}
}

const options_game={
  build:['Free Build','Free batch crafting. Furnaces still consume materials.'],
  workshop:['Free Workshop','Remove research and replication costs.'],
  biolab:['Free Biolab','Remove Biolab currency costs.'],
  upgrades:['Free Upgrades','Solo or host. Extra Tech Tree, Talents, Solo, mount, pet and settlement points. Unlocks may leave a point deficit when disabled.'],
  god:['Godmode','Block damage, prevent stamina consumption and replenish health, hunger, water and oxygen.'],
  storms:['Disable Storms','Solo or host only. Automatically clear all active weather for everyone without advancing time.'],
  carry:['Unlimited Carry','Ignore carried weight without increasing capacity. Inventory slots still apply.'],
  guests:['Allow cheats for server clients','Allow your friends in the server to use cheats. Only for hosts.']
};
const switches={};
const game_settings=find('#game_settings');
const graphics_status=find('#graphics_status');
const auto_graphics=find('#auto_graphics');
const restore_graphics=find('#restore_graphics');
let graphics_busy=false;
async function loadGraphics(operation='preview'){
  if(graphics_busy)return;
  graphics_busy=true;
  auto_graphics.disabled=restore_graphics.disabled=true;
  graphics_status.textContent=operation==='preview'?'Detecting hardware…':'Saving settings…';
  try{
    const message=operation==='preview'?'':await request('graphics',{operation});
    const result=await request('graphics',{operation:'preview'});
    const {gpu,cpu,ram,vram,width,height,hz}=result.specs;
    find('#graphics_label').parentElement.title=[gpu+' · '+(vram/1024).toFixed(1)+' GB VRAM',cpu+' · '+ram+' GB usable RAM',width+' × '+height+(hz?' · '+hz+' Hz':''),...result.changes].join('\n');
    graphics_status.textContent=message||(result.running?'Close Icarus to apply.':result.changes.length?width+' × '+height+' · '+result.cap+' FPS target':'Up to date');
    auto_graphics.disabled=result.running||!result.changes.length;
    restore_graphics.hidden=!result.backup;
    restore_graphics.disabled=result.running;
  }catch(error){graphics_status.textContent=error.message;}
  finally{graphics_busy=false;}
}
find('#settings').onclick=()=>{
  toggleMenu(false);
  closeWalletMenu();

  game_settings.showModal();
  loadGraphics();
};
find('#close_settings').onclick=()=>game_settings.close();
game_settings.onclick=event=>{
  if(event.target!==game_settings)return;
  const box=game_settings.getBoundingClientRect();
  if(event.clientX<box.left||event.clientX>box.right||event.clientY<box.top||event.clientY>box.bottom)game_settings.close();
};
auto_graphics.onclick=()=>loadGraphics('apply');
restore_graphics.onclick=()=>loadGraphics('restore');
const cheat_settings=find('#cheat_settings');
const cheat_settings_button=find('#cheat_settings_button');
cheat_settings_button.onclick=()=>{
  closeWalletMenu();
  cheat_settings.showModal();
  syncCheats();
};
find('#close_cheat_settings').onclick=()=>cheat_settings.close();
cheat_settings.addEventListener('click',event=>{
  if(event.target===cheat_settings){
    const box=cheat_settings.getBoundingClientRect();
    if(event.clientX<box.left||event.clientX>box.right||event.clientY<box.top||event.clientY>box.bottom)cheat_settings.close();
  }
});
cheat_settings.addEventListener('close',()=>cheat_settings_button.focus());
let checking_cheats=false, installing_loader=false;
function disableCheats(){
  if(open_wallet&&open_wallet.trigger!==account)closeWalletMenu();
  item_button.disabled=true;
  for(const control of Object.values(switches)){
    control.disabled=true;
    control.textContent='Off';
    control.setAttribute('aria-checked','false');
  }
  for(const button of document.querySelectorAll('.wallet_trigger,.balance'))button.disabled=true;
  find('#session').textContent=find('#cheat_settings_status').textContent='Launch Icarus to enable cheats.';
}
async function syncCheats(change={}) {
  if (active!=='cheats'||checking_cheats||installing_loader) return;
  if(game_state!=='running'){
    if(change.toggle)return;
    checking_cheats=true;
    try {
      const result=await request('loader_status');
      if(!installing_loader&&game_state!=='running')showSetupState(result.installed,result.upgrade);
    } catch {
      if(!installing_loader)showSetupState(false);
    } finally {checking_cheats=false;}
    return;
  }
  checking_cheats=true;
  const status=find('#session');
  let ready=false, can_manage_guests=false;
  try {
    const result=await request('cheats',change);
    if(game_state!=='running')return;
    ready=result.ready;
    can_manage_guests=result.can_manage_guests!==false;
    item_button.disabled=!ready||giving;
    if (!installing_loader) showSetupState(result.installed,result.upgrade);
    status.textContent=result.message;
    find('#cheat_settings_status').textContent=ready&&!can_manage_guests?'Only the host can change this setting.':result.message;
    for (const [key,control] of Object.entries(switches)) {
      const value=result.states?.[key];
      control.setAttribute('aria-checked',String(value==='on'));
      control.textContent=({on:'On',requested:'Requested',partial:'Partial',error:'Unavailable',pending:'Pending'})[value]||'Off';
      control.title=key!=='guests'&&value==='error'?'Game data unavailable. Click to clear and try again.':options_game[key][1];
    }
  } catch(error) {status.textContent=error.message;find('#cheat_settings_status').textContent=error.message;}
  finally {
    checking_cheats=false;
    if(game_state!=='running'){disableCheats();return;}
    for(const button of document.querySelectorAll('.wallet_trigger,.balance'))button.disabled=!wallet_loaded||saving;
    for (const [key,control] of Object.entries(switches)) control.disabled=!ready||control.textContent==='Pending'||((key==='guests'||key==='storms'||key==='upgrades')&&!can_manage_guests);
  }
}
for (const [key,[name,help]] of Object.entries(options_game)) {
  const row=element('div','',find(key==='guests'?'#cheat_preferences':'#switches'));
  if(key==='guests')row.title=help;
  const copy=element('div','',row);
  element('strong',name,copy);
  element('small',help,copy);
  if(key!=='guests')addWallet(row,key);
  const toggle=element('button','Off',row);
  toggle.disabled=true;
  toggle.setAttribute('role','switch');
  toggle.setAttribute('aria-label',name);
  toggle.setAttribute('aria-checked','false');
  toggle.onclick=()=>syncCheats({toggle:key});
  switches[key]=toggle;
}
const item_row=element('div','',find('#switches'));
const item_copy=element('div','',item_row);
element('strong','Give Item',item_copy);
element('small','Choose an item and quantity for your inventory.',item_copy);
const item_button=element('button','Search Item',item_row);
item_button.title='Search Icarus items and deployables';
item_button.disabled=true;
const item_menu=walletMenu(item_button);
item_menu.id='item_menu';
const item_search=element('input','',item_menu);
item_search.placeholder='Search items or deployables';
item_search.setAttribute('aria-label','Search items or deployables');
const item_results=element('div','',item_menu);
let item_list=[],giving=false;
const item_favourites=new Set();
const item_aliases={Uranium_Raw:'uranium ore',Uranium_Rod:'uranium rods'};
let item_session=null;
function editQuantity(row,button,star,key,name){
  if(giving)return;
  const form=document.createElement('form');
  const input=element('input','',form);
  input.type='text';
  input.inputMode='numeric';
  input.value='1';
  input.required=true;
  input.pattern='[1-9][0-9]{0,2}';
  input.title='Enter a quantity from 1 to 999';
  input.setAttribute('aria-label','Quantity for '+name);
  const send=element('button','Give',form);
  send.type='submit';
  send.title='Give '+name+' (Enter)';
  const cancel=element('button','×',form);
  cancel.type='button';
  cancel.title='Cancel (Escape)';
  cancel.setAttribute('aria-label','Cancel quantity');
  function restore(){
    if(row.contains(form))row.replaceChildren(button,star);
  }
  cancel.onclick=()=>{restore();button.focus();};
  form.onkeydown=event=>{
    event.stopPropagation();
    if(event.key==='Enter'&&event.repeat)event.preventDefault();
    if(event.key==='Escape'){event.preventDefault();cancel.click();}
  };
  form.onfocusout=event=>{
    if(!form.contains(event.relatedTarget))restore();
  };
  form.onsubmit=event=>{
    event.preventDefault();
    if(!giving&&form.reportValidity())submitGift(key,Number(input.value),item_session);
  };
  row.replaceChildren(form);
  input.focus({preventScroll:true});
  input.select();
}
const submitGift=async(key,amount,session)=>{
  giving=true;
  item_button.disabled=true;
  closeWalletMenu();
  try{
    const result=await request('give_item',{item:key,amount,session});
    if(result.complete){
      const label=document.createElement('span');
      label.textContent=result.message;
      new window.EcxoNotification(label.innerHTML);
    }
    else await report(result.message);
  }catch(error){await report(error.message,true);}
  finally{giving=false;syncCheats();}
};
function showItems(){
  const words=item_search.value.toLowerCase().trim().split(/\s+/);
  const rows=document.createDocumentFragment();
  const others=document.createDocumentFragment();
  for(const [key,name] of item_list){
    const text=(name+' '+key.replaceAll('_',' ')+' '+key+' '+(item_aliases[key]||'')).toLowerCase();
    if(!words.every(word=>text.includes(word)||(word.length>3&&word.endsWith('s')&&text.includes(word.slice(0,-1)))))continue;
    const on=item_favourites.has(key);
    const row=element('div','',on?rows:others);
    row.className='gift_row';
    const button=element('button',name,row);
    const star=element('button','',row);
    star.className='star';
    star.append(icon('star'));
    star.title=on?'Remove from favourites':'Add to favourites';
    star.setAttribute('aria-pressed',String(on));
    star.setAttribute('aria-label',star.title+' · '+name);
    star.onclick=safely(async()=>{
      star.disabled=true;
      try{
        await request('item_favourite',{id:key,on:!on});
        if(on)item_favourites.delete(key);
        else item_favourites.add(key);
        showItems();
        if(!item_menu.hidden)item_search.focus();
      }finally{star.disabled=false;}
    });
    button.title=name;
    button.onclick=()=>editQuantity(row,button,star,key,name);
  }
  rows.append(others);
  if(!rows.childElementCount)element('p','No matching items.',rows);
  item_results.replaceChildren(rows);
  item_results.scrollTop=0;
}
item_search.oninput=showItems;
item_search.title='Enter to select the first result, then ↑/↓ or W/S to navigate';
item_menu.addEventListener('keydown',event=>{
  if(event.isComposing||event.ctrlKey||event.altKey||event.metaKey)return;
  const key=event.key.toLowerCase();
  if(event.target===item_search){
    if(key==='/')event.stopPropagation();
    if(key!=='enter')return;
    event.preventDefault();
    if(!event.repeat)item_results.querySelector('.gift_row > button:first-child')?.focus();
    return;
  }
  if(!event.target.matches('.gift_row > button:first-child'))return;
  if(key==='enter'){
    // Native button activation opens the quantity editor.
    if(event.repeat)event.preventDefault();
    return;
  }
  const up=key==='arrowup'||key==='w';
  if(!up&&key!=='arrowdown'&&key!=='s')return;
  event.preventDefault();
  const row=event.target.parentElement;
  const next=up?row.previousElementSibling:row.nextElementSibling;
  if(next){
    next.firstElementChild.focus({preventScroll:true});
    next.scrollIntoView({block:'nearest'});
  }else if(up){
    item_search.focus();
  }
});
const toggle_items=item_button.onclick;
item_button.onclick=safely(async()=>{
  toggle_items();
  if(item_menu.hidden)return;
  item_search.value='';
  item_search.focus();
  item_results.textContent='Loading items…';
  try{
    const result=await request('items');
    item_session=result.session;
    item_favourites.clear();
    for(const key of result.favourites)item_favourites.add(key);
    item_list=Object.entries(result.items).sort((a,b)=>a[1].localeCompare(b[1])||a[0].length-b[0].length);
    showItems();
  }catch(error){closeWalletMenu();throw error;}
});
const setup_loader=find('#setup_loader');
function showSetupState(installed,upgrade=false) {
  setup_loader.disabled=Boolean(installed);
  setup_loader.textContent=installed?(game_state==='running'?'Active':'Installed'):upgrade?'Update':'Setup';
  setup_loader.title=installed?'UE4SS and the IMM companion are installed':upgrade?'Update the IMM companion and restart Icarus':'Install UE4SS 4 and the IMM companion';
}
setup_loader.onclick=safely(async()=>{
  if (installing_loader||busy) return;
  installing_loader=true;
  setup_loader.disabled=true;
  setup_loader.textContent='Setting up…';
  try {
    const id=await request('setup_loader');
    if (!id) return;
    for (;;) {
      const message=await request('download_status',{id});
      if (message) {await report(message);break;}
      await new Promise(resolve=>setTimeout(resolve,400));
    }
  } finally {
    installing_loader=false;
    showSetupState(false);
    await syncCheats();
  }
});
setInterval(()=>syncCheats(),1200);
const tab_bar=find('nav');
const tab_buttons=[];
let hovered_tab=null;
function positionTabs(){
  const current=tab_buttons.find(tab=>tab.dataset.tab===active);
  for(const [kind,tab] of [['selected',current],['hover',hovered_tab||current]]){
    tab_bar.style.setProperty('--'+kind+'-x',tab.offsetLeft+'px');
    tab_bar.style.setProperty('--'+kind+'-width',tab.offsetWidth+'px');
  }
  tab_bar.classList.toggle('hovering',!!hovered_tab&&hovered_tab!==current);
}
tab_bar.addEventListener('pointerleave',()=>{
  hovered_tab=null;
  positionTabs();
});
for (const [key,label] of Object.entries(tabs)) {
  const tab=element('button','',find('nav'));
  tab.dataset.tab=key;
  tab_buttons.push(tab);
  tab.setAttribute('aria-keyshortcuts',String(tab_buttons.length));
  tab.onpointerenter=()=>{hovered_tab=tab;positionTabs();};

  tab.title={catalog:'Discover mods and manage favourites',installed:'Manage packages in the game mods folder',map:'Explore Icarus maps and points of interest',cheats:'Manage gameplay cheats',local:'Manage saved mods and share your library'}[key];
  tab.title+=' ('+tab_buttons.length+')';
  tab.append(icon(key==='installed'?'files':key));
  element('span',label,tab);
  tab.setAttribute('aria-label',label);
  tab.onclick=()=>{active=key;selected=null;search.value='';list.scrollTop=0;render();};
}
const tab_resize=new ResizeObserver(positionTabs);
for(const tab of tab_buttons)tab_resize.observe(tab);
tab_resize.observe(tab_bar);
function navigateTabs(event){
  if(event.defaultPrevented||event.isComposing||event.ctrlKey||event.altKey||event.metaKey||event.shiftKey||
      event.target.isContentEditable||event.target.closest('input,textarea,select,[role=textbox],dialog')||open_wallet)return;
  const key=event.key.toLowerCase();
  const direction=key==='q'?-1:key==='e'?1:0;
  if(!direction&&!/^[1-5]$/.test(key))return;
  event.preventDefault();
  if(event.repeat)return;
  const index=tab_buttons.findIndex(tab=>tab.dataset.tab===active);
  const next=direction?(index+direction+tab_buttons.length)%tab_buttons.length:Number(key)-1;
  toggleMenu(false);
  toggleZip(false);
  if(filters_open)toggleFilters(false);
  const tab=tab_buttons[next];
  if(index!==next)tab.click();
  tab.focus({preventScroll:true});
}
find('#packages').onclick=packages;
const share=find('#share'), zip_menu=find('#zip_menu');
function toggleZip(open) {
  zip_menu.hidden=!open;
  share.setAttribute('aria-expanded',String(open));
  if (open) {
    toggleMenu(false);
    const box=share.getBoundingClientRect();
    zip_menu.style.top=box.bottom+5+'px';
    zip_menu.style.left=Math.max(8,box.right-zip_menu.offsetWidth)+'px';
  }
}
share.onclick=()=>toggleZip(zip_menu.hidden);
for (const action of ['import_zip','export_zip']) find('#'+action).onclick=safely(async()=>{
  toggleZip(false);
  await modAction(action);
});
document.addEventListener('pointerdown',event=>{if (!event.target.closest('#share,#zip_menu')) toggleZip(false);});
window.addEventListener('resize',()=>toggleZip(false));
request('can_open_manager').then(allowed=>find('#manager').hidden=allowed!==true).catch(()=>{});

search.oninput=()=>{active='catalog';list.scrollTop=0;render();};
document.onkeydown=event=>{
  if(cheat_settings.open||game_settings.open)return;
  navigateTabs(event);
  if (event.key==='Escape') {
    if (!zip_menu.hidden) {toggleZip(false);share.focus();}
    else if (filters_open) {toggleFilters(false);filter_toggle.focus();}
    else if (!menu.hidden) {toggleMenu(false);find('#help').focus();}
  }
  if (event.key==='/' && !filters_open && document.activeElement!==search) {event.preventDefault();search.focus();}
};
render();
find('#choose').onclick=safely(async()=>{
  if (await request('choose')) {
    data=null;
    latest_only=true;
    list.replaceChildren();
    panel.replaceChildren();
    await refresh();
    await refreshCatalog();
  }
});
find('#refresh').onclick=safely(async()=>{
  const previous=view;
  await refreshCatalog(true);

  if (previous==='packages') packages();
});
find('#manager').onclick=safely(openManager);
const game_button=find('#game');
let game_state='idle', game_deadline=0, game_pending=false, game_checking=false;
function gameState(state) {
  const labels={idle:'Launch Icarus',starting:'Launching...',running:'Stop Icarus',stopping:'Stopping...'};
  if (!Object.hasOwn(labels,state)) return;
  if (game_state!==state) game_deadline=Date.now()+(state==='starting'?180000:20000);
  if(state==='idle' && game_state!=='idle'){
    wallet_loaded=false;
    document.querySelector('.amount')?.blur();
    saveWallet();
  }
  game_state=state;
  if(state!=='running')disableCheats();
  else if(active==='cheats'){
    if(!wallet_loaded&&!saving)loadWallet();
    syncCheats();
  }
  game_button.disabled=game_pending||state==='starting'||state==='stopping';
  game_button.setAttribute('aria-label',labels[state]);
  game_button.title=state==='running'?'Ask Icarus to close':state==='idle'?'Launch Icarus through Steam':labels[state];
  game_button.querySelector('span').textContent=labels[state];
  game_button.querySelector('svg').replaceWith(icon(state==='running'||state==='stopping'?'stop':'play'));
  game_button.dataset.state=state;
}
async function syncGame() {
  if (!data||game_pending||game_checking) return;
  game_checking=true;
  const previous=game_state;
  try {
    const state=await request('game_status');
    if (game_pending||game_state!==previous) return;
    if (previous==='starting'&&state==='idle'&&Date.now()<game_deadline) return;
    if (previous==='stopping'&&state!=='idle'&&Date.now()<game_deadline) return;
    if (state!==previous) gameState(state);
  } catch {
    if (Date.now()>game_deadline&&!game_pending) gameState('idle');
  } finally {game_checking=false;}
}
game_button.onclick=safely(async()=>{
  const stopping=game_state==='running';
  game_pending=true;
  gameState(stopping?'stopping':'starting');
  let next=stopping?'running':'idle';
  try {next=await request(stopping?'stop_game':'game');}
  finally {game_pending=false;gameState(next);}
});
gameState('idle');
setInterval(syncGame,1500);
window.addEventListener('focus',syncGame);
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
async function startManager() {
  let status=await request('setup').catch(error=>{
    panel.textContent='Select your Icarus installation to finish setup.';
    button(group(),'Retry setup',startManager,true);
    throw error;
  });
  while (status==='pending') {
    const step=await request('setup_status').catch(error=>{
      panel.textContent='Setup could not finish.';
      button(group(),'Retry setup',startManager,true);
      throw error;
    });
    if (step.done) break;
    panel.textContent=step.message||'Setting up IMM…';
    await new Promise(resolve=>setTimeout(resolve,400));
  }
  if (status==='cancelled') {
    panel.textContent='Use Help → Locate IMM or retry setup.';
    button(group(),'Retry setup',startManager,true);
    return;
  }
  await refresh();
  await refreshCatalog();
}
safely(startManager)();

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
        if (manual && result.status==='current') await report('Louxav IMM 0.0.44 is up to date.');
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

 // Animate the background only, keeping labels and hit targets stationary.
(() => {
  const groups='#items,#menu,#zip_menu,#filters,.wallet_menu,#layers';
  const rows='.catalog_row,#items>.item,#menu button,#menu a,#zip_menu button,#filters summary,#filters label,.wallet_menu>button,.gift_row,#layers button';
  let previous=null;
  function move(event){
    const group=event.target.closest(groups);
    if(!group||event.target.closest(':disabled'))return;
    const row=event.target.closest(rows);
    if(!row||row===previous)return;
    let offset=0;
    if(previous?.isConnected&&previous.closest(groups)===group){
      const from=previous.getBoundingClientRect();
      const to=row.getBoundingClientRect();
      const transform=getComputedStyle(previous,'::before').transform;
      offset=from.top-to.top+(transform==='none'?0:new DOMMatrix(transform).m42);
    }
    previous?.classList.remove('sliding_hover');
    row.style.setProperty('--slide-y',offset+'px');
    row.classList.add('sliding_hover');
    previous=row;
  }
  document.addEventListener('pointerover',move);
  document.addEventListener('pointerout',event=>{
    if(!previous)return;
    const group=previous.closest(groups);
    if(group&&event.relatedTarget&&group.contains(event.relatedTarget))return;
    previous.classList.remove('sliding_hover');
    previous=null;
  });
})();

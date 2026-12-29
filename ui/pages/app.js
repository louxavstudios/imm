'use strict';
const find = selector => document.querySelector(selector);
const tabs = {local:'Library',catalog:'Browse mods',packages:'Game files',plan:'Merge plan',merged:'Last merge'};
const search = find('#search'), list = find('#items'), panel = find('aside');
const plan = new Set();
let data, active = 'local', selected, warnings = '';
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
function action(label,callback,primary=false) {
  const button = element('button',label,panel);
  if (primary) button.className='primary';
  button.onclick=safely(callback);
}
function link(label,address) {
  if (!address) return;
  try {
    const url = new URL(address);
    if (url.protocol!=='https:' || !['github.com','raw.githubusercontent.com'].includes(url.hostname)) return;
    const anchor = element('a',label,panel);
    anchor.href=url.href;
    anchor.target='_blank';
    anchor.rel='noopener noreferrer';
  } catch { /* Invalid catalog link */ }
}
function metadata(item) {
  if (item.modified) return (item.size/1048576).toFixed(2)+' MB  ·  '+new Date(item.modified).toLocaleDateString();
  return [item.author || (item.key || active==='catalog'?'Unknown author':'Merge entry'),item.version && 'v'+item.version].filter(Boolean).join('  ·  ');
}
function badge(item) {
  if (item.modified) return item.disabled?'Disabled':'Enabled';
  if (item.missing) return 'Missing metadata';
  if (item.local_version!==undefined) return item.local_version===item.version?'Extracted':'Version differs';
  if (item.catalog_version && item.catalog_version!==item.version) return 'Catalog v'+item.catalog_version;
  return plan.has(item.key)?'In plan':'';
}
function planned() {
  return [...plan].map(key=>data.local.find(item=>item.key===key)).filter(Boolean);
}
function details() {
  panel.replaceChildren();
  panel.scrollTop=0;
  const item=selected;
  const heading = text=>element('h3',text,panel);
  const paragraph = text=>element('p',text,panel);
  if (active==='plan') {
    const mods=planned(), shared=sharedFiles(mods);
    element('h2','Merge plan',panel);
    paragraph('Arrange mods in selection order. Copy the list to use as a checklist in IMM. This plan lasts until you reload the page.');
    if (mods.length) {
      action('Copy ordered list',async ()=>{
        await navigator.clipboard.writeText(mods.map(mod=>mod.name).join('\n'));
        notice('Merge list copied.');
      },true);
      action('Open IMM to merge ↗',openManager);
      heading('Shared files · '+shared.length);
      paragraph(shared.map(entry=>entry.file+'\n'+entry.names.join(', ')).join('\n\n') ||
        'No shared files found in known EXMOD rows. IMM still needs to check compatibility.');
      if (mods.some(mod=>!mod.files.length)) paragraph('Some mods have no file list. This check is incomplete.');
      if (item) {
        heading(item.name);
        action('Move to top',()=>{const keys=[...plan];plan.clear();plan.add(item.key);keys.forEach(key=>plan.add(key));render();});
        action('Remove from plan',()=>{plan.delete(item.key);render();});
      }
    }
    return;
  }
  if (active==='packages') {
    element('h2',item?.name || 'Game files',panel);
    paragraph('Only PAKs in the game’s mods folder appear here. A merged PAK can contain several mods.');
    if (item) {
      paragraph(metadata(item)+' · '+badge(item));
      const verb=item.disabled?'Enable':'Disable';
      action(verb+' package',async ()=>{
        const result=await request('toggle',{name:item.name});
        await refresh();
        notice(result.message);
      },true);
    }
    action('Open mods folder ↗',()=>request('folder'));
    return;
  }
  if (!item) {
    element('h2','No selection',panel);
    paragraph(search.value?'Try a different search.':'Refresh after updating your library through IMM.');
    return;
  }
  element('h2',item.name,panel);
  element('small',metadata(item),panel);
  if (active==='merged') paragraph('From the last merge record. This doesn’t confirm installation.');
  if (item.description) paragraph(item.description);
  if (active==='catalog') {
    if (item.compatibility) paragraph('Compatibility: '+item.compatibility);
    if (item.local_version) paragraph('Extracted version: '+item.local_version);
    link('Download EXMODZ ↗',item.url);
    link('Read author notes ↗',item.readme);
    action('Open IMM to import ↗',openManager);
    paragraph('Use Import EXMODZ File in IMM, then refresh here.');
  }
  if (item.key) {
    if (item.key!=='IMM_Merged_Mod' && !item.missing)
      action(plan.has(item.key)?'Remove from plan':'Add to merge plan',()=>{
        if (plan.has(item.key)) plan.delete(item.key);
        else plan.add(item.key);
        render();
      },true);
    action('Open extracted files ↗',()=>request('folder',{key:item.key}));
    if (item.files.length) {heading('Modified files · '+item.files.length);paragraph(item.files.join('\n'));}
  }
}
function render() {
  if (!data) return;
  for (const button of find('nav').children) {
    button.setAttribute('aria-pressed',button.dataset.tab===active);
    if (button.dataset.tab==='plan') button.textContent='Merge plan ('+plan.size+')';
  }
  const term=search.value.toLowerCase().trim();
  const items=(active==='plan'?planned():data[active]).filter(item=>
    [item.name,item.author,item.description].join(' ').toLowerCase().includes(term));
  if (!items.includes(selected)) selected=items[0];
  find('#summary').textContent=items.length+' '+({local:'extracted entries',catalog:'cached mods',plan:'selected mods',merged:'recorded entries',packages:'packages'})[active];
  list.replaceChildren();
  if (!items.length) element('p',term?'No matches.':active==='plan'?'Add mods from your library to start a merge plan.':'No entries found.',list);
  for (const item of items) {
    const button=element('button','',list);
    button.className='item';
    button.setAttribute('aria-pressed',item===selected);
    element('i',item.name.replace(/[_-]/g,' ').split(/\s+/).map(word=>word[0]).join('').slice(0,2).toUpperCase(),button);
    const info=element('span','',button);
    element('b',item.name,info);
    element('small',metadata(item),info);
    element('em',badge(item),button);
    button.onclick=()=>{
      list.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
      button.setAttribute('aria-pressed','true');
      selected=item;
      details();
    };
  }
  details();
}
async function refresh() {
  const next=await request('library');
  data=next;
  warnings=data.warnings.join(' · ');
  for (const key of plan) if (!data.local.some(mod=>mod.key===key)) plan.delete(key);
  selected=data[active]?.find(item=>item.name===selected?.name && item.author===selected?.author);
  render();
  notice();
}
async function openManager() {await request('manager');notice('Refresh after making changes in IMM.');}
for (const [key,label] of Object.entries(tabs)) {
  const button=element('button',label,find('nav'));
  button.dataset.tab=key;
  button.onclick=()=>{active=key;selected=null;search.value='';list.scrollTop=0;render();};
}
search.oninput=()=>{list.scrollTop=0;render();};
document.onkeydown=event=>{
  if(event.key==='/' && document.activeElement!==search) {event.preventDefault();search.focus();}
};
find('#choose').onclick=safely(async()=>{
  if (await request('choose')) {
    plan.clear();
    data=null;
    list.replaceChildren();
    panel.replaceChildren();
    await refresh();
    find('#version').textContent='Original IMM '+(await request('version')).installed;
  }
});
find('#refresh').onclick=safely(refresh);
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

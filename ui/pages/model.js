'use strict';

function parseLibrary(extracted, database, history, read_detail) {
  if (!Array.isArray(extracted.mods) || !Array.isArray(database.documents))
    throw Error('Unrecognized IMM database format.');
  const local = extracted.mods.map(entry => {
    const key = entry.fileName;
    if (typeof key !== 'string' || !key || /[\\/:*?"<>|\x00-\x1f]|[. ]$/.test(key))
      throw Error('Invalid extracted mod filename.');
    const detail = read_detail(key);
    return {
      key, saved_packages:detail?.saved_packages, image:detail?.art || detail?.imageURL, readme:detail?.readmeURL, localReadme:detail?.localReadme, week:detail?.week, name: entry.displayname || entry.name || key,
      author: entry.author || detail?.author || '', version: entry.version || detail?.version || '',
      description: detail?.description || '', missing: !detail,
      files: [...new Set((detail?.Rows || []).map(row => row.CurrentFile).filter(Boolean))]
    };
  });
  const catalog = [];
  for (const {fields,createTime,updateTime,name:document_id} of database.documents) {
    const read = key => fields?.[key]?.stringValue || '';
    const name = read('name');
    if (!name) continue;
    const author = read('author'), version = read('version');
    const match = local.find(item => author && item.author.toLowerCase() === author.toLowerCase()
      && item.name.toLowerCase() === name.toLowerCase());
    const formats = fields.files?.mapValue?.fields || {};
    const item = {name, document_id, author, version, description:read('description'), image:read('imageURL'),
      compatibility:read('compatibility'), local_version:match?.version, createTime, updateTime,
      readme:read('readmeURL'), downloads:Object.fromEntries(['exmodz','exmod','pak','zip']
        .filter(type=>formats[type]?.stringValue).map(type=>[type,formats[type].stringValue]))};
    item.url=item.downloads.exmodz;
    if (match) {
      match.catalog_version=version;
      match.catalog_item=item;
      item.library_key=match.key;
      for (const field of ['image','readme','description','compatibility','downloads','createTime','updateTime'])
        match[field] ||= item[field];
      item.image ||= match.image;
      item.files=match.files;
    }
    catalog.push(item);
  }
  const merged = history.split(/\r?\n/).map(line => line.trim())
    .filter(line => line && !line.endsWith(':')).map(name =>
      local.find(item => item.name === name || item.key === name) || {name, description:'Merge option or unavailable mod'});
  return {local, catalog:catalog.sort((a,b) => a.name.localeCompare(b.name)), merged};
}

function sharedFiles(items) {
  const files = new Map();
  for (const item of items) {
    for (const file of item.files || []) {
      const key = file.toLowerCase();
      if (!files.has(key)) files.set(key, new Set());
      files.get(key).add(item.name);
    }
  }
  return [...files].filter(([,names]) => names.size > 1).map(([file,names]) => ({file,names:[...names]}));
}

function compatibilityLabel(value) {
  const label=(value||'').trim();
  const week=/^w?\s*(\d+)$/i.exec(label);
  if (week) return 'w'+Number(week[1]);
  return /^all$/i.test(label)?'All':label||'Unspecified';
}

const catalog_fields = {
  author:item=>item.author.trim()||'Unknown',
  version:item=>item.version.trim()||'Unspecified',
  compatibility:item=>compatibilityLabel(item.compatibility),
  format:item=>Object.keys(item.downloads||{}).length?Object.keys(item.downloads).map(type=>type.toUpperCase()):['Unspecified']
};

const compare = (a,b)=>a.localeCompare(b,undefined,{numeric:true,sensitivity:'base'});

function choices(items,field) {
  const values=new Map();
  for (const item of items) for (const value of [catalog_fields[field](item)].flat())
    if (!values.has(value.toLowerCase())) values.set(value.toLowerCase(),value);
  const numeric=field==='version'||field==='compatibility';
  return [...values.values()].sort((a,b)=>{
    if (!numeric) return compare(a,b);
    const has_number=value=>/\d/.test(value);
    return Number(has_number(b))-Number(has_number(a)) || (has_number(a)?compare(b,a):compare(a,b));
  });
}

function latestCompatibility(items) {
  return choices(items,'compatibility').find(value=>/^w\d+$/.test(value));
}

function filterCatalog(items,filters,sorts=[]) {
  const matching=items.filter(item=>Object.entries(filters).every(([key,values])=>{
    const wanted=[values].flat().filter(Boolean).map(value=>value.toLowerCase());
    return !wanted.length || [catalog_fields[key](item)].flat().some(entry=>wanted.includes(entry.toLowerCase()));
  }));
  const key=(item,field)=>[catalog_fields[field](item)].flat().sort(compare).join(', ');
  return matching.sort((a,b)=>{
    for (const {field,direction} of sorts) {
      const result=compare(key(a,field),key(b,field));
      if (result) return direction==='desc'?-result:result;
    }
    return compare(a.name,b.name);
  });
}

if (typeof module !== 'undefined') module.exports = {parseLibrary, sharedFiles, compatibilityLabel, choices, latestCompatibility, filterCatalog};

function modId(item) {
  return item.document_id || JSON.stringify([item.author,item.name]);
}
function packageName(value) {
  return value.replace(/\.disabled$/i,'').toLowerCase();
}
function downloadName(url) {
  try {return decodeURIComponent(new URL(url).pathname.split('/').pop());}
  catch {return '';}
}
function wrongCatalogFile(item) {
  return item.name.toLowerCase()==='eye colors expanded!' &&
    Object.values(item.downloads||{}).some(url=>/^more drop ship slots[._]/i.test(downloadName(url)));
}
function versionlessPackage(name){
  return packageName(name).replace(/[_ -]v\d+(?:\.\d+)*(?:[_ -]w\d+)?(?=[_ -]|\.pak$)/i,'');
}
function matchPackages(data) {
  const local=new Map(), catalog=new Map(), versionless=new Map();
  function register(map,name,item) {
    if (!name) return;
    const key=packageName(name);
    if (map.has(key) && map.get(key)!==item) map.set(key,null);
    else map.set(key,item);
  }
  for (const item of data.local) {
    item.installed=null;
    register(local,item.key+'_P.pak',item);
    for (const name of item.saved_packages||[]) register(local,name,item);
  }
  for (const item of data.catalog) {
    item.installed=null;
    if (wrongCatalogFile(item)) continue;
    const pak=downloadName(item.downloads.pak);
    register(catalog,pak,item);
    if(pak)register(versionless,versionlessPackage(pak),item);
    for (const type of ['exmodz','exmod']) {
      const name=downloadName(item.downloads[type]);
      if (name) register(catalog,name.replace(/\.exmodz?$/i,'_P.pak'),item);
    }
  }
  return data.packages.map(file=>{
    const key=packageName(file.name);
    const saved=local.get(key);
    const receipt=file.origin?.id||file.origin;
    const parsed=key.match(/(?:^|[_ -])v(\d+(?:\.\d+)*)(?=[_ -]|\.pak$)/i);
    file.version=file.origin?.version||parsed?.[1]||saved?.version;
    const known=receipt && data.catalog.find(item=>modId(item)===receipt);
    const mod=known||saved?.catalog_item||catalog.get(key)||(parsed&&versionless.get(versionlessPackage(key)));
    const linked=saved||data.local.find(item=>mod && item.catalog_item===mod);
    if (linked) linked.installed=file;
    if (mod) mod.installed=file;
    const match=linked||mod;
    return {name:file.name.replace(/\.disabled$/i,''),image:match?.image,package:file,catalog_item:mod,readme:match?.readme,localReadme:linked?.localReadme,key:linked?.key,
      description:key.startsWith('imm_merged_mod')?'Merged game package. Removing it affects all bundled mods.':
        match?.description||'Installed game package.'};
  });
}
if (typeof module!=='undefined') Object.assign(module.exports,{matchPackages,modId,wrongCatalogFile});

function newerVersion(candidate,current) {
  const parts=value=>/^v?\d+(?:\.\d+)*$/i.test(String(value).trim())?
    String(value).trim().replace(/^v/i,'').split('.').map(Number):null;
  const next=parts(candidate),old=parts(current);
  if(!next||!old)return false;
  for(let i=0;i<Math.max(next.length,old.length);i++){
    const diff=(next[i]||0)-(old[i]||0);
    if(diff)return diff>0;
  }
  return false;
}

function updatePlan(item,data) {
  const mod=item.catalog_item||(item.document_id?item:null);
  if(item.package?.name.toLowerCase().startsWith('imm_merged_mod'))return;
  if(!mod?.document_id||wrongCatalogFile(mod)||!Object.keys(mod.downloads).length)return;
  const local=data.local.find(entry=>entry.catalog_item===mod);
  const file=item.package||mod.installed;
  const key=!item.package&&local&&newerVersion(mod.version,local.version)?local.key:undefined;
  const include_game=item.package||item===mod;
  const installed=include_game&&file&&newerVersion(mod.version,file.version)?file:undefined;
  if(key||installed)return {mod,key,installed};
}
if(typeof module!=='undefined') Object.assign(module.exports,{newerVersion,updatePlan});

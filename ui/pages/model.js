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
      key, name: entry.displayname || entry.name || key,
      author: entry.author || detail?.author || '', version: entry.version || detail?.version || '',
      description: detail?.description || '', missing: !detail,
      files: [...new Set((detail?.Rows || []).map(row => row.CurrentFile).filter(Boolean))]
    };
  });
  const catalog = [];
  for (const {fields} of database.documents) {
    const read = key => fields?.[key]?.stringValue || '';
    const name = read('name');
    if (!name) continue;
    const author = read('author'), version = read('version');
    const match = local.find(item => author && item.author.toLowerCase() === author.toLowerCase()
      && item.name.toLowerCase() === name.toLowerCase());
    if (match) match.catalog_version = version;
    catalog.push({name, author, version, description: read('description'),
      compatibility: read('compatibility'), local_version: match?.version,
      url: fields.files?.mapValue?.fields?.exmodz?.stringValue || '', readme: read('readmeURL')});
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

if (typeof module !== 'undefined') module.exports = {parseLibrary, sharedFiles};

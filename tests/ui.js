'use strict';
const {parseLibrary, sharedFiles} = require('../ui/pages/model');
function check(value,description) {
  if (!value) throw Error(description);
}
const extracted = {mods:[{fileName:'One',displayname:'Test One',author:'Sam',version:'1.0'},{fileName:'Two'}]};
const db = {documents:[{fields:{name:{stringValue:'Test One'},author:{stringValue:'Sam'},
  version:{stringValue:'1.2'},files:{mapValue:{fields:{exmodz:{stringValue:'https://github.com/example'}}}}}}]};
const library = parseLibrary(extracted,db,'Includes the following mods:\r\nTwo\r\nTest One\r\nMergeOption-Test\r\n',
  key=>({Rows:[{CurrentFile:key==='One'?'Items.json':'items.json'},{CurrentFile:'Items.json'}]}));
check(library.local[0].catalog_version==='1.2','Catalog match');
check(library.catalog[0].local_version==='1.0','Local match');
check(library.catalog[0].url==='https://github.com/example','EXMODZ metadata');
check(library.merged.length===3 && library.merged[0].key==='Two','Merge history order');
check(sharedFiles(library.local).length===1,'Shared file check');
check(sharedFiles([library.local[1]]).length===0,'No self-overlap');
check(parseLibrary(extracted,db,'',()=>null).local.every(item=>item.missing),'Missing EXMOD');
let rejected=false;
try {parseLibrary({mods:[{fileName:'../invalid'}]},db,'',()=>null);} catch {rejected=true;}
check(rejected,'Invalid path accepted');
console.log('Model checks passed.');

new Function(require('node:fs').readFileSync('ui/pages/app.js','utf8'));

const fs = require('node:fs');
const source = fs.readFileSync('ui/pages/app.js','utf8');
check(!/\b(?:confirm|alert|prompt)\s*\(/.test(source), 'Browser modal found');
const html = fs.readFileSync('ui/pages/index.html','utf8');
const bar = html.split('<main>')[0];
for (const control of ['<nav','id="search"','id="refresh"','id="close"','id="maximize"','id="minimize"'])
  check(bar.includes(control), 'Missing titlebar control '+control);
check(!html.includes('<header>'), 'Legacy header present');

check(!html.includes('<footer>'),'Legacy footer present');
check(html.indexOf('id="refresh"')<html.indexOf('id="game"'),'Incorrect control order');
check(!source.includes('toUpperCase(),button'),'Letter avatars present');

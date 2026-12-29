'use strict';
const {parseLibrary, sharedFiles} = require('./model');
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

const fs = require('node:fs');
const {join} = require('node:path');
const {toggle} = require('./packages');
const folder = fs.mkdtempSync(join(require('node:os').tmpdir(),'imm-test-'));
try {
  fs.writeFileSync(join(folder,'Example.pak'),'original');
  toggle(folder,'Example.pak');
  check(fs.readFileSync(join(folder,'Example.pak.disabled'),'utf8')==='original','Disable');
  toggle(folder,'Example.pak.disabled');
  fs.writeFileSync(join(folder,'Example.pak.disabled'),'other');
  fs.writeFileSync(join(folder,'Readme.txt'),'notes');
  for (const name of ['Example.pak','Readme.txt','../Example.pak']) {
    let refused=false;
    try {toggle(folder,name);} catch {refused=true;}
    check(refused,'Unexpected rename '+name);
  }
  check(fs.readFileSync(join(folder,'Example.pak.disabled'),'utf8')==='other','Destination overwritten');
  check(fs.readFileSync(join(folder,'Example.pak'),'utf8')==='original','Source modified');
  console.log('Package checks passed.');
} finally {
  fs.rmSync(folder,{recursive:true,force:true});
}

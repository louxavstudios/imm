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

const {compatibilityLabel,choices,latestCompatibility,filterCatalog}=require('../ui/pages/model');
const mods=[
  {name:'Z',author:'Ben',version:'1.10',compatibility:'264',downloads:{pak:'x'}},
  {name:'A',author:'alice',version:'1.2',compatibility:'W117',downloads:{exmodz:'x'}},
  {name:'B',author:'Alice',version:'1.12',compatibility:'w264',downloads:{pak:'x',exmod:'x'}},
  {name:'C',author:'Ben',version:'2',compatibility:'ALL',downloads:{}}
];
check(compatibilityLabel('W117')==='w117','Compatibility normalization');
check(choices(mods,'author').length===2,'Case-insensitive author options');
check(choices(mods,'compatibility').length===3,'Week grouping');
check(filterCatalog(mods,{author:'alice',compatibility:'w264',format:'EXMOD'})[0].name==='B','Combined filters');
check(filterCatalog(mods,{version:'1.2'}).length===1,'Version filter');
check(filterCatalog(mods,{},[{field:'version',direction:'desc'}]).map(x=>x.name).join(',')==='C,B,Z,A','Natural version sort');
check(!html.includes('id="notice"'),'Old notification label exists');
check(!html.includes('id="readme_dialog"'),'Embedded readme remains');
check(source.includes('markdown(body,result.text,result.source)'),'Inline readme absent');
check(choices(mods,'version').join(',')==='2,1.12,1.10,1.2','Versions newest first');
check(choices(mods,'compatibility').join(',')==='w264,w117,All','Compatibility newest first');
check(latestCompatibility(mods)==='w264','Latest compatibility');

check(filterCatalog(mods,{author:['alice','Ben'],format:['EXMODZ','EXMOD']}).map(x=>x.name).join(',')==='A,B','Multi-choice filters');
check(filterCatalog(mods,{},[{field:'author',direction:'asc'},{field:'version',direction:'desc'}]).map(x=>x.name).join(',')==='B,A,C,Z','Combined sort priorities');
check(filterCatalog(mods,{},[{field:'compatibility',direction:'desc'},{field:'version',direction:'desc'}]).map(x=>x.name).join(',')==='B,Z,A,C','Compatibility and version ordering');
check(!html.includes('id="sort"'),'General sort selector remains');

const {matchPackages,wrongCatalogFile}=require('../ui/pages/model');
const external={key:'More Drop Ship Slots',name:'More Drop Ship Slots'};
const wrong={name:'Eye Colors Expanded!',downloads:{pak:'https://github.com/x/y/More%20Drop%20Ship%20Slots_P.pak'}};
const installed=matchPackages({local:[external],catalog:[wrong],packages:[{name:'More Drop Ship Slots_P.pak.disabled'}]});
check(wrongCatalogFile(wrong)&&!wrong.installed&&external.installed,'Wrong catalog match');
check(installed[0].name==='More Drop Ship Slots_P.pak','External filename changed');
const {newerVersion,updatePlan}=require('../ui/pages/model');
check(newerVersion('v1.10','1.9')&&!newerVersion('1','1.0')&&!newerVersion('2','unknown'),'Numeric upgrade order');
const latest={name:'Mining',document_id:'mods/mining',version:'2.0',downloads:{pak:'https://github.com/a/b/Mining_v2.0_P.pak'}};
const pending={catalog:[latest],local:[],packages:[{name:'Mining_v1.9_P.pak.disabled'}]};
const [older]=matchPackages(pending);
check(updatePlan(older,pending).installed===pending.packages[0],'Versioned package match');
check(updatePlan(latest,pending).installed===pending.packages[0],'Catalog update');

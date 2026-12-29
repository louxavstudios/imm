'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const {randomBytes} = require('node:crypto');
const {execFile, spawn} = require('node:child_process');
const {promisify} = require('node:util');
const {toggle} = require('./packages');
const {parseLibrary} = require('./model');
const join = path.join;
const windows = process.env.SystemRoot || 'C:\\Windows';
const explorer = join(windows,'explorer.exe');
const powershell = join(windows,'System32','WindowsPowerShell','v1.0','powershell.exe');
const exe = 'IcarusModManager.exe';
const home = os.homedir();
const roots = [process.argv[2], process.env.IMM_HOME, __dirname, join(home,'OneDrive','Apps','Icarus Mod Manager'),
  join(home,'Apps','Icarus Mod Manager'), join(home,'Desktop','Icarus Mod Manager')].filter(Boolean);
const root = path.resolve(roots.find(dir => fs.existsSync(join(dir,exe))) || roots[0]);
if (!fs.existsSync(join(root,exe))) {
  console.error('Drag your Icarus Mod Manager folder onto Start.cmd.');
  process.exit(1);
}
const token = randomBytes(24).toString('hex');
let origin, busy = false;
function read(file) { return fs.readFileSync(join(root,file),'utf8').replace(/^\uFEFF/,''); }
function gameFolder() {
  const content = /^IcarusContent=(.+)$/im.exec(read('IcarusModManager.ini'))?.[1].trim();
  if (!content || !/^[a-z]:\\/i.test(content) || path.basename(content).toLowerCase() !== 'content')
    throw Error('Check the Icarus content folder in IMM.');
  return join(content,'Paks','mods');
}
function snapshot() {
  const warnings = [];
  function optional(file, fallback, json=true) {
    try {const value = read(file); return json ? JSON.parse(value) : value;}
    catch {warnings.push(file+' unavailable'); return fallback;}
  }
  const data = parseLibrary(optional('ExtractedMods.json',{mods:[]}),optional('mods.json',{documents:[]}),
    optional('LastMergedMods.txt','',false),key => optional(join('Extracted_Mods',key,key+'.EXMOD'),null));
  const packages = [];
  try {
    const dir = gameFolder();
    for (const entry of fs.readdirSync(dir,{withFileTypes:true})) {
      if (!entry.isFile() || !/\.pak(\.disabled)?$/i.test(entry.name)) continue;
      const info = fs.statSync(join(dir,entry.name));
      packages.push({name:entry.name, disabled:/\.disabled$/i.test(entry.name), size:info.size, modified:info.mtime});
    }
  } catch {warnings.push('Game mods folder unavailable');}
  return {...data,packages,warnings};
}
async function version() {
  const {stdout} = await promisify(execFile)(powershell,['-NoProfile','-NonInteractive','-Command',
    "(Get-Item -LiteralPath '.\\IcarusModManager.exe').VersionInfo.FileVersion"],{cwd:root,windowsHide:true});
  return stdout.trim().replace(/\.0$/,'');
}
async function checkUpdates() {
  const response = await fetch('https://raw.githubusercontent.com/Jimk72/Icarus-Mod-Manager-Beta/main/BetaInfo.json',
    {signal:AbortSignal.timeout(9000)});
  if (!response.ok) throw Error('Update feed unavailable.');
  const latest = (await response.json()).tools.find(tool => tool.name === 'Icarus Mod Manager Beta');
  if (!latest?.version) throw Error('Unknown update feed format.');
  return {latest:latest.version,notes:latest.description,installed:await version()};
}
function launch(program,args=[]) {
  return new Promise((resolve,reject) => {
    const child = spawn(program,args,{cwd:root,detached:true,stdio:'ignore',windowsHide:false});
    child.once('error',reject);
    child.once('spawn',()=>{child.unref();resolve({message:'Opened.'});});
  });
}
async function action(route,body) {
  if (route==='/library') return snapshot();
  if (route==='/version') return {installed:await version()};
  if (route==='/updates') return checkUpdates();
  if (route==='/toggle') return toggle(gameFolder(),body.name);
  if (route==='/manager') {
    const {stdout} = await promisify(execFile)(powershell,['-NoProfile','-NonInteractive','-Command',
      "if (Get-Process -Name IcarusModManager -ErrorAction SilentlyContinue) { 'running' }"],{windowsHide:true});
    if (stdout.trim()) throw Error('IMM is already running. Switch to its window.');
    return launch(join(root,exe));
  }
  if (route==='/game') return launch(explorer,['steam://rungameid/1149460']);
  if (route==='/folder') {
    const folder = body.key ? join(root,'Extracted_Mods',body.key) : gameFolder();
    if (body.key && !snapshot().local.some(item=>item.key===body.key)) throw Error('Unknown mod.');
    return launch(explorer,[folder]);
  }
  throw Error('Unknown action.');
}
const assets = new Map([['/','index.html'],['/app.js','app.js'],['/model.js','model.js'],['/style.css','style.css']]);
const server = http.createServer(async (req,res)=>{
  res.setHeader('Cache-Control','no-store');
  res.setHeader('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'");
  res.setHeader('X-Content-Type-Options','nosniff');
  if ('http://'+req.headers.host!==origin) return res.writeHead(403).end();
  if (req.method==='GET' && assets.has(req.url)) {
    const name=assets.get(req.url);
    res.setHeader('Content-Type',({'js':'text/javascript','css':'text/css','html':'text/html'})[name.split('.').pop()]+'; charset=utf-8');
    return res.end(fs.readFileSync(join(__dirname,name)));
  }
  if (req.method!=='POST' || req.headers.origin!==origin || req.headers['x-imm']!==token)
    return res.writeHead(403).end();
  res.setHeader('Content-Type','application/json');
  if (busy) return res.writeHead(409).end(JSON.stringify({error:'Another action is running.'}));
  busy=true;
  try {
    let raw='';
    for await (const chunk of req) {raw+=chunk;if(raw.length>4096) throw Error('Invalid request.');}
    res.end(JSON.stringify(await action(req.url,JSON.parse(raw))));
  } catch (error) {res.writeHead(400).end(JSON.stringify({error:error.message}));}
  finally {busy=false;}
});
server.listen(0,'127.0.0.1',()=>{
  origin='http://127.0.0.1:'+server.address().port;
  const url=origin+'/#'+token;
  console.log('IMM by Louxav Studio\n'+root+'\nKeep this window open. Press Ctrl+C to stop.\n'+url);
  launch(explorer,[url]).catch(()=>console.log('Open the address above in your browser.'));
});

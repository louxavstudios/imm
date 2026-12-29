'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');

async function testLayout() {
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    const page=await browser.newPage();
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.addInitScript(()=>{
      const mod={name:'Better mining',author:'Example',version:'2.0',fileName:'mining'};
      const fields=Object.fromEntries(Object.entries({...mod,description:'Mine with friends.'}).map(([key,stringValue])=>[key,{stringValue}]));
      const library={extracted:{mods:[mod]},database:{documents:[{fields}]},details:{mining:{}},packages:[],warnings:[],history:''};
      const config={mods:[{name:'Better mining',author:'Example',version:'1.0'},{name:'Missing mod',author:'B'}],options:[]};
      window.reports=[];
      window.invokeBridge=async req=>{
        if (req.action==='report') window.reports.push(req.text);
        return {result:req.action==='library'?library:req.action==='config'?
        (req.mode==='paste'?config:null):{status:'current',installed:'2.5.2',latest:'2.5.2'}};};
    });
    await page.goto(pathToFileURL(resolve('ui/pages/index.html')).href);
    await page.waitForSelector('.item');
    assert.equal(await page.locator('nav button').count(),2);
    for(const width of [1200,850,640]) {
      await page.setViewportSize({width,height:700});
      for(const tab of ['catalog','local']) {
        await page.click('[data-tab="'+tab+'"]');
        await page.waitForFunction(()=>[...document.querySelectorAll("img")].every(img=>img.complete && img.naturalWidth>0));
        assert(await page.evaluate(()=>{
          const box=selector=>document.querySelector(selector).getBoundingClientRect();
          return box('#left').right<box('aside').left && box('#close').right<=innerWidth+1 &&
            box('#refresh').right<=box('#game').left && document.body.scrollWidth<=innerWidth &&
            [...document.querySelectorAll('img')].every(img=>img.complete && img.naturalWidth>0);
        }), 'Panel, controls or thumbnail layout failed at '+width);
      }
    }
    await page.click('#share');
    await page.getByText('Paste from clipboard').click();
    await page.getByText('2 selected · 1 missing').waitFor();
    assert((await page.locator('aside').innerText()).includes('Local version 2.0'));
    await page.fill('#search','mining');
    assert.equal(await page.locator('nav [aria-pressed=true]').innerText(),'Browse Mods');
    await page.click('#help');
    assert(await page.isVisible('#choose'));
    await page.keyboard.press('Escape');
    assert(!(await page.isVisible('#choose')));
    assert(await page.evaluate(()=>document.querySelectorAll('#titlebar svg path').length===9 &&
      [...document.querySelectorAll('nav button')].every(el=>getComputedStyle(el).borderTopWidth==='0px')));
    assert.equal(await page.evaluate(()=>window.reports.length),0);
    for (const control of ['version','updates','mirror']) {
      await page.click('#help');
      await page.click('#'+control);
    }
    assert.deepEqual(await page.evaluate(()=>window.reports),[
      'Original IMM\nInstalled version 2.5.2','Original IMM 2.5.2 is up to date.','Louxav IMM 0.0.4 is up to date.'
    ]);
    assert.deepEqual(errors,[]);
    console.log('Two-panel UI, fallback artwork, sharing, search and Help passed at 1200, 850 and 640 px.');
  } finally {await browser.close();}
}
testLayout().catch(error=>{console.error(error);process.exitCode=1;});

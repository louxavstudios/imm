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
      const mod={name:'Better mining',author:'Example',version:'2.0',fileName:'mining',compatibility:'W264',readmeURL:'https://github.com/a/b/blob/main/README.md'};
      const fields=Object.fromEntries(Object.entries({...mod,description:'Mine with friends.'}).map(([key,stringValue])=>[key,{stringValue}]));
      const other=Object.fromEntries(Object.entries({name:'Other',author:'Another',version:'1.10',compatibility:'117'}).map(([key,stringValue])=>[key,{stringValue}]));
      fields.files={mapValue:{fields:{pak:{stringValue:'https://github.com/a/b'}}}};
      other.files={mapValue:{fields:{exmodz:{stringValue:'https://github.com/a/b'}}}};
      const library={extracted:{mods:[mod]},database:{documents:[{fields},{fields:other}]},details:{mining:{localReadme:true}},packages:[],warnings:[],history:''};
      const config={mods:[{name:'Better mining',author:'Example',version:'1.0'},{name:'Missing mod',author:'B'}],options:[]};
      window.reports=[];
      window.invokeBridge=async req=>{
        if (req.action==='report') window.reports.push(req.text);
        if (req.action==='readme') return {result:'fixture'};
        if (req.action==='readme_status') return {result:{text:'# Instructions\n\n**Steps**\n- Start\n\n<img src=x onerror=alert(1)>',source:'README.md'}};
        if (req.action==='manager') return {error:'IMM is already running. Switch to its window.'};
        return {result:req.action==='library'?library:req.action==='config'?
        (req.mode==='paste'?config:req.mode==='apply'?req.config:null):{status:'current',installed:'2.5.2',latest:'2.5.2'}};};
    });
    await page.goto(pathToFileURL(resolve('ui/pages/index.html')).href);
    await page.waitForSelector('.item');
    assert.equal(await page.locator('nav button').count(),2);
    assert.equal(await page.locator('#titlebar #filter_toggle').count(),0);
    assert.equal(await page.locator('#left > .toolbar > #filter_toggle').count(),1);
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
        assert.equal(await page.isVisible('#filter_toggle'),tab==='catalog');
        if (tab==='catalog') {
          const before=await page.locator('#items').boundingBox();
          await page.click('#filter_toggle');
          assert(await page.evaluate(()=>{
            const box=selector=>document.querySelector(selector).getBoundingClientRect();
            const button=box('#filter_toggle'), toolbar=box('#left .toolbar'), popup=box('#filters');
            return button.right<=toolbar.right && button.bottom<=toolbar.bottom &&
              popup.top>=button.bottom && popup.top<=button.bottom+8 &&
              popup.left>=0 && popup.right<=innerWidth && popup.bottom<=innerHeight;
          }), 'Filter anchor or popup bounds failed at '+width);
          assert.deepEqual(await page.locator('#items').boundingBox(),before);
          await page.keyboard.press('Escape');
          assert(!(await page.isVisible('#filters')));
          assert(await page.locator('#filter_toggle').evaluate(el=>document.activeElement===el));
        }
      }
    }
    await page.click('#share');
    await page.getByText('Paste from clipboard').click();
    await page.getByText('2 selected · 1 missing').waitFor();
    assert((await page.locator('aside').innerText()).includes('Local version 2.0'));
    await page.getByText('Apply selection').click();
    await page.waitForFunction(()=>window.reports.some(text=>text.startsWith('Selection saved.')));
    await page.click('#help');
    await page.click('#manager');
    await page.waitForFunction(()=>window.reports.some(text=>text.startsWith('IMM is already running')));
    await page.click('[data-tab="catalog"]');
    const panel_before=await page.locator('#items').boundingBox();
    await page.click('#filter_toggle');
    assert(await page.isVisible('#filters'));
    assert.equal(await page.locator('#filters details[open]').count(),0);
    assert.deepEqual(await page.locator('#items').boundingBox(),panel_before);
    assert(await page.locator('#filters').evaluate(menu=>menu.getBoundingClientRect().right<=innerWidth));
    for (const [category,value] of [['author','Example'],['version','2.0'],['compatibility','w264'],['format','PAK']]) {
      await page.locator('#category_'+category+' summary').click();
      await page.locator('#filter_'+category+' input[value="'+value+'"]').check();
      await page.locator('#category_'+category+' summary').click();
    }
    assert(await page.isVisible('#filters'));
    await page.keyboard.press('Escape');
    assert(!(await page.isVisible('#filters')));
    assert.equal(await page.locator('.item').count(),1);
    await page.waitForFunction(()=>document.querySelector('.item img')?.complete);
    assert.equal(await page.locator('.item img').evaluate(el=>getComputedStyle(el).objectFit),'cover');
    await page.getByRole('button',{name:'Readme',exact:true}).click();
    await page.locator('#readme_dialog[open] article h2').waitFor();
    assert((await page.locator('#readme_body').innerText()).includes('Instructions'));
    assert.equal(await page.locator('#readme_body img').count(),0);
    await page.keyboard.press('Escape');
    assert(!(await page.isVisible('#readme_dialog')));
    await page.click('#filter_toggle');
    await page.click('#reset_filters');
    await page.locator('#category_version summary').click();
    await page.click('#sort_version_asc');
    await page.locator('#category_author summary').click();
    await page.click('#sort_author_desc');
    assert((await page.locator('#category_version summary').innerText()).includes('Sort 1'));
    assert((await page.locator('#category_author summary').innerText()).includes('Sort 2'));
    assert((await page.locator('.item').first().innerText()).includes('Other'));
    await page.locator('#category_author').getByText('Make primary sort').click();
    assert((await page.locator('.item').first().innerText()).includes('Better mining'));
    await page.click('#reset_filters');
    await page.locator('#filter_author input[value="Example"]').check();
    await page.locator('#filter_author input[value="Another"]').check();
    assert.equal(await page.locator('.item').count(),2);
    await page.click('#reset_filters');
    await page.click('[data-tab="local"]');
    assert(!(await page.isVisible('#filter_toggle')));
    assert(!(await page.isVisible('#filters')));
    await page.fill('#search','mining');
    assert.equal(await page.locator('nav [aria-pressed=true]').innerText(),'Browse Mods');
    await page.click('#help');
    assert(await page.isVisible('#choose'));
    await page.keyboard.press('Escape');
    assert(!(await page.isVisible('#choose')));
    assert(await page.evaluate(()=>document.querySelectorAll('#titlebar svg path').length===9 &&
      [...document.querySelectorAll('nav button')].every(el=>getComputedStyle(el).borderTopWidth==='0px')));
    await page.evaluate(()=>window.reports.length=0);
    for (const control of ['version','updates','mirror']) {
      await page.click('#help');
      await page.click('#'+control);
    }
    assert.deepEqual(await page.evaluate(()=>window.reports),[
      'Original IMM\nInstalled version 2.5.2','Original IMM 2.5.2 is up to date.','Louxav IMM 0.0.8 is up to date.'
    ]);
    assert.deepEqual(errors,[]);
    console.log('Two-panel UI, fallback artwork, sharing, list-header collapsible multi-sort filters, readme and native reports passed at 1200, 850 and 640 px.');
  } finally {await browser.close();}
}
testLayout().catch(error=>{console.error(error);process.exitCode=1;});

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
      fields.files={mapValue:{fields:{pak:{stringValue:'https://github.com/a/b/releases/download/v1/mining.pak'}}}};
      other.files={mapValue:{fields:{exmodz:{stringValue:'https://github.com/a/b'}}}};
      const library={extracted:{mods:[{...mod,version:'1.9'}]},database:{documents:[{name:'mods/mining',fields},{fields:other}]},details:{mining:{localReadme:true}},packages:[],warnings:[],history:''};
      const config={mods:[{name:'Better mining',author:'Example',version:'1.0'},{name:'Missing mod',author:'B'}],options:[]};
      window.sound_events=[];
      window.Audio=class {
        constructor(url){this.url=url;}
        play(){window.sound_events.push(this.url);return Promise.resolve();}
        pause(){}
      };
      window.maps=[];
      window.tile=btoa(String.fromCharCode(0,248,0,0,0,0,0,0).repeat(16384));
      window.game_status='idle';
      window.reports=[];
      window.reader_calls=[];
      window._openModalNative=name=>{window.reader_calls.push(name);window.closeReader=window.__esd_resolveModal;};
      window.mod_requests=[];
      window.installed=[];
      window.download_result=null;
      window.invokeBridge=async req=>{
        if(req.action==='map_data'){
          window.maps.push(req.terrain);
          return {result:{size:2,token:'fixture',points:[['cave',.5,.5,12,'']]}};
        }
        if(req.action==='map_tile')return {result:window.tile};
        if(req.action==='balances') return {result:{accounts:['123'],names:{'123':'Pilot'},account:'123',values:{Credits:5,Exotic1:3,Exotic_Red:2,Biomass:4,Exotic_Uranium:8,Licence:1}}};
        if(req.action==='save_balances'){window.saved_wallet=req;return {result:'Saved'};}
        if(req.action==='item_favourite'){window.pins=req.on?[req.id]:[];return {result:true};}
        if(req.action==='items') return {result:{favourites:window.pins||[],items:{Concrete_Wall:'Concrete Wall',Wood:'Wood',Uranium_Raw:'Raw Uranium',Uranium_Rod:'Uranium Rod'}}};
        if(req.action==='give_item'){window.gift=req.item;window.amount=req.amount;return {result:{complete:true,message:'Added '+req.amount+' × Concrete Wall to your backpack.'}};}
        if(req.action==='sounds'){
          if(typeof req.muted==='boolean')window.muted=req.muted;
          return {result:!!window.muted};
        }
        if(req.action==='graphics'){
          if(req.operation!=='preview'){window.applied=req.operation==='apply';return {result:'Saved'};}
          return {result:{specs:{gpu:'RTX 4060',cpu:'Ryzen',ram:16,vram:8192,width:1920,height:1080,hz:60},changes:window.applied?[]:['Effects Medium to Low'],cap:60,backup:!!window.applied,running:false}};
        }
        if (req.action==='loader_status') return {result:{installed:false,upgrade:!!window.needs_update}};
        if (req.action==='setup_loader') {window.setup_requested=true;return {result:null};}
        if (req.action==='cheats') {
          if (window.loader_missing) return {result:{ready:false,installed:false,message:'Setup needed'}};
          if (req.toggle) window.checked_key=req.toggle;
          return {result:{ready:true,installed:true,message:'Connected',states:{[window.checked_key]:'on'}}};
        }
        if (req.action==='game_status') return {result:window.game_status};
        if (req.action==='game') return {result:'starting'};
        if (req.action==='stop_game') {window.game_status='idle';return {result:'stopping'};}
        if (req.action==='report') window.reports.push(req.text);
        if(req.action==='refresh_catalog'){window.catalog_checked=true;return {result:true};}
        if (req.action==='readme') {window.reader_calls.push(req.name);return {result:'fixture'};}
        if (req.action==='readme_end') {window.reader_calls.push(req.id);return {result:null};}
        if (req.action==='install_mod' || req.action==='install_saved') {
          window.mod_requests.push(req);
          window.installed=[{name:'mining.pak',origin:{id:'mods/mining',version:'1.8'},size:4096,modified:0,disabled:false}];
          return {result:'download_fixture'};
        }
        if (req.action==='download_status') return {result:'Installed mining.pak.'};
        if (req.action==='remove_package') {
          window.mod_requests.push(req);window.installed=[];
          return {result:'C:/Recovery/mining.pak'};
        }
        if (req.action==='readme_status') return {result:{text:'# Instructions\n\n**Steps**\n- Start\n\n<img src=x onerror=alert(1)>',source:'README.md'}};
        if (req.action==='can_open_manager') return {result:false};
        if (req.action==='manager') return {error:'IMM is already running. Switch to its window.'};
        return {result:req.action==='library'?{...library,packages:window.installed}:req.action==='config'?
        (req.mode==='paste'?config:req.mode==='apply'?req.config:null):{status:'current',installed:'2.5.2',latest:'2.5.2'}};};
    });
    const {readFileSync}=require('node:fs');
    for(const id of [100026,100027]){
      const bytes=readFileSync('audio/'+id+'.mp3').toString('base64');
      const duration=await page.evaluate(async encoded=>{
        const context=new OfflineAudioContext(1,44100,44100);
        const raw=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
        return (await context.decodeAudioData(raw.buffer)).duration;
      },bytes);
      assert(duration>0);
      console.log('Decoded sound',id,duration);
    }
    const entry=readFileSync('ui/pages/index.html','utf8');
    const library=readFileSync('ui/pages/Notification.js','utf8');
    const test_page=resolve('ui/pages/test-'+process.pid+'.html');
    require('node:fs').writeFileSync(test_page,entry.replace('import { Notification } from "./Notification.js";',()=>library),{flag:'wx'});
    try{await page.goto(pathToFileURL(test_page).href);}
    finally{require('node:fs').unlinkSync(test_page);}
    await page.waitForSelector('.item');
    assert.equal(await page.locator('nav button').count(),5);
    const selectedTab=()=>page.getAttribute('nav [aria-pressed=true]','data-tab');
    assert.deepEqual(await page.locator('.tab_key').allTextContents(),['Q','E']);
    for(const [key,expected] of [['q','cheats'],['e','catalog'],['e','installed'],['3','local'],['4','map'],['5','cheats'],['2','installed'],['1','catalog']]){
      await page.keyboard.press(key);
      assert.equal(await selectedTab(),expected);
    }
    await page.locator('nav button').nth(1).hover();
    await page.locator('nav button').nth(2).hover();
    assert(await page.evaluate(()=>document.querySelector('nav').classList.contains('hovering')));
    assert.equal(await selectedTab(),'catalog');
    await page.click('nav [data-tab=local]');
    await page.evaluate(()=>Promise.all(document.querySelector('nav').getAnimations({subtree:true}).map(a=>a.finished.catch(()=>{}))));
    assert(await page.evaluate(()=>{
      const tab=document.querySelector('nav [aria-pressed=true]');
      const highlight=getComputedStyle(tab.parentElement,'::before');
      return Math.abs(new DOMMatrix(highlight.transform).m41-tab.offsetLeft)<1&&Math.abs(parseFloat(highlight.width)-tab.offsetWidth)<1;
    }));
    await page.focus('#search');
    await page.keyboard.type('qe12345');
    assert.equal(await page.inputValue('#search'),'qe12345');
    await page.fill('#search','');
    const cheats_tab=page.locator('[data-tab="cheats"]');
    assert(await cheats_tab.isEnabled());
    await cheats_tab.click();
    assert(await page.isVisible('#trainer'));
    assert.equal(await page.locator('#switches button:enabled').count(),0);
    await page.waitForSelector('#setup_loader:enabled');
    await page.click('#setup_loader');
    await page.waitForFunction(()=>window.setup_requested);
    await page.evaluate(()=>window.needs_update=true);
    await page.waitForFunction(()=>document.querySelector('#setup_loader').textContent==='Update');
    assert.equal(await page.locator('#switches button:enabled').count(),0);
    assert(await page.evaluate(()=>window.sound_events.some(url=>url.endsWith('100026.mp3'))&&window.sound_events.some(url=>url.endsWith('100027.mp3'))));
    await page.click('[data-tab="map"]');
    assert(await page.isVisible('#map_surface'));
    await page.waitForSelector('#layers button');
    assert(await page.evaluate(()=>document.querySelector('#world_map').getContext('2d').getImageData(600,225,1,1).data[0]>150));
    await page.click('#map_in');
    assert.equal(await page.innerText('#map_fit'),'150%');
    await page.click('#layers_none');
    assert.equal(await page.locator('#layers [aria-pressed=true]').count(),0);
    await page.click('#layers_all');
    const maps=["","/styx","/prometheus","/elysium","/arcwood","/iceholm","/tecton","/holdfast","/everbark","/cactus","/arcticus","/frostfall","/aquatica-isle"];
    assert.equal(await page.locator('#terrain option').count(),maps.length);
    for (const [index,path] of maps.entries()) {
      await page.selectOption('#terrain',{index});
      assert.equal(await page.evaluate(()=>window.maps.at(-1)),path);
      assert.equal(await page.getAttribute('#map_link','href'),'https://pindrop.gg/icarus/map'+path);
    }
    await page.click('#reload_map');
    assert.equal(await page.evaluate(()=>window.maps.at(-1)),'/aquatica-isle');
    await page.click('[data-tab="catalog"]');
    assert.equal(await page.locator('.item').count(),1);
    assert((await page.locator('.item').first().innerText()).includes('Better mining'));
    assert.equal(await page.locator('#titlebar #filter_toggle').count(),0);
    assert.equal(await page.locator('#left > .toolbar > #filter_toggle').count(),1);
    for(const width of [1200,850,640]) {
      await page.setViewportSize({width,height:700});
      for(const tab of ['catalog','installed','local']) {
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
    assert(await page.isEnabled('#install_all'));
    assert(await page.evaluate(()=>document.querySelector('#install_all').previousElementSibling.id==='share'));
    assert(!(await page.isVisible('#uninstall_all')));
    await page.click('#share');
    assert(await page.isVisible('#import_zip'));
    assert(await page.isVisible('#export_zip'));
    await page.keyboard.press('Escape');
    assert(await page.evaluate(()=>window.catalog_checked));
    assert(await page.isVisible('aside .mod_update'));
    assert(await page.getByText('Remove from library',{exact:true}).isVisible());
    assert(await page.getByText('Install to game',{exact:true}).isVisible());
    await page.click('#help');
    assert(!(await page.isVisible('#manager')));
    await page.click('[data-tab="catalog"]');
    assert(await page.getByText('Add to library',{exact:true}).isVisible());
    const panel_before=await page.locator('#items').boundingBox();
    await page.locator('.star').first().click();
    await page.waitForSelector('.star[aria-pressed=true]');
    await page.click('#favourites');
    assert.equal(await page.locator('.item').count(),1);
    await page.click('#favourites');
    assert.equal(await page.getByText('Add to library',{exact:true}).getAttribute('title'),'Add the mod to your library for later use');
    await page.click('#filter_toggle');
    assert(await page.isVisible('#filters'));
    assert.equal(await page.locator('#filters details[open]').count(),0);
    assert.equal(await page.locator('.sort_buttons').count(),0);
    assert.deepEqual(await page.locator('#filter_compatibility input').evaluateAll(inputs=>inputs.map(input=>input.value)),['w264','w117']);
    assert(await page.locator('#filter_compatibility input[value="w264"]').isChecked());
    assert.equal(await page.locator('#filters summary button,#filters input[type=search]').count(),0);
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
    await page.waitForSelector('aside .inline_readme h2');
    assert.deepEqual(await page.evaluate(()=>window.reader_calls),['Better mining']);
    assert.equal(await page.locator('aside .inline_readme img').count(),0);
    await page.getByRole('button',{name:'Back to details'}).click();
    assert(await page.isVisible('aside .mod_update'));
    await page.click('#filter_toggle');
    await page.click('#reset_filters');
    await page.locator('#category_compatibility .category_label').click();
    await page.locator('#category_compatibility').getByText('Clear selection').click();
    assert.equal(await page.locator('.item').count(),2);
    await page.keyboard.press('Escape');
    const hover_row=page.locator('.catalog_row:has(.item[aria-pressed=false])').first();
    for (const target of ['.item','.star']) {
      await hover_row.locator(target).hover();
      await hover_row.evaluate(async row=>Promise.all(row.getAnimations().map(animation=>animation.finished)));
      assert(await hover_row.evaluate(row=>{
        const background=el=>getComputedStyle(el).backgroundColor;
        return getComputedStyle(row,'::before').backgroundColor!=='rgba(0, 0, 0, 0)' &&
          [...row.children].every(el=>background(el)==='rgba(0, 0, 0, 0)');
      }), 'Hover background must cover both the mod and its star');
    }
    await page.click('#filter_toggle');
    await page.click('#reset_filters');
    assert.equal(await page.locator('.item').count(),1);
    await page.keyboard.press('Escape');
    await page.getByRole('button',{name:'Install to game',exact:true}).click();
    await page.waitForFunction(()=>window.reports.some(text=>text.startsWith('Installed mining.pak')));
    assert(await page.getByText('Remove from game',{exact:true}).isVisible());
    await page.click('[data-tab="local"]');
    assert(await page.getByText('Remove from game',{exact:true}).isVisible());
    assert.equal(await page.locator('.item').count(),1);
    await page.click('[data-tab="installed"]');
    assert(!(await page.isVisible('#filter_toggle')));
    assert(!(await page.isVisible('#filters')));
    assert(await page.isEnabled('#uninstall_all'));
    assert(!(await page.isVisible('#install_all')));
    await page.locator('.item').filter({hasText:'Installed'}).click();
    assert(await page.isVisible('aside .mod_update'));
    await page.getByRole('button',{name:'Remove from game'}).click();
    await page.waitForFunction(()=>window.reports.some(text=>text.startsWith('Removed mining.pak')));
    assert.equal(await page.locator('.item').filter({hasText:'Installed'}).count(),0);
    await page.fill('#search','mining');
    assert.equal(await page.locator('nav [aria-pressed=true]').textContent(),'Browse Mods');
    await page.click('#help');
    assert(await page.isVisible('#choose'));
    await page.keyboard.press('Escape');
    assert(!(await page.isVisible('#choose')));
    assert(await page.evaluate(()=>document.querySelectorAll('#titlebar svg path').length===13 &&
      [...document.querySelectorAll('nav button')].every(el=>getComputedStyle(el).borderTopWidth==='0px')));
    await page.click('#help + #settings');
    await page.waitForSelector('#auto_graphics:enabled');
    const before_shortcut=await selectedTab();
    await page.keyboard.press('e');
    assert.equal(await selectedTab(),before_shortcut);
    assert.equal(await page.locator('#game_settings .setting_row').count(),2);
    assert((await page.getAttribute('#graphics_label + small','id'))==='graphics_status');
    await page.click('#mute_sounds');
    await page.waitForFunction(()=>window.muted);
    await page.evaluate(()=>window.sound_events=[]);
    await page.click('#auto_graphics');
    await page.waitForSelector('#restore_graphics:enabled');
    assert.equal(await page.evaluate(()=>window.sound_events.length),0);
    await page.click('#mute_sounds');
    await page.waitForFunction(()=>!window.muted);
    await page.click('#restore_graphics');
    await page.waitForSelector('#auto_graphics:enabled');
    await page.keyboard.press('Escape');
    assert(!(await page.isVisible('#game_settings')));
    await page.evaluate(()=>window.reports.length=0);
    for (const control of ['version','updates','mirror']) {
      await page.click('#help');
      await page.click('#'+control);
    }
    assert.deepEqual(await page.evaluate(()=>window.reports),[
      'Original IMM\nInstalled version 2.5.2','Original IMM 2.5.2 is up to date.','Louxav IMM 0.0.44 is up to date.'
    ]);
    await page.setViewportSize({width:1200,height:700});
    await page.click('#game');
    assert(await page.isDisabled('#game'));
    assert.equal(await page.locator('#game span').innerText(),'Launching...');
    await page.evaluate(()=>window.game_status='running');
    await page.waitForSelector('#game[data-state=running]');
    assert.equal(await page.locator('#game span').innerText(),'Stop Icarus');
    await cheats_tab.click();
    assert(await page.isVisible('#trainer a + #setup_loader'));
    await page.waitForSelector('#setup_loader:disabled');
    assert.equal(await page.innerText('#setup_loader'),'Active');
    assert(await page.evaluate(()=>[...document.querySelectorAll('.tool_head span,.field_notes strong')].every(node=>{
      const style=getComputedStyle(node);
      return style.letterSpacing==='normal' && style.textTransform==='none';
    })));
    await page.evaluate(()=>window.loader_missing=true);
    await page.waitForSelector('#setup_loader:enabled');
    assert.equal(await page.innerText('#setup_loader'),'Setup');
    await page.evaluate(()=>window.loader_missing=false);
    await page.waitForSelector('#setup_loader:disabled');
    assert(await page.evaluate(()=>document.querySelector('#trainer').clientWidth>innerWidth*0.9));
    assert.equal(await page.locator('#switches [role=switch]').count(),7);
    assert(await page.getByRole('switch',{name:'Free Upgrades'}).isVisible());
    assert(await page.getByRole('switch',{name:'Disable Storms'}).isVisible());
    assert.equal(await page.getByRole('switch',{name:'Unlimited Durability'}).count(),0);
    assert(await page.getByRole('switch',{name:'Unlimited Carry'}).isVisible());
    assert(!(await page.getByRole('switch',{name:'Allow cheats for server clients'}).isVisible()));
    assert(await page.evaluate(()=>document.querySelector('#cheat_settings_button').nextElementSibling.id==='wallet_profile'));
    await page.click('#cheat_settings_button');
    const settings=page.getByRole('dialog',{name:'Cheat settings'});
    assert(await settings.isVisible());
    const guest_switch=settings.getByRole('switch',{name:'Allow cheats for server clients'});
    assert.equal(await guest_switch.getAttribute('title'),'Allow your friends in the server to use cheats. Only for hosts.');
    await guest_switch.click();
    await page.waitForFunction(()=>window.checked_key==='guests');
    await page.keyboard.press('Escape');
    assert(!(await settings.isVisible()));
    await page.getByText('Search Item',{exact:true}).click();
    const pin=page.locator('#item_menu .gift_row').filter({hasText:'Uranium Rod'}).locator('.star');
    await pin.click();
    await page.waitForSelector('#item_menu .gift_row:first-child .star[aria-pressed=true]');
    assert(!(await page.evaluate(()=>window.gift)));
    await page.getByText('Search Item',{exact:true}).click();
    await page.getByText('Search Item',{exact:true}).click();
    await page.fill('#item_menu input','uranium');
    await page.waitForSelector('#item_menu .gift_row:first-child .star[aria-pressed=true]');
    await pin.click();
    await page.waitForSelector('#item_menu .gift_row:first-child .star[aria-pressed=false]');
    for(const [query,key] of [['uranium ore','Raw Uranium'],['uranium rods','Uranium Rod'],['Concrete_Wall','Concrete Wall'],['concrete walls','Concrete Wall']]){
      await page.fill('#item_menu input',query);
      await page.waitForSelector('#item_menu button');
      assert.equal(await page.locator('#item_menu button').first().innerText(),key);
    }
    const item_input=page.locator('#item_menu > input');
    await item_input.fill('noresults');
    await item_input.press('Enter');
    assert(await item_input.evaluate(node=>node===document.activeElement));
    await item_input.fill('');
    await item_input.pressSequentially('ws');
    assert.equal(await item_input.inputValue(),'ws');
    await item_input.fill('uranium');
    await item_input.press('Enter');
    const focused=()=>page.locator('#item_menu .gift_row > button:focus').innerText();
    assert.equal(await focused(),'Raw Uranium');
    assert.equal(await page.locator('#item_menu .gift_row:focus-within').evaluate(row=>getComputedStyle(row).boxShadow),'none');
    for(const key of ['ArrowDown','ArrowUp','s','w']){
      await page.keyboard.press(key);
      assert.equal(await focused(),['ArrowDown','s'].includes(key)?'Uranium Rod':'Raw Uranium');
    }
    await page.keyboard.press('ArrowUp');
    assert(await item_input.evaluate(node=>node===document.activeElement));
    await item_input.fill('concrete');
    await item_input.press('Enter');
    assert.equal(await focused(),'Concrete Wall');
    await page.keyboard.press('Enter');
    const quantity=page.locator('#item_menu form input');
    assert(await quantity.evaluate(node=>node===document.activeElement));
    await quantity.press('Escape');
    assert(!(await page.evaluate(()=>window.gift)));
    await page.locator('#item_menu button').first().click();
    await quantity.fill('0');
    await quantity.press('Enter');
    assert(!(await page.evaluate(()=>window.gift)));
    await quantity.fill('12');
    await quantity.press('Enter');
    await page.waitForFunction(()=>window.gift==='Concrete_Wall'&&window.amount===12);
    await page.waitForSelector('#通知容器 button');
    assert((await page.innerText('#通知容器')).includes('12 × Concrete Wall'));
    assert.deepEqual(await page.evaluate(()=>{
      const container=getComputedStyle(document.querySelector('#通知容器'));
      const card=getComputedStyle(document.querySelector('#通知容器>div'));
      const close=getComputedStyle(document.querySelector('#通知容器 svg'));
      return [container.width,container.right,container.bottom,card.borderLeftWidth,card.borderLeftColor,
        card.borderRadius,card.minHeight,card.padding,close.width,close.height,close.fill];
    }),['200px','10px','10px','6px','rgb(255, 255, 255)','0px','50px','4px 6px','16px','16px','rgb(227, 227, 227)']);
    await page.click('#通知容器 button');
    assert.equal(await page.locator('#通知容器>div').count(),0);
    assert.equal(await page.locator('.balance').count(),6);
    await page.click('#wallet_profile');
    assert.equal(await page.getByText('Pilot',{exact:true}).getAttribute('title'),'123');
    await page.getByText('Cheat Legendary License').click();
    assert.equal(await page.locator('.balance:visible').count(),1);
    await page.getByText('Cheat Workshop Currency').click();
    assert.equal(await page.locator('.balance:visible').count(),5);
    await page.locator('.balance:visible').first().click();
    await page.fill('.amount','240');
    await page.press('.amount','Enter');
    assert.equal(await page.locator('.queued').count(),1);
    assert(!(await page.evaluate(()=>window.saved_wallet)));
    await page.getByRole('switch',{name:'Free Build'}).click();
    await page.waitForSelector('#switches [role=switch][aria-checked=true]');
    await page.click('#game');
    await page.waitForSelector('#game[data-state=idle]');
    assert(await cheats_tab.isEnabled());
    assert(await page.isVisible('#trainer'));
    assert.equal(await page.locator('#switches button:enabled').count(),0);
    await page.waitForFunction(()=>window.saved_wallet);
    assert.deepEqual(await page.evaluate(()=>window.saved_wallet.changes),{Credits:240});
    assert.deepEqual(errors,[]);
    // Exercise the exact modal template and renderer that the EDK builder embeds.
    const fs=require('node:fs');
    const template=fs.readFileSync('ui/modals/readme.html','utf8').replace('/* IMM_MARKDOWN */',fs.readFileSync('ui/pages/readme.js','utf8'));
    const part=name=>template.match(new RegExp('<'+name+'(?: [^>]*)?>([\\s\\S]*?)</'+name+'>'))[1];
    const reader=await browser.newPage({viewport:{width:760,height:580}});
    await reader.setContent('<style>*{box-sizing:border-box;margin:0;padding:0}html,body{height:100%}.esd-tb-wrap{height:52px}.esd-body{position:absolute;inset:52px 0 0}</style><div class="esd-tb-wrap">'+part('titlebar')+'</div><div class="esd-body">'+part('content')+'</div>');
    await reader.evaluate(()=>{
      window.closed_reader=false;
      window.closeModal=()=>{window.closed_reader=true;};
      window.invokeBridge=async req=>({result:req.action==='readme_window'?{id:'fixture',name:'Better mining'}:{text:'# Instructions\n\n**Steps**\n- Start\n\n<img src=x onerror=alert(1)>',source:'README.md'}});
    });
    await reader.addScriptTag({content:part('script')});
    await reader.locator('#readme_body h2').waitFor();
    assert.equal(await reader.locator('#readme_title').innerText(),'Better mining');
    assert((await reader.locator('#readme_body').innerText()).includes('Instructions'));
    assert.equal(await reader.locator('#readme_body img').count(),0);
    await reader.click('#readme_close');
    assert(await reader.evaluate(()=>window.closed_reader));
    await reader.close();
    console.log('Two-panel UI, fallback artwork, sharing, latest compatibility, simplified filters, game states, native readme template, mod actions and native reports passed at 1200, 850 and 640 px.');
  } finally {await browser.close();}
}
testLayout().catch(error=>{console.error(error);process.exitCode=1;});

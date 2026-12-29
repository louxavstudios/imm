'use strict';
const fs = require('node:fs');
const {join} = require('node:path');
function toggle(folder,name) {
  const file = fs.readdirSync(folder,{withFileTypes:true}).find(entry => entry.isFile() && entry.name===name);
  if (!file || !/\.pak(\.disabled)?$/i.test(name)) throw Error('Package changed. Refresh first.');
  const target = /\.disabled$/i.test(name) ? name.slice(0,-9) : name+'.disabled';
  // Hard-link first so an existing destination can never be overwritten.
  fs.linkSync(join(folder,name),join(folder,target));
  try {fs.unlinkSync(join(folder,name));}
  catch {throw Error('Both filenames remain. Close Icarus and inspect the mods folder.');}
  return {message:'Renamed to '+target};
}

module.exports = {toggle};

// SPDX-License-Identifier: GPL-2.0-only
'use strict';
const rtlBackend = window.rtlBackend || null;
const machine = /(?:128|rtl)\.html$/.test(location.pathname) || new URLSearchParams(location.search).get('ram')==='128' ? '128K' : '512K';
const $ = id => document.getElementById(id);
// Keep the last guest frame readable between SDL renders. Otherwise WebGL may
// discard it and a menu probe would mistake that transient blank for a game.
const nativeCanvasContext=$('canvas').getContext.bind($('canvas'));
$('canvas').getContext=(type,options)=>nativeCanvasContext(type,
  /^(webgl2?|experimental-webgl)$/.test(type)?{...options,preserveDrawingBuffer:true}:options);
let loading = false;
let running = false, ready = false, diskName = 'Macintosh-working.dsk';
let defaultRom = null;
const workingDisks = [];
let diskSerial = 0;
// The hidden disk select can be restored by the browser to the last game the
// player chose. That game must not become the startup disk. Only the catalog
// default, or an explicit - Boot pick, is stored here.
let pinnedStartup='';
function showReady() {
  const option=$('library').selectedOptions[0]; $('boot-disk').textContent=option && option.value ? option.textContent : 'Choose a boot disk from Disks';
  if (ready && !running) $('status').textContent = defaultRom
    ? ($('library').value ? 'Ready. ROM and boot disk selected. Click Start Macintosh.' : 'Ready. Your local ROM is loaded. Choose a boot disk, then start.')
    : 'Ready. Choose a ROM and a boot disk, then start.';
}
const defaultRomLoaded = (async () => {
  if(rtlBackend)return;
  try {
    const response = await fetch('local-default.rom', {cache: 'no-store'});
    if (!response.ok) throw Error('No local ROM');
    const bytes = new Uint8Array(await response.arrayBuffer());
    if (bytes.length !== 65536) throw Error('Invalid local ROM');
    defaultRom = bytes;
    $('rom-default').textContent = 'Original Macintosh ROM loaded automatically.';
  } catch (_) {
    $('rom-default').textContent = 'Choose your 64 KiB ROM file';
    $('custom-files').open = true;
  }
  showReady();
})();
// The FPGA menu stores the game name in the floppy and adds " - Boot".
// Show that same phrase here. Catalogue labels still end in " BOOT".
function menuLabel(label, boot) {
  let name = String(label||'');
  if (name.endsWith(' BOOT')) name = name.slice(0, -5);
  if (boot && !name.endsWith(' - Boot')) name += ' - Boot';
  return name;
}
function sortDiskOptions() {
  const selected=$('library').value;
  const blank=[], named=[];
  for (const option of [...$('library').options]) (option.value?named:blank).push(option);
  // Ordinary disks first, then boot disks. Each group stays alphabetical.
  const rank=option=>option.dataset.boot==='1'?1:0;
  named.sort((a,b)=>rank(a)-rank(b) || (a.dataset.name||a.textContent).localeCompare(b.dataset.name||b.textContent, undefined, {sensitivity:'base'}));
  $('library').replaceChildren(...blank, ...named);
  if ([...$('library').options].some(option=>option.value===selected)) $('library').value=selected;
}
async function loadLibrary(initial=false) {
  try {
    if(rtlBackend){
      const state=await rtlBackend.status();
      const selected=$('library').value; $('library').replaceChildren();workingDisks.length=0;
      for(const disk of state.disks){const option=document.createElement('option');option.value='rtl:'+disk.index;option.dataset.boot=disk.boot?'1':'';option.dataset.name=menuLabel(disk.name, disk.boot);option.textContent=option.dataset.name;$('library').append(option);workingDisks.push({...disk,key:'library:'+option.value,path:option.value,boot:disk.drive===0});}
      if([...$('library').options].some(o=>o.value===selected))$('library').value=selected;
      refreshDrives();return;
    }
    const response=await fetch('local-library.json',{cache:'no-store'});
    if (!response.ok) throw Error('No local disk library');
    const catalog=await response.json(), selected=$('library').value;
    for (const disk of catalog.disks) {
      let option=[...$('library').options].find(o=>o.value===disk.url);
      if (!option) { option=document.createElement('option'); option.value=disk.url; $('library').append(option); }
      option.dataset.boot=disk.boot?'1':''; option.dataset.home=disk.id===catalog.default?'1':'';
      // nosave marks boot games whose loader breaks on a mid-boot drive-2 insert.
      option.dataset.nosave=disk.nosave?'1':'';
      option.dataset.companion=disk.companion||'';
      option.dataset.save=(disk.label==='Save Games' || String(disk.id).includes('save-games'))?'1':'';
      option.dataset.name=menuLabel(disk.label, disk.boot);
      option.textContent=option.dataset.name;
      if (initial && disk.id===catalog.default) option.selected=true;
    }
    sortDiskOptions();
    // A boot pick reloads once onto that disk. The key is consumed here so the
    // next reload, after the player leaves the game, starts Write & Paint.
    // A Disks → BOOT pick reloads onto that disk, including a file that was
    // not marked - Boot. The file itself is restored in selectedDisk.
    const pendingBoot=sessionStorage.getItem('boot-disk');
    if (pendingBoot) {
      sessionStorage.removeItem('boot-disk');
      let option=[...$('library').options].find(o=>o.value===pendingBoot);
      if (!option && pendingBoot.startsWith('file:')) {
        option=document.createElement('option'); option.value=pendingBoot; $('library').append(option);
        option.dataset.name=menuLabel(sessionStorage.getItem('loaded-boot-name')||'Loaded disk', true);
      }
      if (option) { option.dataset.boot='1'; if (option.dataset.name) option.textContent=option.dataset.name; $('library').value=pendingBoot; }
    }
    if (!initial && selected) $('library').value=selected;
    if (!$('library').value && catalog.disks.length) $('library').selectedIndex=1;
    // Opening Disks later selects a game to insert. That choice must not
    // replace the disk this page is allowed to boot.
    if (initial) pinnedStartup=$('library').value;
  } catch (_) { if (initial) $('custom-files').open=true; }
  showReady();
}
const diskLibraryLoaded=loadLibrary(true);
$('machine').onchange = () => { if (!running) location.href = $('machine').value === '512' ? '512.html' : 'index.html'; };
$('library').onchange = () => { $('disk').value = ''; showReady(); refreshDrives(); };
$('disk').onchange = () => { $('error-panel').hidden=true; if (running) $('change').onclick(); else autoBoot(); };
$('rom').onchange = () => { $('error-panel').hidden=true; if (!running) autoBoot(); };
var Module = {
  canvas: $('canvas'), noInitialRun: true,
  print: text => console.log(text),
  printErr: text => console.warn(text),
  onRuntimeInitialized() { ready = true; $('start').disabled = false; showReady(); autoBoot(); },
  onAbort(message) { showError('Emulator stopped: ' + message); }
};

async function selectedDisk() {
  if(rtlBackend){const disk=currentDisk();if(!disk)throw Error('Wait for the RTL card catalogue.');return disk;}
  const file = $('disk').files[0];
  const key = file ? 'file:'+file.name+':'+file.size+':'+file.lastModified : ($('library').value.startsWith('file:') ? $('library').value : 'library:'+$('library').value);
  const existing = workingDisks.find(d => d.key === key);
  if (existing) return existing;
  let bytes, name;
  if (file) { bytes = new Uint8Array(await file.arrayBuffer()); name = file.name; }
  else if (key.startsWith('file:')) {
    const saved=sessionStorage.getItem('loaded-boot-bytes');
    if (!saved) throw Error('Choose a software disk or disk file.');
    bytes=base64ToBytes(saved); name=sessionStorage.getItem('loaded-boot-name')||'Loaded disk';
  } else {
    if (!$('library').value) throw Error('Choose a software disk or disk file.');
    const response = await fetch($('library').value, {cache:'no-store'});
    if (!response.ok) throw Error('Selected disk is unavailable. Choose a disk file.');
    bytes = new Uint8Array(await response.arrayBuffer());
    name = $('library').selectedOptions[0].dataset.name || $('library').selectedOptions[0].textContent;
  }
  if (bytes.length !== 409600 && bytes.length !== 819200) throw Error('Use a raw 400K or 800K disk image.');
  const disk = {key, name, path:'/working-'+(++diskSerial)+'.dsk', bytes};
  Module.FS.writeFile(disk.path, bytes);
  workingDisks.push(disk);
  if (file) { const option=document.createElement('option'); option.value=key; option.textContent=name; option.dataset.name=name; $('library').append(option); $('library').value=key; $('disk').value=''; }
  const option = document.createElement('option'); option.value = disk.path;
  $('working').append(option); $('working').value = disk.path;
  return disk;
}
function driveOf(disk) { if(rtlBackend)return rtlBackend.driveOf(disk.index); return Module.ccall('BrowserDiskDrive','number',['string'],[disk.path]); }
function currentDisk() {
  const value=$('library').value;
  return workingDisks.find(d=>d.key===(value.startsWith('file:')?value:'library:'+value));
}
function refreshDrives() {
  if (!running) return;
  for (const option of $('library').options) {
    if (!option.dataset.name) option.dataset.name=option.textContent;
    const disk=workingDisks.find(d=>d.key===(option.value.startsWith('file:')?option.value:'library:'+option.value));
    const drive=disk?driveOf(disk):-1;
    // Keep the Boot marker. refresh would otherwise hide it, and a boot pick
    // restarts the Mac instead of using the free drive.
    option.textContent=option.dataset.name;
  }
  const disk=currentDisk(), drive=disk?driveOf(disk):-1;
  $('working').value=disk?disk.path:'';
  $('save').disabled=!disk;
  $('change').textContent=drive>=0?'Already inserted':disk?'Reinsert':'Insert';
  $('change').disabled=loading || drive>=0;
  if ($('disk').files[0]) { $('change').textContent='Insert file'; $('change').disabled=loading; }
  const boot=workingDisks.find(d=>d.boot);
  const other=workingDisks.find(d=>!d.boot && driveOf(d)>=0);
  $('drive-status').textContent='Boot: '+(boot?boot.name:'—')+' · Software: '+(other?other.name:'empty');
}
async function insertWorking(disk) {
  if(rtlBackend){await rtlBackend.insert(disk.index);await loadLibrary();$('canvas').focus();return;}
  $('working').value = disk.path;
  const result = Module.ccall('BrowserInsertDisk','number',['string'],[disk.path]);
  if (result < 0) throw Error('Both drives are occupied. Quit the game, then select the software disk in Finder and choose File → Eject. Keep the boot disk inserted.');
  refreshDrives();
  $('status').textContent = disk.name+' inserted in drive '+(result+1)+'. Open its disk icon in Finder. Macintosh keeps running.';
  $('canvas').focus();
}

$('start').onclick = async () => {
  try {
    if (!ready || running || loading) return;
    loading = true; $('start').disabled = true;
    if(rtlBackend){await rtlBackend.start($('canvas'));running=true;$('boot-overlay').hidden=true;$('start').hidden=true;$('status').textContent='';await loadLibrary();return;}
    await diskLibraryLoaded;
    // Ignore a restored menu choice. Chessmaster stays an ordinary disk.
    if (pinnedStartup) $('library').value=pinnedStartup;
    const romFile = $('rom').files[0], diskFile = $('disk').files[0];
    if (!diskFile && !$('library').value) throw Error('Choose a boot disk.');
    if (!romFile) await defaultRomLoaded;
    const rom = romFile ? new Uint8Array(await romFile.arrayBuffer()) : defaultRom;
    if (!rom) throw Error('Choose a 64 KiB Macintosh ROM file.');
    if (rom.length !== 65536) throw Error('Use a64 KiB original Macintosh ROM.');
    const disk = await selectedDisk(); disk.boot=true;
    Module.FS.writeFile('/Mac128K.ROM', rom);
    running = true;
    $('start').disabled = true; $('rom').disabled = true; $('machine').disabled = true;
    $('boot-overlay').hidden=true; $('session-controls').hidden = false; $('start').hidden=true; $('machine-label').hidden=true; $('model-label').hidden=false;
    $('save').disabled = false; $('change').disabled = false;
    $('status').textContent = '';
    $('canvas').focus();
    Module.callMain(['--rom', '/Mac128K.ROM', disk.path]);
    refreshDrives();
    // Save Games is only for a disk that actually boots a game. A refresh keeps
    // game-boot in this tab after that one-shot boot disk was already used, and
    // mounting Save Games then fills drive 2 while Finder still shows only
    // Write & Paint. A normal game then has no free drive.
    if ($('library').selectedOptions[0] && $('library').selectedOptions[0].dataset.boot==='1') scheduleSaveDisk();
    else sessionStorage.removeItem('game-boot');
  } catch (error) { showError(error.message); }
  finally { loading = false; if (!running) $('start').disabled = !ready; }
};
$('save').onclick = async () => {
  const disk = currentDisk();
  if (!disk) return;
  let bytes;try{bytes=rtlBackend?await rtlBackend.download(disk.index):Module.FS.readFile(disk.path);}catch(error){showError(error.message);return;}
  const diskName = disk.name.replace(/\.(dsk|img)$/i, '') + '-working.dsk';
  const url = URL.createObjectURL(new Blob([bytes], {type:'application/octet-stream'}));
  const link = document.createElement('a'); link.href = url; link.download = diskName; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  $('status').textContent = 'Downloaded working disk. Keep it to resume your saved Mac files.';
};
$('change').onclick = async () => {
  if (!running || loading) return;
  // A "- Boot" pick must restart the Macintosh, exactly like choosing it from
  // the Disks menu. Inserting it into the running system launches its game
  // under the wrong System (Fokker Triplane bombs ID=03).
  const bootOption=$('library').selectedOptions[0];
  if (bootOption && bootOption.dataset.boot && bootOption.value) { restartMacintosh(bootOption.value); return; }
  loading = true; $('change').disabled = true;
  try { await insertWorking(await selectedDisk()); }
  catch (error) { showError(error.message); refreshDrives(); }
  finally { loading = false; refreshDrives(); }
};
$('reinsert').onclick = async () => {
  try { await insertWorking(workingDisks.find(d => d.path === $('working').value)); }
  catch (error) { showError(error.message); }
};
$('working').onchange = refreshDrives;
setInterval(refreshDrives, 1000);
$('canvas').onclick = () => $('canvas').focus();
// A boot restart and the return to Finder reload this page on purpose.
// That must not raise the browser's "leave site" prompt.
let navigating=false;
window.addEventListener('beforeunload', event => { if (running && !navigating) { event.preventDefault(); event.returnValue = ''; } });
function restartMacintosh(bootUrl) {
  stashSaveDisk();
  // A loaded file stays in this tab only. Drop it when the next startup disk
  // is a catalogue disk, or when returning to Finder.
  if (!bootUrl || !String(bootUrl).startsWith('file:')) { sessionStorage.removeItem('loaded-boot-bytes'); sessionStorage.removeItem('loaded-boot-name'); }
  if (bootUrl) { sessionStorage.setItem('boot-disk', bootUrl); sessionStorage.setItem('game-boot','1'); }
  else { sessionStorage.removeItem('boot-disk'); sessionStorage.removeItem('game-boot'); }
  navigating=true; location.reload();
}
// The blank Save Games image is one 400K disk. Keep the working copy in this
// tab so a later boot game still has the saved games.
const saveDiskStorage='save-games-bytes';
function bytesToBase64(bytes) {
  let text='';
  for (let i=0;i<bytes.length;i+=8192) text+=String.fromCharCode.apply(null, bytes.subarray(i, Math.min(i+8192, bytes.length)));
  return btoa(text);
}
function base64ToBytes(text) {
  const raw=atob(text), bytes=new Uint8Array(raw.length);
  for (let i=0;i<raw.length;i++) bytes[i]=raw.charCodeAt(i);
  return bytes;
}
function stashSaveDisk() {
  if (!running) return;
  const disk=workingDisks.find(d=>d.save);
  if (!disk) return;
  try { sessionStorage.setItem(saveDiskStorage, bytesToBase64(Module.FS.readFile(disk.path))); } catch (_) {}
}
// Insert after the Mac is running. An insert at callMain is recorded by the
// emulator but never drawn, so Finder shows one disk while both drives are full.
function scheduleSaveDisk() {
  const started=Date.now();
  let runningSince=0;
  const timer=setInterval(()=>{
    if (!running || sessionStorage.getItem('game-boot')!=='1') { clearInterval(timer); return; }
    // An insert during Happy Mac is recorded by the emulator and missed by the
    // disk driver. Dark Castle then asks for disk 2 even though the drive is full.
    if (startupHoldState==='holding') { runningSince=0; return; }
    const happy=startupHolds.find(screen=>screen.id==='happy-mac');
    const pastBoot=startupHoldState==='finished' || startupHoldState==='unavailable' || (happy && happy.state==='finished') || guestHasMenuBar() || Date.now()-started>20000;
    if (!pastBoot) return;
    if (!runningSince) runningSince=Date.now();
    if (Date.now()-runningSince<5000) return;
    const companion=$('library').selectedOptions[0] && $('library').selectedOptions[0].dataset.companion;
    mountSaveDisk();
    // A paired disk can be ejected by the game and asked for again. Put it back.
    if (!companion) clearInterval(timer);
  }, 500);
}
async function mountSaveDisk() {
  if (sessionStorage.getItem('game-boot')!=='1') return;
  const selected=$('library').selectedOptions[0];
  // A nosave boot game (Fokker Triplane) hangs if a disk appears in drive 2
  // while its loader is still reading the startup disk. Leave drive 2 empty.
  if (selected && selected.dataset.nosave) return;
  // A numbered pair such as Dark Castle 1 and 2 uses the second disk. Other
  // boot games still get Save Games. There is only one free drive.
  const companion=selected && selected.dataset.companion ? [...$('library').options].find(o=>o.value===selected.dataset.companion) : null;
  const option=companion || [...$('library').options].find(o=>o.dataset.save==='1');
  // The game disk itself stays in the startup drive. Never replace that one.
  if (!option || option.value===$('library').value) return;
  const key='library:'+option.value;
  let disk=workingDisks.find(d=>d.key===key);
  if (!disk) {
    let bytes;
    const saved=!companion && sessionStorage.getItem(saveDiskStorage);
    if (saved) bytes=base64ToBytes(saved);
    else {
      const response=await fetch(option.value,{cache:'no-store'});
      if (!response.ok) return;
      bytes=new Uint8Array(await response.arrayBuffer());
    }
    if (bytes.length!==409600) return;
    disk={key, name:option.dataset.name||'Save Games', path:'/working-'+(++diskSerial)+'.dsk', bytes, save:!companion};
    Module.FS.writeFile(disk.path, bytes);
    workingDisks.push(disk);
  }
  if (!companion) disk.save=true;
  if (driveOf(disk)>=0) return;
  // The boot restart left this drive empty. Insert now, after startup, so the
  // Macintosh actually mounts the save disk.
  Module.ccall('BrowserInsertDisk','number',['string'],[disk.path]);
  refreshDrives();
}

// An uncompressed ZIP keeps every working image in a single browser download.
function storedZip(files) {
  const encoder = new TextEncoder(), locals = [], central = []; let offset = 0;
  function crc32(data) { let crc = -1; for (const byte of data) { crc ^= byte; for (let i=0;i<8;i++) crc = (crc>>>1)^((crc&1)?0xedb88320:0); } return (crc^-1)>>>0; }
  files.forEach((file,index) => {
    const name = encoder.encode((index+1)+'-'+file.name.replace(/[^a-zA-Z0-9._ -]/g,'_').replace(/\.(dsk|img)$/i,'')+'-working.dsk');
    const data = file.data, crc = crc32(data), local = new Uint8Array(30+name.length), l = new DataView(local.buffer);
    l.setUint32(0,0x04034b50,true); l.setUint16(4,20,true); l.setUint16(6,0x800,true); l.setUint16(12,0x21,true);
    l.setUint32(14,crc,true); l.setUint32(18,data.length,true); l.setUint32(22,data.length,true); l.setUint16(26,name.length,true); local.set(name,30);
    const entry = new Uint8Array(46+name.length), c = new DataView(entry.buffer);
    c.setUint32(0,0x02014b50,true); c.setUint16(4,20,true); c.setUint16(6,20,true); c.setUint16(8,0x800,true); c.setUint16(14,0x21,true);
    c.setUint32(16,crc,true); c.setUint32(20,data.length,true); c.setUint32(24,data.length,true); c.setUint16(28,name.length,true); c.setUint32(42,offset,true); entry.set(name,46);
    locals.push(local,data); central.push(entry); offset += local.length+data.length;
  });
  const end = new Uint8Array(22), e = new DataView(end.buffer);
  e.setUint32(0,0x06054b50,true); e.setUint16(8,files.length,true); e.setUint16(10,files.length,true); e.setUint32(12,central.reduce((n,a)=>n+a.length,0),true); e.setUint32(16,offset,true);
  return new Blob([...locals,...central,end],{type:'application/zip'});
}
$('saveall').onclick = async () => {
  if (!running) return;
  let files;try{files=await Promise.all(workingDisks.map(async d=>({name:d.name,data:rtlBackend?await rtlBackend.download(d.index):Module.FS.readFile(d.path)})));}catch(error){showError(error.message);return;}
  const blob=storedZip(files);
  const url = URL.createObjectURL(blob), link = document.createElement('a');
  link.href=url; link.download='Macintosh-working-disks.zip'; link.click();
  setTimeout(()=>URL.revokeObjectURL(url),10000);
  $('status').textContent='Downloaded all working disk copies, including ejected disks. Save documents inside the Mac before backing up.';
};

// Host menus occupy only the unused right end of the guest menu bar.
let menuRequest=0;
function closeMenus(focusToggle=false) {
  menuRequest++;
  for (const name of ['disks','downloads']) {
    const toggle=$(name+'-toggle');
    if (focusToggle && toggle.getAttribute('aria-expanded')==='true') toggle.focus();
    toggle.setAttribute('aria-expanded','false'); $(name+'-menu').hidden=true;
  }
}
function buildDiskMenu() {
  const menu=$('disks-menu'); menu.replaceChildren();
  for (const option of $('library').options) {
    if (!option.value) continue;
    const button=document.createElement('button'); button.type='button'; button.setAttribute('role','menuitem');
    button.textContent=option.dataset.name||option.textContent;
    button.onclick=async()=>{
      $('library').value=option.value; $('library').onchange(); closeMenus();
      if (!running) { showReady(); return; }
      // A boot disk becomes the startup disk and the game starts immediately.
      // Write & Paint, while a game is the startup disk, is the way back to Finder.
      if (option.dataset.boot) {
        if (rtlBackend) { const disk=currentDisk(); if (disk) { try { await rtlBackend.boot(disk.index); } catch(error) { showError(error.message); } } }
        else restartMacintosh(option.value);
      } else if (!rtlBackend && option.dataset.home && sessionStorage.getItem('game-boot')==='1') {
        restartMacintosh(null);
      } else {
        const disk=currentDisk(); if (!disk || driveOf(disk)<0) await $('change').onclick();
      }
    };
    menu.append(button);
  }
  if (!rtlBackend && sessionStorage.getItem('game-boot')==='1') {
    const back=document.createElement('button'); back.type='button'; back.setAttribute('role','menuitem'); back.textContent='Finder';
    back.onclick=()=>{ closeMenus(); restartMacintosh(null); }; menu.append(back);
  }
  menu.append(document.createElement('hr'));
  // A disk that was not marked - Boot just inserts. BOOT restarts onto the
  // one currently chosen, including a file from Load disk file.
  const chosen=$('library').selectedOptions[0];
  if (!rtlBackend && running && chosen && chosen.value && !chosen.dataset.boot && chosen.dataset.home!=='1') {
    const bootNow=document.createElement('button'); bootNow.type='button'; bootNow.setAttribute('role','menuitem'); bootNow.textContent='BOOT';
    bootNow.onclick=()=>{
      closeMenus();
      if (chosen.value.startsWith('file:')) {
        const disk=currentDisk(); let bytes;
        try { bytes=disk && Module.FS.readFile(disk.path); } catch (_) { bytes=null; }
        if (!bytes) { showError('Load a disk first.'); return; }
        try { sessionStorage.setItem('loaded-boot-bytes', bytesToBase64(bytes)); sessionStorage.setItem('loaded-boot-name', disk.name.replace(/\.(dsk|img)$/i,'')); }
        catch (_) { showError('That disk is too large to restart in this browser.'); return; }
      }
      restartMacintosh(chosen.value);
    };
    menu.append(bootNow);
  }
  const load=document.createElement('button'); load.type='button'; load.setAttribute('role','menuitem'); load.textContent=rtlBackend?'Rescan card (eject both disks first)':'Load disk file…'; load.onclick=async()=>{closeMenus();if(rtlBackend){try{await rtlBackend.rescan();await loadLibrary();}catch(error){showError(error.message);}}else $('disk').click();}; menu.append(load);
}
for (const name of ['disks','downloads']) {
  $(name+'-toggle').onclick=async()=>{
    const opening=$(name+'-menu').hidden; closeMenus(); if (!opening) return; const request=menuRequest;
    if (name==='disks') await loadLibrary();
    if (request!==menuRequest) return;
    refreshDrives(); if (name==='disks') buildDiskMenu();
    else { const disk=currentDisk(); $('save').textContent=disk?'Download '+disk.name:'Selected disk'; $('saveall').disabled=!workingDisks.length; }
    $(name+'-menu').hidden=false; $(name+'-toggle').setAttribute('aria-expanded','true');
  };
}
$('host-menus').addEventListener('keydown',async event=>{
  event.stopPropagation();
  if (event.key==='Escape') { event.preventDefault(); closeMenus(true); }
  if (event.key==='ArrowDown' || event.key==='ArrowUp') {
    event.preventDefault(); const menu=event.target.closest('.menu');
    const toggle=menu.querySelector('[aria-haspopup]'); if (toggle.getAttribute('aria-expanded')!=='true') await toggle.onclick();
    const buttons=[...menu.querySelectorAll('[role=menuitem]:not(:disabled)')];
    if (buttons.length) { const index=buttons.indexOf(document.activeElement); buttons[(index+(event.key==='ArrowDown'?1:buttons.length-1)+buttons.length)%buttons.length].focus(); }
  }
});
for (const event of ['pointerdown','pointerup','mousedown','mouseup','mousemove','click','keyup','keypress'])
  $('host-menus').addEventListener(event,e=>e.stopPropagation());
document.addEventListener('pointerdown',event=>{ if (!$('host-menus').contains(event.target)) closeMenus(); },true);
for (const id of ['save','saveall']) { const handler=$(id).onclick; $(id).onclick=()=>{ handler(); closeMenus(); }; }
$('insert-file').onclick=()=>{ if (running) $('change').onclick(); else showReady(); };

function showError(message) {
  $('error-text').textContent=message; $('error-panel').hidden=false;
  $('error-rom').hidden=running; $('error-disk').hidden=running;
  $('error-dismiss').focus();
}
$('error-dismiss').onclick=()=>{ $('error-panel').hidden=true; $('canvas').focus(); };
$('error-rom').onclick=()=>$('rom').click();
$('error-disk').onclick=()=>$('disk').click();
for (const event of ['keydown','keyup','keypress','pointerdown','pointerup','mousedown','mouseup','mousemove','click'])
  $('error-panel').addEventListener(event,e=>e.stopPropagation());
async function autoBoot() {
  await Promise.all([defaultRomLoaded,diskLibraryLoaded]);
  if (ready && !running && !loading) await $('start').onclick();
}
// Inspect the guest pixels, not the host DOM: ROM startup and games without
// a Macintosh menu bar must remain completely unobstructed.
const menuProbe=document.createElement('canvas'); menuProbe.width=512; menuProbe.height=20;
const menuProbeContext=menuProbe.getContext('2d',{willReadFrequently:true});
function guestHasMenuBar() {
  if(rtlBackend && rtlBackend.coreMenu())return false;
  if (!running) return false;
  const c=$('canvas'); menuProbeContext.drawImage(c,0,0,c.width,c.height,0,0,512,342);
  const pixels=menuProbeContext.getImageData(0,0,512,20).data;
  const white=(x,y)=>pixels[(y*512+x)*4]>200;
  let top=0,bottom=0,rule=0,ink=0;
  for(let x=10;x<502;x++){top+=white(x,1);bottom+=white(x,17);rule+=!white(x,19);}
  for(let x=16;x<220;x++) if(!white(x,9)) ink++;
  return top>340 && bottom>340 && rule>475 && ink>5 && ink<170;
}
let menuPresentSamples=0,menuAbsentSamples=0;
// "Special" in Chicago 12, as Finder draws it on the menu bar. Games do not
// have that menu, so Disks and Downloads stay off while a game is in front.
const finderSpecial={y:2,rows:[
'0000000000000000000000000000000000000000000000',
'0000000000000000000000000000000000000000000000',
'0000000000000000000000000000000000000000000000',
'0011100000000000000000000000000110000000000110',
'0110010000000000000000000000000000000000000110',
'0110000011111000011110000111000110001111000110',
'0111000011001100110011001100100110010001100110',
'0011100011001100110011001100000110001111100110',
'0001110011001100111111001100000110011001100110',
'0000110011001100110000001100000110011001100110',
'0100110011001100110001001100100110011001100110',
'0011100011111000011110000111000110001111100110',
'0000000011000000000000000000000000000000000000',
'0000000011000000000000000000000000000000000000',
'0000000000000000000000000000000000000000000000']};
function guestInFinder() {
  if (!guestHasMenuBar()) return false;
  const pixels=menuProbeContext.getImageData(0,0,512,20).data;
  const dark=(x,y)=>pixels[(y*512+x)*4]<128;
  const rows=finderSpecial.rows, y0=finderSpecial.y, width=rows[0].length;
  for (let x=40; x<420; x++) {
    let miss=0;
    for (let row=0; row<rows.length && miss<=24; row++) {
      const bits=rows[row];
      for (let col=0; col<width; col++) if ((bits[col]==='1')!==dark(x+col,y0+row) && ++miss>24) break;
    }
    if (miss<=24) return true;
  }
  return false;
}
function driveIsFree() {
  return workingDisks.filter(disk=>driveOf(disk)>=0).length<2;
}
// A game emptied a drive and is waiting. Finder ejects stay manual.
function gameNeedsDisk() {
  return running && !rtlBackend && !guestInFinder() && driveIsFree() && workingDisks.some(disk=>disk.seenInDrive && driveOf(disk)<0);
}
function syncHostMenuVisibility() {
  const present=guestInFinder() || gameNeedsDisk();
  menuPresentSamples=present?menuPresentSamples+1:0;
  menuAbsentSamples=present?0:menuAbsentSamples+1;
  if ((present && menuPresentSamples<2) || (!present && menuAbsentSamples<3)) return;
  const visible=present;
  if (!visible && !$('host-menus').hidden) closeMenus();
  $('host-menus').hidden=!visible;
}
setInterval(syncHostMenuVisibility,100);
// Any game, not only boot games. The first eject wants that same disk back
// ("please insert the disk" plus its name). A second eject means the game
// refused it and wants a different disk, so the other drive gets disk 2 or
// Save Games. Finder is left alone.
let satisfyingDisk=false;
async function insertOtherDisk(refused) {
  const selected=$('library').selectedOptions[0];
  const companion=selected && selected.dataset.companion ? [...$('library').options].find(option=>option.value===selected.dataset.companion) : null;
  const save=[...$('library').options].find(option=>option.dataset.save==='1');
  const choice=[companion, save].find(option=>option && !option.dataset.boot && option.value!==refused);
  if (!choice) return false;
  const already=workingDisks.find(disk=>disk.key==='library:'+choice.value);
  if (already && driveOf(already)>=0) return false;
  $('library').value=choice.value;
  await insertWorking(await selectedDisk());
  return true;
}
async function satisfyEject(disk) {
  if (satisfyingDisk || guestInFinder() || !driveIsFree()) return;
  satisfyingDisk=true;
  try {
    // Let the eject finish. An insert in the same moment is missed.
    await new Promise(resolve=>setTimeout(resolve,400));
    if (guestInFinder() || !driveIsFree()) return;
    const again=disk.returnedAt && Date.now()-disk.returnedAt<12000;
    if (again) await insertOtherDisk(disk.key.startsWith('library:')?disk.key.slice(8):'');
    else { await insertWorking(disk); disk.returnedAt=Date.now(); }
  } catch (_) {}
  finally { satisfyingDisk=false; }
}
setInterval(()=>{
  if (!running || rtlBackend || loading || navigating) return;
  for (const disk of workingDisks) {
    const inDrive=driveOf(disk)>=0;
    if (inDrive) { disk.seenInDrive=true; disk.out=false; continue; }
    if (!disk.seenInDrive || disk.out || guestInFinder()) continue;
    disk.out=true;
    satisfyEject(disk);
  }
},400);
// A booted game hides the menu bar. When that bar comes back, the player has
// left the game, so restart onto Write & Paint. The first 20s cover the real
// Happy Mac and Welcome screens, which also have no menu bar.
let gameExit={since:0,hidden:0,sawBar:false};
setInterval(()=>{
  if (rtlBackend || navigating || sessionStorage.getItem('game-boot')!=='1' || !running) return;
  const bar=guestHasMenuBar();
  gameExit.since++;
  if (gameExit.since<200) { if (bar) gameExit.sawBar=true; return; }
  if (!bar) gameExit.hidden++;
  else {
    if ((gameExit.sawBar && gameExit.hidden>=15) || (!gameExit.sawBar && gameExit.hidden>=20)) restartMacintosh(null);
    gameExit.sawBar=true; gameExit.hidden=0;
  }
},100);
autoBoot();

// Fractional fullscreen scaling resamples the Mac's one-pixel dither into
// stripes. Fit whole physical display pixels, including on HiDPI screens.
function fitMacDisplay() {
  const ratio=window.devicePixelRatio || 1;
  const availableWidth=Math.floor(window.innerWidth*ratio);
  const keyboardHeight=document.getElementById('mac-keyboard')?.getBoundingClientRect().height || 0;
  const availableHeight=Math.floor(Math.max(1,window.innerHeight-keyboardHeight)*ratio);
  const scale=Math.max(1,Math.floor(Math.min(availableWidth/512,availableHeight/342)));
  const screen=document.querySelector('.screen');
  screen.style.width=(512*scale/ratio)+'px';
  // Some compositors snap a half-CSS-pixel origin before device scaling.
  // Align the origin to both CSS and physical pixels, not just one grid.
  let originStep=1;
  while(originStep<100 && Math.abs(originStep*ratio-Math.round(originStep*ratio))>0.0001) originStep++;
  const alignedOrigin=space=>Math.max(0,Math.floor(space/(2*ratio*originStep))*originStep);
  screen.style.left=alignedOrigin(availableWidth-512*scale)+'px';
  screen.style.top=alignedOrigin(availableHeight-342*scale)+'px';
  screen.dataset.physicalScale=scale;
}
window.addEventListener('resize',fitMacDisplay);
function watchDisplayDensity() {
  const density=matchMedia('(resolution: '+(window.devicePixelRatio || 1)+'dppx)');
  density.addEventListener('change',()=>{ fitMacDisplay(); watchDisplayDensity(); },{once:true});
}
fitMacDisplay(); watchDisplayDensity();


// SDL updates the window title during startup; keep the browser product title.
const browserTitle="JMR's Macintosh in your Browser";
new MutationObserver(()=>{ if(document.title!==browserTitle) document.title=browserTitle; })
  .observe(document.querySelector('title'),{childList:true,subtree:true,characterData:true});
document.title=browserTitle;

// A host help window styled like the original Mac; it never sends its input
// to the running guest. Paging keeps text legible at native display size.
const helpPages=[
 ['Using your Macintosh', '<p>Click the screen to use mouse and keyboard. Double-click a disk or application to open it. File → Quit returns to Finder.</p><p>The on-screen keyboard is visible below the Macintosh by default. Tap inside a Mac document, then use its keys. Hide keyboard gives the screen more room. Device keyboard opens the iPhone/iPad keyboard after a tap. Attached keyboards work normally.</p><p>Alt is Command; Windows/Meta is Option. Control opens emulator controls.</p>'],
 ['Changing disks', '<p>Choose a game from Disks. An ordinary disk opens in the second drive without restarting.</p><p>A name ending in - Boot restarts the Macintosh and the game starts. Dark Castle puts disk 2 in the other drive. Other boot games get the save disk there. Quit the game, or choose Disks → Finder, and the Macintosh returns to the Write & Paint Finder.</p><p>If a disk was not marked - Boot, choose it and then choose BOOT. The Macintosh restarts onto that disk. This works for a file from Load disk file as well.</p><p>If a game asks for a disk, that disk is put back. If it asks again, disk 2 or Save Games is put in the empty drive. Disks stays available while a drive is empty.</p><p>To replace an ordinary game disk, quit its application, select its disk icon in Finder and choose File → Eject, then choose another disk.</p>'],
 ['Saving your work', '<p>Save your document and quit its application inside the Mac first.</p><p>Downloads saves the selected working disk, or all working disks as a ZIP, to your computer.</p><p>Use Disks → Load disk file… to reopen a downloaded disk. Changes stay in browser memory until downloaded: save before closing or refreshing this page.</p>'],
 ["JMR’s Macintosh in your Browser", '<p>JMR integration: software library, disk selection, downloads, menus, display fitting and personalized About text.</p><p>Original ROM, System, Finder, applications and Chicago font: Apple and their respective authors.</p><p>This software emulator does not validate the FPGA circuit.</p>'],
 ['Emulator credits', '<p>Mini vMac 36.04: Paul C. Pratt and contributors. SDL2/Emscripten fork: yksoft1. GNU GPL v2.</p><p>Emscripten: MIT and Illinois/NCSA licenses. SDL2: zlib license.</p><p>Sources and full notices: <a href="https://github.com/jmrothberg/Macintosh" target="_blank" rel="noopener noreferrer">Project source</a> · <a href="LICENSE" download="Macintosh-GPL-2.0.txt">Full GPL license</a> · <a href="THIRD_PARTY.md" download="Macintosh-third-party-notices.md">Full third-party notices</a></p>']
];
if(rtlBackend){helpPages[0][1]='<p>This display comes from the running Verilator Macintosh circuit. Click it for mouse and keyboard input. Alt is Command; Windows/Meta is Option.</p><p>RTL runs substantially slower than the software emulator. Allow each operation to complete.</p>';helpPages[1][1]='<p>Disks lists the actual mounted FAT32 card catalogue. Quit an application and use Finder File → Eject before replacing its disk.</p><p>Rescan requires both disks ejected and the motor stopped. Add images using the computer-side card preparation tools.</p>';helpPages[2][1]='<p>The local RTL server writes to its working card image. Downloads exports a selected disk or the whole catalogue as a ZIP.</p><p>Save inside the guest and wait for writes to finish before downloading.</p>';helpPages[3][1]='<p>Shared JMR browser interface, with genuine Verilator framebuffer and input. ROM, Macintosh system software and Chicago font retain their original authorship.</p>';helpPages[4][1]='<p>RTL backend: fx68k and MacPlus/MiSTer-derived components through Verilator. See the project THIRD_PARTY.md for source and license attribution. This browser endpoint does not execute Mini vMac.</p>'; }
let helpIndex=0;
function drawHelpPage(){const [title,body]=helpPages[helpIndex];$('help-page').innerHTML='<h2>'+title+'</h2>'+body;$('help-page').scrollTop=0;$('help-position').textContent=(helpIndex+1)+' of '+helpPages.length;$('help-prev').disabled=helpIndex===0;$('help-next').disabled=helpIndex===helpPages.length-1;}
function closeHelp(){$('help-window').hidden=true;$('canvas').focus();}
$('instructions').onclick=()=>{closeMenus();helpIndex=0;drawHelpPage();$('help-window').hidden=false;$('help-close').focus();};
$('help-close').onclick=closeHelp;
$('help-prev').onclick=()=>{if(helpIndex>0){helpIndex--;drawHelpPage();}};
$('help-next').onclick=()=>{if(helpIndex<helpPages.length-1){helpIndex++;drawHelpPage();}};
for(const event of ['keydown','keyup','keypress','pointerdown','pointerup','mousedown','mouseup','mousemove','click','wheel']) $('help-window').addEventListener(event,e=>e.stopPropagation());
$('help-window').addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();closeHelp();}if(e.key==='Tab'){const items=[...$('help-window').querySelectorAll('button:not(:disabled),a,[tabindex]')];const i=items.indexOf(document.activeElement);e.preventDefault();items[(i+(e.shiftKey?items.length-1:1))%items.length].focus();}});
// Mirror the guest's left corner pixels onto the right. This repairs both the
// white host-menu corner and the guest's diagonal lower-right cut, with no
// rounded CSS antialiasing or changes to the monochrome framebuffer.
const cornerContext=$('screen-corners').getContext('2d');cornerContext.imageSmoothingEnabled=false;
function syncScreenCorners(){const layer=$('screen-corners');layer.hidden=$('host-menus').hidden;if(layer.hidden)return;cornerContext.clearRect(0,0,512,342);cornerContext.save();cornerContext.translate(512,0);cornerContext.scale(-1,1);for(const y of [0,334])cornerContext.drawImage($('canvas'),0,y,8,8,0,y,8,8);cornerContext.restore();}
setInterval(syncScreenCorners,100);

// The supplied artwork is a browser presentation layer over the real guest
// About dialog. Match both guest-drawn text lines so it never covers games,
// startup or another application's window; clicks still reach the Mac.
let aboutSignature=null;
fetch('assets/finder-about-signature.json').then(r=>r.ok?r.json():null).then(s=>{aboutSignature=s;}).catch(()=>{});
const aboutProbe=document.createElement('canvas');aboutProbe.width=512;aboutProbe.height=342;
const aboutContext=aboutProbe.getContext('2d',{willReadFrequently:true});
function syncFinderLogo(){
 let visible=running && !!aboutSignature && !(window.rtlBackend && window.rtlBackend.coreMenu());
 if(visible){
  aboutContext.drawImage($('canvas'),0,0,512,342);
  visible=aboutSignature.regions.every(r=>{
   const pixels=aboutContext.getImageData(r.x,r.y,r.width,r.height).data;
   let mismatch=0;
   const box=$('canvas').getBoundingClientRect();
   const px=hostPointer?Math.floor((hostPointer.x-box.left)*512/box.width)-1:-100;
   const py=hostPointer?Math.floor((hostPointer.y-box.top)*342/box.height)-1:-100;
   for(let i=0;i<r.bits.length;i++){
    const x=r.x+i%r.width,y=r.y+Math.floor(i/r.width);
    if(x>=px && x<px+16 && y>=py && y<py+16)continue;
    if((pixels[i*4]<128?'1':'0')!==r.bits[i])mismatch++;
   }
   return mismatch<6;
  });
 }
 $('finder-logo').hidden=!visible;
}
setInterval(syncFinderLogo,100);

// Keep the ROM's own arrow on host controls, at the same native-pixel scale.
// The operating-system pointer is used only outside the Macintosh screen.
let hostArrow=null,hostPointer=null;
fetch('assets/mac-arrow.json').then(r=>r.json()).then(arrow=>{
 hostArrow=arrow;const ctx=$('host-cursor').getContext('2d');
 for(let y=0;y<16;y++)for(let x=0;x<16;x++){
  const bit=1<<(15-x);if(!(arrow.mask[y]&bit) && !(arrow.data[y]&bit))continue;
  ctx.fillStyle=(arrow.data[y]&bit)?'black':'white';ctx.fillRect(x,y,1,1);
 }
}).catch(()=>{});
document.addEventListener('mousemove',event=>{
 hostPointer={x:event.clientX,y:event.clientY};
 if(event.target===$('canvas')){$('host-cursor').hidden=true;return;}
 const host=event.target.closest && event.target.closest('#host-menus,#help-window,#error-panel');
 const cursor=$('host-cursor');cursor.hidden=!host || !hostArrow;
 if(cursor.hidden)return;
 const box=$('canvas').getBoundingClientRect();
 const x=Math.floor((event.clientX-box.left)*512/box.width),y=Math.floor((event.clientY-box.top)*342/box.height);
 cursor.style.left=((x-hostArrow.hotX)*100/512)+'%';cursor.style.top=((y-hostArrow.hotY)*100/342)+'%';
 // Move only the guest pointer under the host surface; never forward clicks.
 $('canvas').dispatchEvent(new MouseEvent('mousemove',{clientX:event.clientX,clientY:event.clientY,bubbles:true,buttons:0}));
 cursor.hidden=false;
},true);
document.querySelector('.screen').addEventListener('mouseleave',()=>{$('host-cursor').hidden=true;});

// Closing a menu or dialog can expose the guest without another mouse move.
// Re-evaluate the surface under the pointer after those DOM changes.
document.addEventListener('click',()=>requestAnimationFrame(()=>{
 if(!hostPointer)return;
 const target=document.elementFromPoint(hostPointer.x,hostPointer.y);
 $('host-cursor').hidden=!hostArrow || !target?.closest('#host-menus,#help-window,#error-panel');
}),true);

// Pause two real guest startup frames. Signatures only recognize pixels;
// they are never rendered. The core stops its clock without a catch-up burst.
let startupHoldState='waiting',startupHoldScreen=null,startupHoldStarted=0,startupHoldEnded=0;
const startupHolds=rtlBackend?[]:[
 {id:'happy-mac',asset:'assets/startup-signature.json',state:'waiting'},
 {id:'welcome',asset:'assets/welcome-signature.json',state:'waiting'}
];
Promise.all(startupHolds.map(async screen=>{
 const response=await fetch(screen.asset);if(!response.ok)throw Error('Startup signature unavailable');
 screen.signature=await response.json();
})).then(()=>{
 const probe=document.createElement('canvas');probe.width=512;probe.height=342;
 const ctx=probe.getContext('2d',{willReadFrequently:true});
 const deadline=Date.now()+30000;
 const timer=setInterval(()=>{
  if(startupHoldState==='holding')return;
  if(Date.now()>deadline || startupHolds.every(screen=>screen.state==='finished')){
   clearInterval(timer);startupHoldState='finished';
   for(const screen of startupHolds)if(screen.state==='waiting')screen.state='not-seen';
   return;
  }
  if(!running)return;
  ctx.drawImage($('canvas'),0,0,512,342);
  for(const screen of startupHolds){
   if(screen.state!=='waiting')continue;
   const sig=screen.signature,pixels=ctx.getImageData(sig.x,sig.y,sig.width,sig.height).data;
   let matches=true;
   for(let i=0;i<sig.bits.length;i++)if((pixels[i*4]<128?'1':'0')!==sig.bits[i]){matches=false;break;}
   if(!matches)continue;
   screen.state='holding';startupHoldState='holding';startupHoldScreen=screen.id;
   screen.started=startupHoldStarted=performance.now();
   Module.ccall('BrowserSetStartupHold',null,['number'],[1]);
   setTimeout(()=>{
    Module.ccall('BrowserSetStartupHold',null,['number'],[0]);
    screen.ended=startupHoldEnded=performance.now();screen.state='finished';startupHoldState='waiting';
   },4000);
   break;
  }
 },16);
 // Quit can restart the Mac after the startup disk is already gone.
 // Millionaire stops on the happy Mac. Shanghai stops on the question-mark
 // disk. After the desktop has been up, either screen reloads Write & Paint.
 const happy=startupHolds.find(screen=>screen.id==='happy-mac');
 let leftDesktop=false,stuckAgain=0;
 setInterval(()=>{
  if(!running||navigating||!happy||!happy.signature)return;
  if(happy.state!=='finished'&&happy.state!=='not-seen')return;
  ctx.drawImage($('canvas'),0,0,512,342);
  const sig=happy.signature,pixels=ctx.getImageData(sig.x,sig.y,sig.width,sig.height).data;
  let onHappy=true;
  for(let i=0;i<sig.bits.length;i++)if((pixels[i*4]<128?'1':'0')!==sig.bits[i]){onHappy=false;break;}
  // Question-mark disk: the gray checkerboard, with the icon only in the center.
  // A menu bar, a disk icon, or a game picture makes this count large.
  const frame=ctx.getImageData(0,0,512,342).data;
  let odd=0;
  for(let y=0;y<342;y+=2)for(let x=0;x<512;x+=2){
    if(x>=180&&x<332&&y>=100&&y<250)continue;
    const dark=frame[(y*512+x)*4]<128;
    if(dark!==((x+y)%2===0))odd++;
  }
  const onQuestion=odd<20;
  if(!onHappy&&!onQuestion){leftDesktop=true;stuckAgain=0;return;}
  // Chessmaster and other inserted games stay mounted. Only a quit that
  // ejected the startup disk, such as Shanghai, is stuck on this screen.
  const startup=workingDisks.find(d=>d.boot);
  if(startup && driveOf(startup)>=0){stuckAgain=0;return;}
  if(!leftDesktop)return;
  if(++stuckAgain<5)return;
  restartMacintosh(null);
 },100);
}).catch(()=>{startupHoldState='unavailable';});

if(rtlBackend){ready=true;autoBoot();setInterval(()=>loadLibrary().catch(error=>showError(error.message)),1500);}

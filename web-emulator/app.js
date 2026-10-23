// SPDX-License-Identifier: GPL-2.0-only
'use strict';
const machine = location.pathname.endsWith('512.html') ? '512K' : '128K';
const $ = id => document.getElementById(id);
let running = false, ready = false, diskName = 'Macintosh-working.dsk';
var Module = {
  canvas: $('canvas'), noInitialRun: true,
  print: text => console.log(text),
  printErr: text => console.warn(text),
  onRuntimeInitialized() { ready = true; $('start').disabled = false; $('status').textContent = 'Ready. Choose your ROM and boot disk, then start.'; },
  onAbort(message) { $('status').textContent = 'Emulator stopped: ' + message; }
};
$('start').onclick = async () => {
  try {
    if (!ready || running) return;
    const romFile = $('rom').files[0], diskFile = $('disk').files[0];
    if (!romFile || !diskFile) throw Error('Choose both a ROM and a boot disk.');
    const rom = new Uint8Array(await romFile.arrayBuffer());
    const disk = new Uint8Array(await diskFile.arrayBuffer());
    if (rom.length !== 65536) throw Error('This build requires a 64 KiB Macintosh 128K ROM.');
    if (disk.length !== 409600) throw Error('This build accepts a raw 400K (409600-byte) disk image.');
    Module.FS.writeFile('/Mac128K.ROM', rom);
    Module.FS.writeFile('/disk1.dsk', disk);
    diskName = diskFile.name.replace(/\.(dsk|img)$/i, '') + '-working.dsk';
    running = true;
    $('start').disabled = true; $('rom').disabled = true; $('disk').disabled = true;
    $('save').disabled = false;
    $('status').textContent = 'Running Macintosh '+machine+' · writable disk copy · click display for input';
    $('canvas').focus();
    Module.callMain(['--rom', '/Mac128K.ROM', '/disk1.dsk']);
  } catch (error) { $('status').textContent = error.message; }
};
$('save').onclick = () => {
  const bytes = Module.FS.readFile('/disk1.dsk');
  const url = URL.createObjectURL(new Blob([bytes], {type:'application/octet-stream'}));
  const link = document.createElement('a'); link.href = url; link.download = diskName; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  $('status').textContent = 'Downloaded working disk. Keep it to resume your saved Mac files.';
};
$('canvas').onclick = () => $('canvas').focus();
window.addEventListener('beforeunload', event => { if (running) { event.preventDefault(); event.returnValue = ''; } });

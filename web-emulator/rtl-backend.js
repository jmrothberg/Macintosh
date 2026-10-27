// SPDX-License-Identifier: GPL-2.0-only
// Opt-in local Verilator transport; no guest UI or pixels are synthesized here.
'use strict';
window.rtlBackend=(()=>{
 let snapshot={disks:[],inserted:[false,false]},started=false,inputQueue=Promise.resolve();
 async function request(path,body){const response=await fetch('/rtl/'+path,{cache:'no-store',...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});const value=await response.json();if(!response.ok || value.error || value.busy && body)throw Error(value.error||'RTL is busy. Wait for disk writes/motor activity to stop.');return value;}
 async function status(){snapshot=await request('status');return snapshot;}
 function driveOf(index){return snapshot.disks.find(d=>d.index===index)?.drive??-1;}
 async function insert(index){await status();const disk=snapshot.disks.find(d=>d.index===index);if(disk?.drive!=null)return;const drive=snapshot.inserted.findIndex(v=>!v);if(drive<0)throw Error('Both drives are occupied. Quit the application, then eject its software disk in Finder.');return request('media',{action:'insert',index,drive});}
 // Boot-protected games refuse drive 2: the server makes this disk BOOT.DSK and resets the machine.
 async function boot(index){return request('media',{action:'boot',index});}
 async function download(index){const response=await fetch('/rtl/download?index='+index,{cache:'no-store'});if(!response.ok)throw Error('Disk export is unavailable while RTL is writing. Try again after saving.');const bytes=new Uint8Array(await response.arrayBuffer());if(bytes.length!==409600)throw Error('RTL disk export returned an invalid image.');return bytes;}
 const keys={};
 [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'].forEach((letter,i)=>keys['Key'+letter]=[0x1c,0x32,0x21,0x23,0x24,0x2b,0x34,0x33,0x43,0x3b,0x42,0x4b,0x3a,0x31,0x44,0x4d,0x15,0x2d,0x1b,0x2c,0x3c,0x2a,0x1d,0x22,0x35,0x1a][i]);
 [...'1234567890'].forEach((number,i)=>keys['Digit'+number]=[0x16,0x1e,0x26,0x25,0x2e,0x36,0x3d,0x3e,0x46,0x45][i]);
 Object.assign(keys,{Enter:0x5a,Backspace:0x66,Tab:0x0d,Space:0x29,Minus:0x4e,Equal:0x55,BracketLeft:0x54,BracketRight:0x5b,Backslash:0x5d,Semicolon:0x4c,Quote:0x52,Backquote:0x0e,Comma:0x41,Period:0x49,Slash:0x4a,ShiftLeft:0x12,ShiftRight:0x59,AltLeft:0x11,AltRight:0x11,MetaLeft:0x11f,MetaRight:0x127,CapsLock:0x58,ArrowLeft:0x16b,ArrowRight:0x174,ArrowUp:0x175,ArrowDown:0x172});
 function input(body){inputQueue=inputQueue.then(()=>request('input',body)).catch(error=>{if(typeof showError==='function')showError(error.message);});}
 async function start(canvas){
  if(started)return;await status();started=true;
  const ctx=canvas.getContext('2d',{alpha:false});ctx.imageSmoothingEnabled=false;
  async function frame(){try{const response=await fetch('/rtl/frame.png',{cache:'no-store'});if(!response.ok)throw Error('RTL framebuffer unavailable');const bitmap=await createImageBitmap(await response.blob());ctx.drawImage(bitmap,0,0,512,342);bitmap.close();}catch(error){if(typeof showError==='function')showError(error.message);}finally{setTimeout(frame,150);}}frame();
  let last=null,buttons=0,dx=0,dy=0;const held=new Set();
  function flush(){while(dx||dy){const x=Math.max(-127,Math.min(127,dx)),y=Math.max(-127,Math.min(127,dy));input({type:'mouse',dx:x,dy:y,buttons});dx-=x;dy-=y;}}
  canvas.addEventListener('mousemove',event=>{const rect=canvas.getBoundingClientRect();const point={x:Math.round((event.clientX-rect.left)*512/rect.width),y:Math.round((event.clientY-rect.top)*342/rect.height)};if(last){dx+=point.x-last.x;dy+=point.y-last.y;}last=point;});
  canvas.addEventListener('mouseleave',()=>{last=null;});
  canvas.addEventListener('mousedown',event=>{if(event.button!==0)return;event.preventDefault();canvas.focus();flush();buttons=1;input({type:'mouse',dx:0,dy:0,buttons});});
  document.addEventListener('mouseup',event=>{if(event.button===0 && buttons){flush();buttons=0;input({type:'mouse',dx:0,dy:0,buttons});}});
  for(const type of ['keydown','keyup'])canvas.addEventListener(type,event=>{const code=keys[event.code];if(code===undefined)return;event.preventDefault();const down=type==='keydown';if(down&&held.has(code))return;if(down)held.add(code);else held.delete(code);input({type:'key',code,down:down?1:0});});
  canvas.addEventListener('blur',()=>{flush();if(buttons){buttons=0;input({type:'mouse',dx:0,dy:0,buttons});}for(const code of held)input({type:'key',code,down:0});held.clear();last=null;});
  setInterval(flush,30);
 }
 return {status,start,driveOf,insert,boot,download,coreMenu:()=>Boolean(snapshot.core_menu),rescan:()=>request('media',{action:'rescan'})};
})();

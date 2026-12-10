// A file:// page cannot load the ROM/disk endpoints. Show an actionable launch
// guide instead of starting a broken WASM session. HTTP pages boot normally.
if (location.protocol === 'file:') {
  document.body.replaceChildren();
  document.body.style.cssText='margin:0;background:#fff;color:#000;font:18px system-ui;display:grid;place-items:center;min-height:100vh';
  const panel=document.createElement('main');panel.style.cssText='max-width:650px;padding:32px;line-height:1.6';
  const heading=document.createElement('h1');heading.textContent="JMR's Macintosh in your Browser";
  const help=document.createElement('p');help.textContent='Start Macintosh.desktop in the Macintosh folder launches this computer with its default ROM and disks. Or run this command in that folder:';
  const command=document.createElement('pre');command.textContent='./run_browser.sh';
  const local=document.createElement('a');local.href='http://127.0.0.1:8088/'+(location.pathname.endsWith('512.html')?'512.html':'');local.textContent='Open the local Macintosh (after starting the launcher)';
  const online=document.createElement('a');online.href='https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site/';online.textContent='Or run Macintosh online now';
  panel.append(heading,help,command,local,document.createElement('br'),online);document.body.append(panel);
} else {
  if(location.pathname.endsWith('rtl.html')){const backend=document.createElement('script');backend.src='rtl-backend.js';backend.onload=()=>{const app=document.createElement('script');app.src='app.js';document.body.append(app);};document.body.append(backend);}
  else {const app=document.createElement('script');app.src='app.js';
  app.onload=()=>{const keyboard=document.createElement('script');keyboard.src='mobile-keyboard.js';keyboard.onload=loadCore;keyboard.onerror=loadCore;document.body.append(keyboard);};
  function loadCore(){const core=document.createElement('script');const want128=location.pathname.endsWith('128.html')||new URLSearchParams(location.search).get('ram')==='128';core.src=want128?'vendor/mac128.js':'vendor/mac512.js';document.body.append(core);};
  document.body.append(app);}
}

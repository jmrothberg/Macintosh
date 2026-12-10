// SPDX-License-Identifier: GPL-2.0-only
// Visible keyboard for Mini vMac. Native device keyboard remains user-activated.
(() => {
  if (window.rtlBackend) return;
  const canvas = document.getElementById('canvas');
  const menu = document.getElementById('downloads-menu');
  const command = document.createElement('button');
  command.id = 'touch-keyboard-toggle'; command.type = 'button';
  command.setAttribute('role', 'menuitem'); command.textContent = 'Use device keyboard…';
  menu.insertBefore(command, document.getElementById('instructions'));
  const editor = document.createElement('textarea');
  editor.id = 'touch-keyboard-input'; editor.setAttribute('aria-label', 'Type into Macintosh');
  editor.autocapitalize = 'off'; editor.autocomplete = 'off'; editor.spellcheck = false;
  editor.setAttribute('autocorrect', 'off'); editor.setAttribute('inputmode', 'text');
  editor.style.cssText = 'position:absolute;left:12px;top:24px;width:1px;height:1px;opacity:.01;font-size:16px;padding:0;border:0;resize:none;pointer-events:none';
  editor.tabIndex = -1; document.querySelector('.screen').append(editor);
  const reset = () => { editor.value = ' '; editor.setSelectionRange(1, 1); };
  reset();
  command.onclick = () => {
    closeMenus(); reset(); editor.focus({preventScroll:true});
  };
  // SDL listens globally. Intercept only our editor, before SDL's listeners;
  // ordinary keyboard events elsewhere retain the existing path unchanged.
  const special = new Set(['Enter','Backspace','Delete','Tab','Escape','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End']);
  const held = new Map();
  function emit(type, init) { canvas.dispatchEvent(new KeyboardEvent(type, {...init,bubbles:true,cancelable:true})); }
  for (const type of ['keydown','keyup','keypress']) window.addEventListener(type, event => {
    if (event.target !== editor) return;
    event.stopImmediatePropagation();
    if (event.isComposing || event.keyCode === 229) return;
    if (type === 'keypress') return;
    if (type === 'keyup') {
      if (held.has(event.code)) { emit(type, held.get(event.code)); held.delete(event.code); }
      return;
    }
    if (special.has(event.key) || event.ctrlKey || event.altKey || event.metaKey) {
      event.preventDefault();
      const init = {key:event.key,code:event.code,keyCode:event.keyCode,which:event.which,
        shiftKey:event.shiftKey,ctrlKey:event.ctrlKey,altKey:event.altKey,metaKey:event.metaKey};
      // Return/delete/arrows must follow already queued text, including paste.
      if (special.has(event.key) && !event.ctrlKey && !event.altKey && !event.metaKey) stroke(init);
      else { held.set(event.code,init); emit(type,init); }
      if (event.key === 'Escape') editor.blur();
    }
  }, true);
  editor.addEventListener('blur', () => {
    for (const init of held.values()) emit('keyup',init);
    held.clear();
  });
  const punctuation = {' ':['Space',32],'-':['Minus',189],'=':['Equal',187],
    '[':['BracketLeft',219],']':['BracketRight',221],'\\':['Backslash',220],
    ';':['Semicolon',186],"'":['Quote',222],',':['Comma',188],'.':['Period',190],
    '/':['Slash',191],'`':['Backquote',192]};
  const shifted = '~!@#$%^&*()_+{}|:"<>?';
  const bases   = '`1234567890-=[]\\;\',./';
  function keyFor(character) {
    let c=character, shift=false;
    if (/[A-Z]/.test(c)) shift=true;
    const i=shifted.indexOf(c); if(i>=0){c=bases[i];shift=true;}
    let code, keyCode;
    if (/^[a-zA-Z]$/.test(c)) {code='Key'+c.toUpperCase();keyCode=c.toUpperCase().charCodeAt(0);}
    else if (/^[0-9]$/.test(c)) {code='Digit'+c;keyCode=c.charCodeAt(0);}
    else if (punctuation[c]) [code,keyCode]=punctuation[c];
    else if (c==='\n' || c==='\r') {code='Enter';keyCode=13;}
    else return null;
    return {key:character,code,keyCode,which:keyCode,shiftKey:shift};
  }
  // The page keyboard is available without opening a menu or invoking the OS.
  const panel = document.createElement('section');
  panel.id = 'mac-keyboard'; panel.setAttribute('aria-label', 'Macintosh keyboard');
  const style = document.createElement('style');
  style.textContent = `
    #mac-keyboard{position:fixed;bottom:0;left:0;right:0;z-index:20;box-sizing:border-box;background:#20252d;color:#f4f6fa;padding:6px max(6px,env(safe-area-inset-right)) max(6px,env(safe-area-inset-bottom)) max(6px,env(safe-area-inset-left));font:16px system-ui,sans-serif;cursor:auto}
    #mac-keyboard *{box-sizing:border-box;cursor:auto}
    #mac-keyboard .keyboard-toolbar{display:flex;align-items:center;justify-content:space-between;gap:8px;max-width:900px;margin:0 auto 6px}
    #mac-keyboard .keyboard-toolbar span{font-size:14px}
    #mac-keyboard button{font:inherit;color:#fff;background:#424b59;border:1px solid #657082;border-radius:5px;min-height:40px;padding:4px;touch-action:manipulation;user-select:none;-webkit-user-select:none}
    #mac-keyboard button:active,#mac-keyboard button[aria-pressed=true]{background:#286fa8;border-color:#9bcaff}
    #mac-keyboard button:focus-visible{outline:2px solid #b0d8ff;outline-offset:1px}
    #mac-keyboard .keyboard-row{display:flex;gap:4px;max-width:900px;margin:4px auto 0}
    #mac-keyboard .keyboard-row button{flex:1;min-width:0}
    #mac-keyboard .keyboard-row .wide{flex:1.6;font-size:14px}
    #mac-keyboard .keyboard-row .space{flex:4}
    #mac-keyboard .keyboard-toolbar button{font-size:14px;padding:4px 10px}
    @media(max-width:420px){#mac-keyboard .keyboard-row{gap:2px}#mac-keyboard button{font-size:14px;min-height:36px}#mac-keyboard .keyboard-toolbar span{font-size:12px}#mac-keyboard .keyboard-row .wide{font-size:12px}}
  `;
  document.head.append(style);
  const toolbar = document.createElement('div'); toolbar.className='keyboard-toolbar';
  const label = document.createElement('span'); label.textContent='Macintosh keyboard';
  const native = document.createElement('button');native.type='button';native.textContent='Device keyboard';
  native.onclick=()=>{reset();editor.focus({preventScroll:true});};
  const toggle = document.createElement('button');toggle.type='button';toggle.id='mac-keyboard-toggle';
  toggle.textContent='Hide keyboard';toggle.setAttribute('aria-expanded','true');toggle.setAttribute('aria-controls','mac-keyboard-keys');
  toolbar.append(label,native,toggle);panel.append(toolbar);
  const keys = document.createElement('div');keys.id='mac-keyboard-keys';panel.append(keys);
  toggle.onclick=()=>{keys.hidden=!keys.hidden;toggle.textContent=keys.hidden?'Show keyboard':'Hide keyboard';toggle.setAttribute('aria-expanded',String(!keys.hidden));fitMacDisplay();};
  const latched={shift:false,command:false,option:false,control:false};
  const specials={
    Escape:['Escape',27],Backspace:['Backspace',8],Tab:['Tab',9],Enter:['Enter',13],
    ArrowLeft:['ArrowLeft',37],ArrowUp:['ArrowUp',38],ArrowDown:['ArrowDown',40],ArrowRight:['ArrowRight',39]
  };
  function button(label,action,wide=false){
    const b=document.createElement('button');b.type='button';b.textContent=label;
    if(wide)b.className='wide';
    b.addEventListener('pointerdown',e=>e.preventDefault());
    b.onclick=action;return b;
  }
  function press(value){
    let init;
    if(specials[value]){const[code,keyCode]=specials[value];init={key:value,code,keyCode,which:keyCode};}
    else {
      const at=bases.indexOf(value);
      const character=latched.shift?(at>=0?shifted[at]:value.toUpperCase()):value;
      init=keyFor(character);
    }
    if(!init)return;
    init.shiftKey=!!(init.shiftKey||latched.shift);init.altKey=latched.command;init.metaKey=latched.option;init.ctrlKey=latched.control;
    stroke(init);
    if(latched.shift){latched.shift=false;panel.querySelector('[data-modifier=shift]').setAttribute('aria-pressed','false');}
  }
  const rows=[
    ['Escape','1','2','3','4','5','6','7','8','9','0','-','=','Backspace'],
    ['Tab','q','w','e','r','t','y','u','i','o','p','[',']','\\'],
    ['a','s','d','f','g','h','j','k','l',';',"'",'Enter' ],
    ['Shift','z','x','c','v','b','n','m',',','.','/'],
    ['Control','Option','Command','Space','ArrowLeft','ArrowUp','ArrowDown','ArrowRight']
  ];
  const names={Escape:'Esc',Backspace:'Delete',Enter:'Return',ArrowLeft:'←',ArrowUp:'↑',ArrowDown:'↓',ArrowRight:'→'};
  for(const values of rows){
    const row=document.createElement('div');row.className='keyboard-row';
    for(const value of values){
      const modifier=value.toLowerCase();let b;
      if(Object.hasOwn(latched,modifier)){
        b=button(value,()=>{latched[modifier]=!latched[modifier];b.setAttribute('aria-pressed',String(latched[modifier]));},true);
        b.dataset.modifier=modifier;b.setAttribute('aria-pressed','false');
      }else{
        b=button(names[value]||value.toUpperCase(),()=>press(value==='Space'?' ':value),value.length>1);
        if(value==='Space')b.className='space';
        if(names[value])b.setAttribute('aria-label',value==='Backspace'?'Delete':value);
      }
      row.append(b);
    }
    keys.append(row);
  }
  for(const event of ['keydown','keyup','keypress','pointerdown','pointerup','mousedown','mouseup','mousemove','click','wheel'])panel.addEventListener(event,e=>e.stopPropagation());
  document.body.append(panel);
  new ResizeObserver(()=>fitMacDisplay()).observe(panel);
  fitMacDisplay();
  let queue=Promise.resolve();
  const delay=()=>new Promise(resolve=>setTimeout(resolve,25));
  function stroke(init) {
    queue=queue.then(async()=>{
      const modifiers=[
        init.shiftKey&&{key:'Shift',code:'ShiftLeft',keyCode:16,which:16},
        init.altKey&&{key:'Alt',code:'AltLeft',keyCode:18,which:18},
        init.metaKey&&{key:'Meta',code:'MetaLeft',keyCode:91,which:91},
        init.ctrlKey&&{key:'Control',code:'ControlLeft',keyCode:17,which:17}
      ].filter(Boolean);
      for(const modifier of modifiers)emit('keydown',modifier);
      emit('keydown',init);await delay();emit('keyup',init);
      for(const modifier of modifiers.reverse())emit('keyup',modifier);
      await delay();
    });
  }
  function text(value) {
    for(const c of value){const init=keyFor(c);if(init)stroke(init);
      else document.getElementById('status').textContent='The touch keyboard currently supports English letters, numbers and punctuation.';}
  }
  let composing=false;
  editor.addEventListener('compositionstart',()=>{composing=true;});
  editor.addEventListener('compositionend',()=>{composing=false;consume();});
  function consume(){if(composing)return;const value=editor.value;text(value.startsWith(' ')?value.slice(1):value);reset();}
  editor.addEventListener('beforeinput', event=>{
    if(composing || event.isComposing)return;
    if(event.inputType==='deleteContentBackward' || event.inputType==='deleteContentForward'){
      event.preventDefault();const forward=event.inputType==='deleteContentForward';
      stroke({key:forward?'Delete':'Backspace',code:forward?'Delete':'Backspace',keyCode:forward?46:8,which:forward?46:8});reset();
    } else if(event.inputType==='insertLineBreak' || event.inputType==='insertParagraph'){
      event.preventDefault();text('\n');reset();
    }
  });
  editor.addEventListener('input',consume);
})();

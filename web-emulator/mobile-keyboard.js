// SPDX-License-Identifier: GPL-2.0-only
// Optional touch keyboard for Mini vMac only. Never focus an editor automatically.
(() => {
  if (window.rtlBackend || !navigator.maxTouchPoints) return;
  const canvas = document.getElementById('canvas');
  const menu = document.getElementById('downloads-menu');
  const command = document.createElement('button');
  command.id = 'touch-keyboard-toggle'; command.type = 'button';
  command.setAttribute('role', 'menuitem'); command.textContent = 'Show keyboard…';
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
  let queue=Promise.resolve();
  const delay=()=>new Promise(resolve=>setTimeout(resolve,25));
  function stroke(init) {
    queue=queue.then(async()=>{
      const shift={key:'Shift',code:'ShiftLeft',keyCode:16,which:16};
      if(init.shiftKey)emit('keydown',shift);
      emit('keydown',init);await delay();emit('keyup',init);
      if(init.shiftKey)emit('keyup',shift);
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

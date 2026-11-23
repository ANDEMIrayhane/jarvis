const messages = document.querySelector('#messages');
const log = document.querySelector('#log');
const prompt = document.querySelector('#prompt');
const clock = document.querySelector('#clock');
const footerClock = document.querySelector('#footer-clock');
function now(){return new Date().toLocaleTimeString('fr-FR',{hour12:false})}
function addLog(text){const line=document.createElement('div');line.textContent=`${now()} ${text}`;log.prepend(line)}
function addMessage(kind,text){const article=document.createElement('article');article.className=`message ${kind}`;article.innerHTML=`<div class="avatar">${kind==='user'?'U':kind==='system'?'!':'J'}</div><div><div class="message-meta">${kind==='user'?'OPERATOR':kind==='system'?'SYSTEM':'JARVIS'} <time>${now()}</time></div><p></p></div>`;article.querySelector('p').textContent=text;messages.appendChild(article);messages.scrollTop=messages.scrollHeight}
async function ask(text){if(!text.trim())return;addMessage('user',text);addLog(`INPUT / ${text}`);prompt.value='';try{let raw;if(window.pywebview?.api) raw=await window.pywebview.api.send_message(text);else raw=JSON.stringify({text:'Mode navigateur : installe [desktop] pour activer le moteur local.',level:'muted'});const reply=typeof raw==='string'?JSON.parse(raw):raw;addMessage(reply.level==='error'?'system':'jarvis',reply.text);addLog(`REPLY / ${reply.level.toUpperCase()}`)}catch(e){addMessage('system','Erreur du pont local. Consulte le journal.');addLog('BRIDGE ERROR')}}
document.querySelector('#composer').addEventListener('submit',e=>{e.preventDefault();ask(prompt.value)});
document.querySelectorAll('[data-command]').forEach(b=>b.addEventListener('click',()=>ask(b.dataset.command)));
document.querySelector('#mic').addEventListener('click',()=>{addMessage('system','Whisper sera activé dans la prochaine tranche audio. Pour l’instant, utilise le champ texte.');addLog('VOICE / STANDBY')});
setInterval(()=>{const t=now();clock.textContent=t;footerClock.textContent=t.slice(0,5)},1000);clock.textContent=now();footerClock.textContent=now().slice(0,5);addLog('LOCAL CONSOLE READY');

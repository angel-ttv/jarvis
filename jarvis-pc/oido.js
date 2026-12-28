/* Oido: di «Jarvis» y te escucha. */
setTimeout(()=>{const SR=window.SpeechRecognition||window.webkitSpeechRecognition;if(!SR)return;
let on=false,r=null,esperando=false,reloj=null;try{on=localStorage.getItem('jv_oido')==='1';}catch(e){}
const b=document.createElement('button');b.type='button';
b.style.cssText='position:fixed;top:14px;right:64px;z-index:50;border:1px solid #2a3550;border-radius:999px;padding:8px 14px;background:#131a28;color:#e6edf7;font:14px system-ui,sans-serif;cursor:pointer';
document.body.appendChild(b);
const pintar=()=>{b.textContent=on?'👂 Diga «Jarvis»':'👂 Activar «Jarvis»';b.style.opacity=on?'1':'.65';};
const guardar=()=>{try{localStorage.setItem('jv_oido',on?'1':'0');}catch(e){}};
function parar(){if(r){r.onend=null;try{r.abort();}catch(x){}r=null;}}
function arrancar(){if(!on||r)return;
  if(ocupado||speechSynthesis.speaking||speechSynthesis.pending){setTimeout(arrancar,800);return;}
  r=new SR();r.lang='es-MX';r.continuous=true;r.interimResults=false;
  r.onresult=e=>{for(let i=e.resultIndex;i<e.results.length;i++){if(e.results[i].isFinal)oir(e.results[i][0].transcript.trim());}};
  r.onend=()=>{r=null;setTimeout(arrancar,400);};
  r.onerror=ev=>{if(ev.error==='not-allowed'||ev.error==='service-not-allowed'){on=false;guardar();pintar();parar();
    estado.textContent='Permita el micrófono para usar «Jarvis».';}};
  try{r.start();}catch(x){r=null;setTimeout(arrancar,1000);}}
function ordenar(txt){esperando=false;parar();enviar(txt);setTimeout(arrancar,1200);}
function oir(txt){const m=txt.match(/\b(jarvis|yarvis|jarbis|harvis|charvis|jervis)\b[\s,.:]*(.*)$/i);
  if(m){const resto=m[2].trim();
    if(resto.length>1)ordenar(resto);
    else{parar();esperando=true;clearTimeout(reloj);reloj=setTimeout(()=>{esperando=false;},9000);
      decir('¿Sí, señor?');setTimeout(arrancar,600);}}
  else if(esperando)ordenar(txt);}
b.onclick=()=>{on=!on;guardar();pintar();if(on){arrancar();estado.textContent='Le escucho cuando diga «Jarvis», señor.';}else{parar();estado.textContent='';}};
pintar();if(on)arrancar();},0);

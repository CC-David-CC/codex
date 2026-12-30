'use strict';
(() => {
 const $=id=>document.getElementById(id);
 const label=(id,value)=>{$(id).textContent=value;};
 const pressed=(id,on)=>$(id).setAttribute('aria-pressed',String(on));
 const link=(id,target)=>{$(id).href=target;};
 const download=(id,path,encoded)=>{
  const a=$(id),name=path.split('/').pop();
  if(a.dataset.source===path)return;
  if(a.href.startsWith('blob:'))URL.revokeObjectURL(a.href);
  a.dataset.source=path;a.download=name;a.href=path;
  if (encoded) {
   const data=Uint8Array.from(atob(encoded),ch=>ch.charCodeAt(0));
   a.href=URL.createObjectURL(new Blob([data],{type:'application/octet-stream'}));
  }
 };
 const cameras=['standard','plan','angle','spin'];
 let current,edited=0,view='standard',viewer,blocked=false;
 const message3D='Drag or use the arrow keys to rotate. Zoom with + and −. Press Home to fit.';
 function render() {
  const p=current,key=p.key,real=view==='spin';
  const mode=edited?'Edited':'Original';
  const suffix=edited?(view==='angle'||view==='plan'?'edited-'+view:'edited'):(view==='angle'||view==='plan'?view:'base');
  $('photo').src='images/'+key+'-'+suffix+'.png';
  $('photo').alt=mode+'. '+p.alt+' '+p.param+' = '+(edited?p.afterDisplay:p.startDisplay)+'.';
  $('model').setAttribute('aria-label',mode+' 3D model. '+p.alt);
  label('mode',mode);
  label('volume',p.volumes[edited]); label('count',p.count);
  label('glb',mode+' GLB');
  download('glb',key+'/'+(edited?'Compare/'+key+' changed':key)+'.glb',window.meshes?.[key]?.[edited]);
  for(const c of cameras)pressed(c,view===c);
  pressed('after',!!edited);pressed('before',!edited);
  $('photo').hidden=real;$('model').hidden=!real;$('zooms').hidden=!real;$('gesture').hidden=!real;
  $('help').hidden=!real&&!blocked;
  if(real) {
   try {
    if (!viewer)viewer=makeViewer($('model'),fallback);
    viewer.show(p,edited);label('help',message3D);
   } catch {fallback();}
  }
 }
 function fallback(){
  blocked=true;view='standard';$('spin').disabled=true;
  label('help','This browser could not open the 3D view. The three still views and the GLB files are available offline.');
  render();
 }
 function prompt(){
  const t=$('notes').checked?current.prompt:current.plain;
  label('request',t);$('request').scrollTop=0;label('result','');
 }
 function choose(p) {
  if(current===p)return;
  current=p;edited=0;view='standard';
  document.title=p.short+' · SolidCraft Studio';
  document.body.style.setProperty('--tone',p.color);
  document.body.style.setProperty('--ink',p.ink);
  for(const [id,field] of Object.entries({topic:'topic',title:'title',intro:'summary',feature:'feature',bonus:'bonus',step3:'check',parameter:'param',before:'startDisplay',after:'afterDisplay'}))label(id,p[field]);
  for(const [i,entry] of window.projects.entries())pressed('project'+i,p===entry);
  for(const [i,v] of p.steps.entries())label('step'+(i+1),v);
  $('before').setAttribute('aria-label','Original '+p.startDisplay);
  $('after').setAttribute('aria-label','Edited '+p.afterDisplay);
  label('where','Start desktop QCodex in the '+p.key+' folder. Choose SolidCraft and send this request. The guide explains which parameter controls the part.');
  label('scriptInfo','To rebuild '+p.key+' from a blank design, run this command in a copy of its folder with the SolidCraft desktop CLI on your path.');
  label('cli',p.cli);
  download('original',p.key+'/'+p.key+'.sc',window.payloads?.[p.key]?.[0]);
  download('version',p.key+'/Compare/'+p.key+' changed.sc',window.payloads?.[p.key]?.[1]);
  download('recipe',p.key+'/Build.json',window.payloads?.[p.key]?.[2]);link('text',p.key+'/Try this.txt');
  prompt();render();
 }
 function pickHash(){
  const wanted=window.projects.find(p=>p.key.toLowerCase()===location.hash.slice(1).toLowerCase());
  choose(wanted||window.projects[0]);
 }
 window.projects.forEach((p,i)=>{
  const b=document.createElement('button');b.id='project'+i;b.type='button';
  b.innerHTML='<span class="thumb"><img alt=""></span><span class="tabname"><span></span></span>';
  b.querySelector('img').src='images/'+p.key+'-base.png';
  b.style.setProperty('--tone',p.color);b.querySelector('.tabname span').textContent=String(i+1).padStart(2,'0');
  b.querySelector('.tabname').append(p.short);b.addEventListener('click',()=>{choose(p);location.hash=p.key;});
  $('projects').append(b);
 });
 for(const c of cameras)$(c).addEventListener('click',()=>{view=c;render();if(view==='spin')$('model').focus({preventScroll:true});});
 for(const [n,id] of ['before','after'].entries())$(id).addEventListener('click',()=>{edited=n;render();});
 $('less').onclick=()=>viewer?.magnify(1/1.22);$('more').onclick=()=>viewer?.magnify(1.22);
 $('reset').onclick=()=>viewer?.reset();
 $('notes').onchange=prompt;
 $('copy').addEventListener('click',async()=>{
  const t=$('request').textContent;
  try {await navigator.clipboard.writeText(t);label('result','Copied');}
  catch{
   const selection=window.getSelection(),range=document.createRange();
   range.selectNodeContents($('request'));selection.removeAllRanges();selection.addRange(range);
   let copied=false;
   try {copied=document.execCommand('copy');} catch {}
   label('result',copied?'Copied':'Text selected. Use your device’s Copy command.');
  }
 });
 addEventListener('hashchange',pickHash);
 pickHash();
})();

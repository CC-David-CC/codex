"use strict";
const byId=id=>document.getElementById(id);
const choices=selector=>[...document.querySelectorAll(selector)];
const press=(buttons,active)=>buttons.forEach(b=>b.setAttribute("aria-pressed",String(b===active)));
const write=(id,value)=>{byId(id).textContent=value};
const poses={
  Start:["Vermilion","0°","#d7422c","This is the saved starting position."],
  Forward:["Orchid","+45°","#b85292","A positive turn brings Orchid to the index. Apricot moves away."],
  Apricot:["Apricot","+45° reversed","#e38c31","Reversing the joint changes the direction. A positive turn now puts Apricot at the index."]
};
let pose="Start",view="top",task="turn";
function picture(){
  const cut=task==="inspect";
  const state=task==="turn"?pose:"Start";
  const [colour,angle]=poses[state];
  byId("model").hidden=cut;
  byId("section").toggleAttribute("hidden",!cut);
  document.querySelector(".views").hidden=cut;
  byId("model").src="Views/"+state+"-"+view+".png";
  byId("model").alt="SolidCraft "+(view==="iso"?"angled":"top")+" view. The fixed red pointer marks "+colour+".";
  write("view-name",cut?"Section diagram":"SolidCraft render");
  write("readout",cut?"Z = 10 mm":task==="fit"?"Original · Ø 93.70":task==="power"?"Start · 0°":colour+" · "+angle);
  press([byId("iso"),byId("top")],byId(view));
}
const setPose=button=>{
  pose=button.dataset.pose;
  press(choices("[data-pose]"),button);
  const [colour,,fill,hint]=poses[pose];
  document.querySelector(".colour").style.backgroundColor=fill;
  write("swatch",colour);
  write("direction",hint);
  picture();
};
function millimetres(v){return (v/100).toFixed(2)}
function compute(){
  // Integer hundredths keep exact endpoints at 0.25 and 0.75 inside the allowed band.
  const d=Number(byId("diameter").value);
  const gap=9400-d,low=gap-20,high=gap+20;
  const pass=low>=25&&high<=75;
  write("size",millimetres(d)+" mm");
  write("fit-status",pass?(gap===50?"Meets the target":"Within limits · Off target"):"Outside the allowed range");
  write("limits","Nominal "+millimetres(gap)+" mm. Worst case "+millimetres(low)+" to "+millimetres(high)+" mm.");
  const range=byId("range");
  range.style.left=low+"%";
  range.style.width=high-low+"%";
  range.classList.toggle("warn",!pass);
  byId("fit-status").closest(".result").classList.toggle("warn",!pass);
  byId("diameter").setAttribute("aria-valuetext",millimetres(d)+" millimetres");
}
function energy(accept){
  press([byId("reject"),byId("accept")],byId(accept?"accept":"reject"));
  write("route",accept?"Accepted by supply":"Rejected by supply");
  write("power-status",accept?"Motor passes · No supply warning":"Motor passes · Supply warning");
  write("power-note",accept?
    "The supply takes back 18.393 µJ. Winding heat stays the same.":
    "The supply cannot take back 18.393 µJ. With no other path the supply voltage rises. The model does not say where that energy ends up.");
  byId("power-status").closest(".result").classList.toggle("warn",!accept);
}
function clearMessage(){
  write("copy-status","");
  byId("fallback").hidden=true;
  byId("fallback").value="";
}
function pick(button){
  task=button.dataset.task;
  press(choices("[data-task]"),button);
  choices(".details>section").forEach(s=>s.hidden=s.id!==task);
  write("task-name",button.lastChild.nodeValue.trim());
  write("prompt",workshop[task]);
  clearMessage();
  picture();
}
async function copy(guided){
  const source=workshop[task];
  const value=guided?workshop.guide+"\n\n"+source:source;
  clearMessage();
  try{
    await navigator.clipboard.writeText(value);
    if(workshop[task]===source)write("copy-status",guided?"Copied the guide and request.":"Copied the request.");
  }catch{
    if(workshop[task]!==source)return;
    const area=byId("fallback");
    area.value=value;
    area.hidden=false;
    area.focus();
    area.select();
    write("copy-status","The text is selected. Use Copy on your device.");
  }
}
choices("[data-pose]").forEach(b=>b.onclick=()=>setPose(b));
choices("[data-task]").forEach(b=>b.onclick=()=>pick(b));
for(const v of ["top","iso"])byId(v).onclick=()=>{view=v;picture()};
byId("diameter").oninput=compute;
byId("original").onclick=()=>{byId("diameter").value=9370;compute()};
byId("solution").onclick=()=>{byId("diameter").value=9350;compute()};
byId("reject").onclick=()=>energy(false);
byId("accept").onclick=()=>energy(true);
byId("copy").onclick=()=>copy(false);
byId("guided").onclick=()=>copy(true);
compute();
energy(false);
pick(choices("[data-task]")[0]);

// An extracted file URL has an opaque origin in some browsers. Offer the unchanged
// workshop originals as local downloads even when links to neighbouring files are blocked.
if(location.protocol==="file:"){
  for(const link of choices("a[download]")){
    const file=link.getAttribute("href");
    const name=file.split("/").pop();
    if(!Object.hasOwn(originalFiles,file))continue;
    link.download=name;
    link.addEventListener("click",event=>{
      event.preventDefault();
      const bytes=Uint8Array.from(atob(originalFiles[file]),s=>s.charCodeAt(0));
      const url=URL.createObjectURL(new Blob([bytes],{type:"application/octet-stream"}));
      const a=document.createElement("a");
      a.href=url;
      a.download=name;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),15000);
    });
  }
}

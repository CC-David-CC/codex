'use strict';
// The supplied GLBs store SolidCraft vertices in mm, Z-up. Their scene root
// converts to metres and Y-up for other viewers. Use the original coordinates.
function makeViewer(canvas, lost) {
 const gl = canvas.getContext('webgl2', {alpha:true, antialias:true, preserveDrawingBuffer:true});
 if (!gl) throw Error('WebGL 2 is unavailable');
 const program = gl.createProgram();
 function add(type, source) {
  const sh=gl.createShader(type);
  gl.shaderSource(sh,source); gl.compileShader(sh);
  if (!gl.getShaderParameter(sh,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(sh));
  gl.attachShader(program,sh); gl.deleteShader(sh);
 }
 add(gl.VERTEX_SHADER, `#version 300 es
 layout(location=0) in vec3 position;
 layout(location=1) in vec3 normal;
 uniform vec3 center, rightDir, upDir, eyeDir, projection;
 out vec3 N;
 void main(){
   vec3 p=position-center;
   gl_Position=vec4(vec3(dot(p,rightDir),dot(p,upDir),-dot(p,eyeDir))*projection,1.);
   N=vec3(dot(normal,rightDir),dot(normal,upDir),dot(normal,eyeDir));
 }`);
 add(gl.FRAGMENT_SHADER, `#version 300 es
 precision highp float;
 in vec3 N;
 uniform vec3 albedo, glow;
 uniform float metal, rough;
 out vec4 color;
 vec3 srgb(vec3 x) {
  return mix(12.92*x,1.055*pow(x, vec3(1./2.4))-.055,step(vec3(.0031308),x));
 }
 void main(){
   vec3 n=normalize(N);
   vec3 key=normalize(vec3(-.62,.85,1.05));
   vec3 fill=normalize(vec3(.93,-.4,.2));
   vec3 back=normalize(vec3(.6,.74,-.35));
   vec3 v=vec3(0.,0.,1.);
   float shade=.35+.68*max(0.,dot(n,key))+.2*max(0.,dot(n,fill))+.25*max(0.,dot(n,back));
   vec3 lobe=mix(vec3(.13),albedo,metal);
   float spec=pow(max(0.,dot(n,normalize(key+v))),mix(110.,8.,rough));
   float rim=pow(1.-max(0.,n.z),3.);
   float strip=pow(max(0.,dot(n,normalize(back+v))),18.);
   vec3 lit=albedo*shade + lobe*(.72*spec+.44*strip+.21*rim) + .36*glow;
   color=vec4(srgb(clamp(lit,0.,1.)),1.);
 }`);
 gl.linkProgram(program);
 if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
 const loc = Object.fromEntries(['center','rightDir','upDir','eyeDir','projection','albedo','glow','metal','rough'].map(s=>[s,gl.getUniformLocation(program,s)]));
 gl.useProgram(program); gl.enable(gl.DEPTH_TEST); gl.clearColor(0,0,0,0);
 let buffers=[], parts=[], yaw,pitch,zoom, scene, drag, frame=0;
 function pack(where, data) {
  const b=gl.createBuffer();buffers.push(b);gl.bindBuffer(where,b);gl.bufferData(where,data,gl.STATIC_DRAW);
 }
 function geometry(encoded) {
  parts.forEach(p=>gl.deleteVertexArray(p.vao)); buffers.forEach(b=>gl.deleteBuffer(b));buffers=[];parts=[];
  const raw=Uint8Array.from(atob(encoded),x=>x.charCodeAt(0));
  const header = new DataView(raw.buffer);
  if(header.getUint32(0,true)!==0x46546c67||header.getUint32(4,true)!==2)throw Error('Invalid GLB');
  const size = header.getUint32(12,true);
  const doc=JSON.parse(new TextDecoder().decode(raw.subarray(20,20+size)));
  function read(index) {
   const a=doc.accessors[index],view=doc.bufferViews[a.bufferView],offset=28+size+(view.byteOffset||0)+(a.byteOffset||0);
   if(view.byteStride||a.sparse||view.buffer!==0)throw Error('Unexpected vertex data');
   if (a.type==='VEC3' && a.componentType===gl.FLOAT)return new Float32Array(raw.buffer,offset,a.count*3);
   if (a.type==='SCALAR' && a.componentType===gl.UNSIGNED_INT)return new Uint32Array(raw.buffer,offset,a.count);
   throw Error('Unexpected vertex type');
  }
  for (const node of doc.nodes) {
   if (node.mesh===undefined)continue;
   for(const p of doc.meshes[node.mesh].primitives) {
    const vao=gl.createVertexArray();gl.bindVertexArray(vao);
    [p.attributes.POSITION,p.attributes.NORMAL].forEach((id,i)=>{
     pack(gl.ARRAY_BUFFER,read(id));gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,0,0);
    });
    const ids=read(p.indices);pack(gl.ELEMENT_ARRAY_BUFFER,ids);
    const m=doc.materials[p.material],mat=m.pbrMetallicRoughness;
    parts.push({vao,count:ids.length,color:mat.baseColorFactor.slice(0,3),glow:m.emissiveFactor||[0,0,0],
      metal:mat.metallicFactor??0,rough:mat.roughnessFactor??.4});
   }
  }
  gl.bindVertexArray(null);
 }
 const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
 function draw() {
  frame=0;
  if (!scene || canvas.hidden || !canvas.clientWidth || !canvas.clientHeight)return;
  const factor=Math.min(devicePixelRatio||1,2),w=Math.round(canvas.clientWidth*factor),h=Math.round(canvas.clientHeight*factor);
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
  gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  const a=Math.sin(yaw),b=Math.cos(yaw),s=Math.sin(pitch),t=Math.cos(pitch);
  const scale=.87*Math.min(w,h)/scene.radius*zoom;
  gl.uniform3fv(loc.center,scene.center);
  gl.uniform3f(loc.rightDir,b,a,0);gl.uniform3f(loc.upDir,-a*s,b*s,t);gl.uniform3f(loc.eyeDir,a*t,-b*t,s);
  gl.uniform3f(loc.projection,scale/w,scale/h,.88/scene.radius);
  for(const p of parts){
   gl.bindVertexArray(p.vao);gl.uniform3fv(loc.albedo,p.color);gl.uniform3fv(loc.glow,p.glow);
   gl.uniform1f(loc.metal,p.metal);gl.uniform1f(loc.rough,p.rough);
   gl.drawElements(gl.TRIANGLES,p.count,gl.UNSIGNED_INT,0);
  }
  gl.bindVertexArray(null);
 }
 function render(){if(!frame)frame=requestAnimationFrame(draw);}
 function reset(){
  yaw=scene.yaw;pitch=scene.pitch;zoom=1;
  render();
 }
 function rotate(dx,dy){yaw-=dx;pitch=clamp(pitch+dy,-Math.PI*.5,Math.PI*.5);render();}
 function magnify(factor){zoom=clamp(zoom*factor,.5,4);render();}
 canvas.addEventListener('pointerdown',e=>{
  if(e.button!==0||drag)return;
  drag={x:e.clientX,y:e.clientY,id:e.pointerId};canvas.focus({preventScroll:true});canvas.setPointerCapture(e.pointerId);
 });
 canvas.addEventListener('lostpointercapture',()=>{drag=null;});
 canvas.addEventListener('pointermove',e=>{
  if(!drag||drag.id!==e.pointerId)return;
  rotate((e.clientX-drag.x)*.011,(e.clientY-drag.y)*.011);drag.x=e.clientX;drag.y=e.clientY;
 });
 canvas.addEventListener('dblclick',reset);
 canvas.addEventListener('keydown',e=>{
  const keys={ArrowLeft:()=>rotate(-.15,0),ArrowRight:()=>rotate(.15,0),ArrowUp:()=>rotate(0,.15),ArrowDown:()=>rotate(0,-.15),
    Home:reset,'+':()=>magnify(1.2),'=':()=>magnify(1.2),'-':()=>magnify(1/1.2)};
  if(Object.hasOwn(keys,e.key)){e.preventDefault();keys[e.key]();}
 });
 canvas.addEventListener('webglcontextlost',lost);
 new ResizeObserver(render).observe(canvas);
 return {reset,magnify,show(item,n) {
  const different=scene!==item.camera;
  scene=item.camera;
  geometry(window.meshes[item.key][n]);
  if(different)reset();
  render();
 }};
}

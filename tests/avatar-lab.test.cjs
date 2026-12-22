// Runs without browser/network: node tests/avatar-lab.test.cjs
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const js = fs.readFileSync(require('node:path').join(__dirname,'../static/nova-avatar-lab.js'),'utf8');
function harness(mode) {
  const nodes = new Map();
  const node = () => ({dataset:{},textContent:'',checked:false,disabled:false,remove(){this.removed=true;}});
  const host=node(), buttons=[0,1,2].map(i=>({...node(),dataset:{demo:String(i)}}));
  host.querySelector=sel=>{if (!nodes.has(sel))nodes.set(sel,node());return nodes.get(sel)};
  host.querySelectorAll=()=>mode==='demo'?buttons:[];
  const context={drawImage(){},clearRect(){},save(){},restore(){},translate(){},scale(){},fillRect(){},createRadialGradient(){return{addColorStop(){}}}};
  host.querySelector('canvas').getContext=()=>context;
  const home={insertAdjacentElement(_,h){assert.equal(h,host)}};
  let i=0;const timers=new Map(), frames=new Map();let now=0;
  let released=0, disconnected=0, connections=0;
  class AudioContext {
    resume(){return Promise.resolve()}
    close(){released++;return Promise.resolve()}
    createMediaStreamSource(){return{connect(){connections++},disconnect(){disconnected++}}}
    createAnalyser(){return{disconnect(){},getFloatTimeDomainData(a){a.fill(.1)}}}
  }
  class Image { constructor(){this.complete=true;this.naturalWidth=720;} }
  const sandbox={URLSearchParams,Math,Float32Array,Image,matchMedia:()=>({matches:false}),performance:{now:()=>now},location:{search:mode==='live'?'?avatarLab=1':''},window:{AudioContext},document:{hidden:false,getElementById:id=>id==='nova-avatar-demo'&&mode==='demo'?host:id==='novaHome'&&mode==='live'?home:null,createElement:type=>type==='section'?host:{getContext:()=>context}},requestAnimationFrame:f=>{frames.set(++i,f);return i},cancelAnimationFrame:k=>frames.delete(k),setTimeout:(f,ms)=>{timers.set(++i,{f,ms});return i},clearTimeout:k=>timers.delete(k)};
  vm.runInNewContext(js,sandbox);
  const state=()=>host.dataset.state||'idle';
  const advance=ms=>{for(const [id,t] of [...timers])if(t.ms<=ms){timers.delete(id);t.f()}};
  return {host,buttons,state,advance,timers,frames,sandbox,stats:()=>({released,disconnected,connections}),setNow:n=>{now=n}};
}
{
 const h=harness('normal');assert.equal(h.sandbox.window.NovaAvatarLab,undefined);assert.equal(h.frames.size,0);
}
{
 const h=harness('demo');h.buttons[0].onclick();assert.equal(h.state(),'listening');
 h.advance(1000);assert.equal(h.state(),'thinking');h.advance(1800);assert.equal(h.state(),'speaking');
 h.host.querySelector('[data-stop]').onclick();assert.equal(h.state(),'idle');assert.equal(h.timers.size,0);
 h.buttons[1].onclick();h.buttons[2].onclick();assert.equal(h.timers.size,3);h.advance(100000);assert.equal(h.state(),'idle');
}
{
 const h=harness('live'),a=h.sandbox.window.NovaAvatarLab;assert.ok(a);
 a.prepare();assert.equal(h.state(),'connecting');a.attach({});assert.equal(h.stats().connections,1);
 a.event('input_audio_buffer.speech_started');assert.equal(h.state(),'listening');
 h.setNow(100);a.event('input_audio_buffer.speech_stopped');assert.equal(h.state(),'thinking');
 h.setNow(350);a.event('output_audio_buffer.started');assert.equal(h.state(),'speaking');
 assert.match(h.host.querySelector('.nal-timing').textContent,/250 ms/);
 // Draw one frame using a dummy canvas, including the audio analyzer.
 const frame=[...h.frames.values()][0];frame(500);
 a.event('output_audio_buffer.cleared');assert.equal(h.state(),'listening');
 a.reset();assert.equal(h.state(),'idle');assert.equal(h.stats().released,1);
 h.host.querySelector('[data-off]').onclick();assert.equal(h.sandbox.window.NovaAvatarLab,null);assert.equal(h.host.removed,true);
}
console.log('PASS: default off, scripted states, cancellation, live lifecycle, response timing, audio cleanup');

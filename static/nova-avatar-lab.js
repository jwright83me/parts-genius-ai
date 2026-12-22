/* Local avatar renderer: no network, microphone, storage, or provider calls. */
(() => {
  'use strict';
  const labels = {idle:'Ready', connecting:'Connecting', listening:'Listening', thinking:'Thinking', speaking:'Speaking'};
  const replies = [
    ['My Jeep has a check engine light.', 'Let’s narrow it down. What is the exact diagnostic code, and is the light steady or flashing?'],
    ['How do I know if my battery is weak?', 'Start with a battery and charging-system test. Tell me the year, make, model and engine so we can narrow down the problem.'],
    ['My brakes feel soft.', 'Please avoid driving if braking feels reduced. Have the vehicle inspected safely before replacing any parts.']
  ];
  function mount(host, {live = false} = {}) {
    if (host.dataset.mounted) return;
    host.dataset.mounted = 'true';
    host.innerHTML = `<div class="nal-head"><div><h2>Nova · Avatar Lab</h2><p>${live ? 'Experimental face-to-face mode' : 'Offline conversation preview'}</p></div><span class="nal-ai">AI assistant</span></div>
      <div class="nal-stage"><canvas width="432" height="480" role="img" aria-label="Animated portrait of Nova"></canvas><div class="nal-fallback">Nova portrait loading…</div><div class="nal-status" role="status" aria-live="polite">Ready</div></div>
      <div class="nal-body"><p class="nal-line" aria-live="polite">${live ? 'Use the existing Talk to Nova button to begin a metered voice session. This experiment adds no avatar-service charges.' : 'Select a sample question to watch a scripted exchange. No AI service or microphone is used.'}</p>
      <div class="nal-actions">${live ? '<button type="button" data-off>Close avatar lab</button>' : replies.map(([q],i)=>`<button type="button" data-demo="${i}">${q}</button>`).join('')+'<button type="button" data-stop disabled>Stop preview</button>'}</div>
      <label class="nal-motion"><input type="checkbox" data-motion> Reduce motion</label>
      <div class="nal-timing" aria-live="polite"></div><small class="nal-detail">Portrait animation · approximate mouth motion, not phoneme-accurate lip sync.</small></div>`;
    const canvas = host.querySelector('canvas'), ctx = canvas.getContext('2d');
    const fallback = host.querySelector('.nal-fallback'), status = host.querySelector('.nal-status');
    const timing=host.querySelector('.nal-timing');
    const line = host.querySelector('.nal-line'), reduced = host.querySelector('[data-motion]');
    const picture = new Image();
    picture.src = '/static/nova-portrait.webp';
    const source = document.createElement('canvas'); source.width=720; source.height=960;
    const sc = source.getContext('2d');
    const frame = document.createElement('canvas'); frame.width=720; frame.height=960;
    const fc = frame.getContext('2d');
    let turnEnded=null;
    let ready=false, dead=false, raf=0, state='idle', level=0, mouth=0, nextBlink=0, blinkStart=-1000;
    let audioCtx=null, input=null, analyser=null, samples=null, timers=[], generation=0, demo=false;
    const setState = s => { if (dead || !(s in labels)) return; state=s; status.textContent=labels[s]; host.dataset.state=s; if(s!=='speaking') level=0; };
    // Feathered, localized resampling of the original image. No new identity or face assets.
    const region=document.createElement('canvas'), rc=region.getContext('2d');
    function warp(x,y,w,h,amount) {
      if (Math.abs(amount)<0.015) return;
      region.width=w; region.height=h;
      const center=h/2;
      for(let j=0;j<h;j++){
        const rel=(j-center)/center;
        const srcY=Math.max(0,Math.min(h-1,j-amount*rel*Math.cos(rel*Math.PI/2)*center));
        rc.drawImage(source,x,y+srcY,w,1,0,j,w,1);
      }
      rc.globalCompositeOperation='destination-in';
      // Elliptical feather avoids a visible rectangular border.
      rc.save(); rc.translate(w/2,h/2); rc.scale(w/2,h/2);
      const g=rc.createRadialGradient(0,0,0.25,0,0,1);
      g.addColorStop(0,'#fff');g.addColorStop(.7,'#fff');g.addColorStop(1,'transparent');
      rc.fillStyle=g;rc.fillRect(-1,-1,2,2);rc.restore();
      rc.globalCompositeOperation='source-over';fc.drawImage(region,x,y);
    }
    reduced.checked=matchMedia('(prefers-reduced-motion: reduce)').matches;
    function tick(t){
      if(dead)return;
      raf=requestAnimationFrame(tick);
      if(!ready || !ctx || !sc || !fc || !rc || document.hidden)return;
      if(analyser && state==='speaking'){
        analyser.getFloatTimeDomainData(samples);
        let sum=0;for(const sample of samples)sum+=sample*sample;
        level=Math.min(1,Math.sqrt(sum/samples.length)*9);
      } else if(demo && state==='speaking') {
        level=(.3+.7*Math.abs(Math.sin(t*.016)*Math.sin(t*.009)));
      } else level=0;
      mouth += (level-mouth)*.27;
      if(t>nextBlink){blinkStart=t;nextBlink=t+2700+Math.random()*2800;}
      const blink=Math.max(0,1-Math.abs((t-blinkStart)/95-1));
      fc.drawImage(source,0,0);
      if(!reduced.checked){
        warp(269,315,105,48, .66*mouth);
        warp(238,224,63,35,-.90*blink);
        warp(337,224,63,35,-.90*blink);
      }
      const motion=reduced.checked?0:Math.sin(t/2200);
      // Crop excludes the portrait's baked-in navigation and hologram UI.
      ctx.drawImage(frame,155+motion*1.8,68+motion*1.1,340,378,0,0,432,480);
    }
    picture.onload=()=>{sc.drawImage(picture,0,0,720,960);ready=true;fallback.hidden=true;};
    picture.onerror=()=>{fallback.textContent='Portrait unavailable. Conversation controls remain usable.';};
    if(picture.complete && picture.naturalWidth){sc.drawImage(picture,0,0,720,960);ready=true;fallback.hidden=true;}
    raf=requestAnimationFrame(tick);
    const clearDemo=()=>{generation++;timers.forEach(clearTimeout);timers=[];demo=false;const stop=host.querySelector('[data-stop]');if(stop)stop.disabled=true;};
    function time(fn,ms,gen){timers.push(setTimeout(()=>{if(!dead && generation===gen)fn();},ms));}
    host.querySelectorAll('[data-demo]').forEach(button=>button.onclick=()=>{
      clearDemo();demo=true;const gen=generation;const [q,a]=replies[Number(button.dataset.demo)];
      host.querySelector('[data-stop]').disabled=false;
      setState('listening');line.textContent='You: '+q;
      time(()=>{setState('thinking');line.textContent='Nova is considering your question…';},1000,gen);
      time(()=>{setState('speaking');line.textContent='Nova: '+a;},1800,gen);
      time(()=>{clearDemo();setState('idle');},1800+Math.max(3000,a.length*46),gen);
    });
    const stop=host.querySelector('[data-stop]');
    if(stop)stop.onclick=()=>{clearDemo();setState('idle');line.textContent='Preview stopped.';};
    function releaseAudio(){
      if(input)try{input.disconnect();}catch{}
      if(analyser)try{analyser.disconnect();}catch{}
      input=analyser=samples=null;
      if(audioCtx){audioCtx.close().catch(()=>{});audioCtx=null;}
    }
    const api={
      prepare(){if(!live||dead)return;releaseAudio();try{const AC=window.AudioContext||window.webkitAudioContext;if(AC){audioCtx=new AC();audioCtx.resume().catch(()=>{});}}catch{}setState('connecting');},
      attach(stream){if(!live||dead||!audioCtx||!stream)return;try{
        input?.disconnect();analyser?.disconnect();input=audioCtx.createMediaStreamSource(stream);analyser=audioCtx.createAnalyser();analyser.fftSize=512;samples=new Float32Array(512);input.connect(analyser);
        // Deliberately not connected to destination: existing audio element remains the sole playback path.
      }catch{analyser=null;}},
      event(type){if(!live||dead)return;
        if(type==='input_audio_buffer.speech_started'){turnEnded=null;setState('listening');}
        else if(type==='input_audio_buffer.speech_stopped'){turnEnded=performance.now();setState('thinking');}
        else if(type==='response.created')setState('thinking');
        else if(type==='output_audio_buffer.started'){if(turnEnded!==null){timing.textContent='Last voice response: '+Math.round(performance.now()-turnEnded)+' ms (turn-end to audio-buffer start)';turnEnded=null;}setState('speaking');}
        else if(type==='output_audio_buffer.stopped'||type==='output_audio_buffer.cleared')setState('listening');
      },
      reset(){if(dead)return;releaseAudio();turnEnded=null;setState('idle');},
      destroy(){if(dead)return;clearDemo();releaseAudio();dead=true;cancelAnimationFrame(raf);host.remove();}
    };
    const off=host.querySelector('[data-off]');if(off)off.onclick=()=>{api.destroy();window.NovaAvatarLab=null;};
    return api;
  }
  if(document.getElementById('nova-avatar-demo')) mount(document.getElementById('nova-avatar-demo'));
  else if(new URLSearchParams(location.search).get('avatarLab')==='1'){
    const home=document.getElementById('novaHome');
    if(home){const host=document.createElement('section');host.className='nal';home.insertAdjacentElement('afterend',host);window.NovaAvatarLab=mount(host,{live:true});}
  }
})();

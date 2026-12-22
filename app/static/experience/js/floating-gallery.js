// The clip carousel. It moves on by itself, follows a finger or the mouse, and the clip in the middle plays.
// The cards stay real buttons, so the keyboard and screen readers work them too.
export function createFloatingGallery(cards,asset){
 const region=document.getElementById('floating-gallery'),stage=document.getElementById('film-stage'),items=[...stage.querySelectorAll('[data-film]')];
 const dialog=document.getElementById('film-dialog'),player=document.getElementById('film-player');
 const previous=document.getElementById('film-prev'),next=document.getElementById('film-next'),fill=document.querySelector('#film-progress i'),source=document.getElementById('film-source-link');
 const count=cards.length,wrap=i=>((i%count)+count)%count;
 const REACH=3.4;          // cards this far from the middle are drawn; the rest wait out of sight
 const HOLD=5200;          // ms a clip stays in the middle before the carousel moves on
 const QUIET=9000;         // ms it waits after someone touches it
 // pos is where the carousel is (it can sit between two cards); goal is the card it is heading for.
 let pos=0,goal=0,active=-1,step=300,drawn=NaN,last=0,arrivedAt=0,touchedAt=-1e9,hover=false,visible=false;
 let drag=null,moved=false,showing=-1,invoker=null,playing=null,filled=-1;
 const listeners=[];const on=(el,type,fn,options)=>{el.addEventListener(type,fn,options);listeners.push(()=>el.removeEventListener(type,fn,options));};
 const settled=()=>Math.abs(goal-pos)<.02;
 function measure(){step=(items[0]?.offsetWidth||300)+Math.max(14,Math.min(34,innerWidth*.024));drawn=NaN;}
 function load(index){const image=items[index]?.querySelector('img');if(image&&!image.src){image.decoding='async';image.src=image.dataset.src;image.decode?.().catch(()=>{});image.addEventListener('error',()=>{if(image.src!==image.dataset.fallback)image.src=image.dataset.fallback;},{once:true});}}
 // The words and the buttons follow the card in the middle.
 function label(){
  items.forEach((item,i)=>{const button=item.querySelector('button'),mine=i===active;item.classList.toggle('is-selected',mine);
   button.tabIndex=mine?0:-1;button.setAttribute('aria-label',`${mine?'Play':'Select'} ${cards[i].title}`);button.setAttribute('aria-pressed',String(mine));});
  previous.disabled=next.disabled=count<2;
  document.getElementById('film-counter').textContent=`${String(active+1).padStart(2,'0')} / ${String(count).padStart(2,'0')}`;
  document.getElementById('selected-film-title').textContent=cards[active].title;document.getElementById('selected-film-tags').textContent=cards[active].tags;
 }
 function draw(){
  if(pos===drawn)return;drawn=pos;
  items.forEach((item,i)=>{let d=wrap(i-pos);if(d>count/2)d-=count;const far=Math.abs(d),near=far<=REACH;
   if(item.classList.contains('is-near')!==near)item.classList.toggle('is-near',near);if(!near)return;load(i);
   item.style.setProperty('--card-x',`${(d*step).toFixed(1)}px`);item.style.setProperty('--card-s',(1-Math.min(1,far)*.1).toFixed(3));
   item.style.setProperty('--card-o',(1-Math.min(1,far)*.52).toFixed(3));item.style.zIndex=String(10-Math.round(far));});
  const middle=wrap(Math.round(pos));if(middle!==active){active=middle;label();}
 }
 // Only the middle card plays, and only while the carousel is at rest and on screen.
 function show(index){
  if(index===showing)return;
  if(showing>=0){const old=items[showing];old.classList.remove('is-playing');old.querySelector('video')?.pause();}
  showing=index;if(index<0||!cards[index].src)return;
  const item=items[index];let clip=item.querySelector('video');
  if(!clip){clip=document.createElement('video');clip.muted=true;clip.defaultMuted=true;clip.loop=true;clip.playsInline=true;clip.preload='auto';clip.tabIndex=-1;clip.setAttribute('aria-hidden','true');clip.disablePictureInPicture=true;
   clip.addEventListener('playing',()=>{if(showing===index)item.classList.add('is-playing');});clip.src=asset(cards[index].src);item.querySelector('button').append(clip);}
  else if(!clip.paused||clip.readyState>2)item.classList.add('is-playing');
  clip.play().catch(()=>{});
 }
 const touched=()=>{touchedAt=performance.now();};
 function go(to){goal=to;arrivedAt=0;}
 function select(index){let d=wrap(index-Math.round(goal));if(d>count/2)d-=count;go(Math.round(goal)+d);touched();}
 function close(){if(dialog.open)dialog.close();}
 function play(button){const card=cards[active];invoker=button;player.replaceChildren();document.getElementById('film-dialog-title').textContent=card.title;
  if(source)source.href=card.link;show(-1);
  // The window takes the shape of the clip: an upright clip gets an upright window, not a wide black box.
  const still=items[active]?.querySelector('img'),shape=(w,h)=>{if(!w||!h)return;dialog.classList.toggle('is-upright',h>w);dialog.style.setProperty('--film-ar',`${w}/${h}`);};
  dialog.classList.remove('is-upright');dialog.style.removeProperty('--film-ar');if(card.src)shape(still?.naturalWidth,still?.naturalHeight);dialog.showModal();
  if(card.src){const v=document.createElement('video');v.controls=true;v.playsInline=true;v.loop=true;v.preload='metadata';v.src=asset(card.src);v.poster=asset(card.poster);v.setAttribute('aria-label',card.title);player.append(v);playing=v;
   v.addEventListener('loadedmetadata',()=>{shape(v.videoWidth,v.videoHeight);if(card.start)v.currentTime=Math.min(card.start,Math.max(0,v.duration-.1));},{once:true});
   v.addEventListener('error',()=>{const p=document.createElement('p');p.textContent='This film is unavailable right now. You can still view its details or contact us.';player.replaceChildren(p);},{once:true});v.play().catch(()=>{});
  }else if(card.youtube_id){const frame=document.createElement('iframe');frame.src=`https://www.youtube-nocookie.com/embed/${encodeURIComponent(card.youtube_id)}?autoplay=1&rel=0`;frame.title=card.title;frame.allow='autoplay; fullscreen; picture-in-picture';frame.allowFullscreen=true;player.append(frame);playing=frame;
  }else{const p=document.createElement('p');p.textContent='This film will be available soon. Explore the collection or ask us about your session.';player.append(p);}
 }
 on(previous,'click',()=>{go(Math.round(goal)-1);touched();});on(next,'click',()=>{go(Math.round(goal)+1);touched();});
 on(document.getElementById('play-selected-film'),'click',e=>play(e.currentTarget));
 items.forEach((item,i)=>on(item.querySelector('button'),'click',e=>{if(moved){moved=false;e.preventDefault();return;}if(i===active&&settled())play(e.currentTarget);else select(i);}));
 on(region,'keydown',e=>{const cardFocus=e.target.classList.contains('film-select');if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();go(Math.round(goal)+(e.key==='ArrowRight'?1:-1));touched();}if(e.key==='Home'){e.preventDefault();select(0);}if(e.key==='End'){e.preventDefault();select(count-1);}
  if(cardFocus&&['ArrowLeft','ArrowRight','Home','End'].includes(e.key))items[wrap(Math.round(goal))].querySelector('button').focus({preventScroll:true});});
 // Dragging: the cards stay under the finger. A sideways drag takes hold after 8px; an up-and-down one is left to the page.
 on(stage,'pointerdown',e=>{if(e.button)return;moved=false;drag={id:e.pointerId,x:e.clientX,y:e.clientY,from:pos,at:performance.now(),lastX:e.clientX,speed:0,held:false};});
 on(window,'pointermove',e=>{if(!drag||e.pointerId!==drag.id)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(!drag.held){if(Math.abs(dx)<8)return;if(Math.abs(dy)>Math.abs(dx)){drag=null;return;}drag.held=true;moved=true;region.classList.add('is-dragging');}
  const now=performance.now();drag.speed=.6*drag.speed+.4*(e.clientX-drag.lastX)/Math.max(1,now-drag.at);drag.lastX=e.clientX;drag.at=now;
  pos=drag.from-dx/step;goal=pos;touched();});
 const release=e=>{if(!drag||e.pointerId!==drag.id)return;const d=drag;drag=null;if(!d.held)return;region.classList.remove('is-dragging');
  // A flick carries on a little: where 160ms at the last speed would have taken it, never more than one card past.
  const thrown=Math.max(-1,Math.min(1,-d.speed*160/step));let to=Math.round(pos+thrown);
  if(to===Math.round(d.from)&&Math.abs(pos-d.from)>.16)to+=pos>d.from?1:-1;go(to);touched();};
 on(window,'pointerup',release);on(window,'pointercancel',release);
 on(stage,'dragstart',e=>e.preventDefault());
 on(region,'pointerenter',e=>{if(e.pointerType==='mouse')hover=true;});on(region,'pointerleave',()=>{hover=false;});
 on(region,'focusin',touched);
 on(document.getElementById('close-film'),'click',close);on(dialog,'close',()=>{if(playing?.tagName==='VIDEO'){playing.pause();playing.removeAttribute('src');playing.load();}player.replaceChildren();playing=null;touched();invoker?.focus({preventScroll:true});});
 on(window,'resize',measure);measure();draw();
 return {get active(){return active;},get position(){return pos;},
  // Called once a frame by the page. 'enabled' is false in Still View and for visitors who ask for less motion.
  update(time,enabled){
   const r=stage.getBoundingClientRect();visible=r.bottom>0&&r.top<innerHeight;
   const dt=Math.min(64,last?time-last:16);last=time;
   if(!drag){if(!enabled||settled())pos=goal;else pos+=(goal-pos)*(1-Math.exp(-dt/150));}
   draw();
   const resting=!drag&&settled()&&!dialog.open;
   if(resting&&!arrivedAt)arrivedAt=time;
   if(enabled&&visible&&resting&&!hover&&count>1&&time-touchedAt>QUIET&&time-arrivedAt>HOLD)go(Math.round(goal)+1);
   show(enabled&&visible&&resting?active:-1);
   // The line over the bar: how long the clip in the middle has left before the carousel moves on.
   if(fill){const waiting=enabled&&visible&&resting&&!hover&&count>1,part=waiting?Math.max(0,Math.min(1,(time-Math.max(arrivedAt,touchedAt+QUIET-HOLD))/HOLD)):0,shown=Math.round(part*500)/500;
    if(shown!==filled){filled=shown;fill.style.transform=`scaleX(${shown})`;}}
  },
  pause(){playing?.pause?.();show(-1);},dispose(){close();show(-1);listeners.forEach(off=>off());}};
}

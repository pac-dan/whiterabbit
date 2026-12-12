// The favourites look: headings arrive letter by letter, pictures wipe in, and a
// button makes it snow. Nothing here runs for visitors who ask for less motion,
// and the page reads the same without it.
const root=document.documentElement;
const calm=matchMedia('(prefers-reduced-motion: reduce)');

// Split a heading into words and letters. Screen readers get the plain sentence.
// A heading may hold line breaks; anything richer (a link, a name from the database
// with markup) is left alone.
function split(heading){
 if([...heading.children].some(el=>el.tagName!=='BR'))return false;
 const lines=[''];heading.childNodes.forEach(n=>{if(n.nodeName==='BR')lines.push('');else lines[lines.length-1]+=n.textContent;});
 const clean=lines.map(l=>l.replace(/\s+/g,' ').trim()).filter(Boolean);if(!clean.length)return false;
 let c=0;heading.setAttribute('aria-label',clean.join(' '));heading.textContent='';
 clean.forEach((line,n)=>{
  line.split(' ').forEach((word,i,all)=>{
   const w=document.createElement('span');w.className='look-w';w.setAttribute('aria-hidden','true');
   for(const letter of word){const ch=document.createElement('span');ch.className='look-ch';ch.style.setProperty('--c',c++);ch.textContent=letter;w.append(ch);}
   heading.append(w);if(i<all.length-1)heading.append(' ');
  });
  if(n<clean.length-1)heading.append(document.createElement('br'));
 });
 return true;
}

// On the inner pages the headings are not marked one by one: the page title, each
// section heading and the closing question all arrive the same way.
const EVERY_PAGE='.alpine-main h1,.alpine-main .ap-section-head h2,.alpine-main .story-copy h2,.alpine-main .ap-closing h2,.alpine-main .ap-empty h2';

function reveals(){
 document.querySelectorAll(EVERY_PAGE).forEach(h=>h.setAttribute('data-look-split',''));
 const headings=[...document.querySelectorAll('[data-look-split]')].filter(h=>split(h)||(h.removeAttribute('data-look-split'),false)),wipes=[...document.querySelectorAll('[data-look-wipe],[data-look-rise]')];
 root.classList.add('look-js');
 // Shown when it comes on screen. A jump (a link to #ride, the End key) can carry the page
 // straight past something without it ever being on screen, so anything left above is shown too.
 const pending=new Set([...headings,...wipes]);let queued=false;
 const show=el=>{el.classList.add('is-in');el.parentElement?.querySelector(':scope>.look-label')?.classList.add('is-in');pending.delete(el);seen.unobserve(el);if(!pending.size)removeEventListener('scroll',sweep);};
 const seen=new IntersectionObserver(entries=>{for(const e of entries)if(e.isIntersecting)show(e.target);},{threshold:.15,rootMargin:'0px 0px -6% 0px'});
 function sweep(){if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;for(const el of [...pending])if(el.getBoundingClientRect().bottom<0)show(el);});}
 pending.forEach(el=>seen.observe(el));addEventListener('scroll',sweep,{passive:true});sweep();
}

// Make it snow: flakes over the whole page until the button is pressed again.
function snow(){
 const canvas=document.getElementById('look-snow'),button=document.getElementById('look-snow-toggle'),hero=document.getElementById('summit');
 if(!canvas||!button)return;
 const ctx=canvas.getContext('2d'),label=button.querySelector('span');let flakes=[],w=0,h=0,on=false,frame=0,last=0;
 function size(){const d=Math.min(2,devicePixelRatio||1);w=innerWidth;h=innerHeight;canvas.width=w*d;canvas.height=h*d;ctx.setTransform(d,0,0,d,0,0);
  flakes=Array.from({length:Math.round(Math.min(220,w/6))},()=>({x:Math.random()*w,y:Math.random()*h,r:.8+Math.random()*2.6,v:30+Math.random()*90,s:Math.random()*6.28,d:.35+Math.random()*.65}));}
 function draw(now){frame=requestAnimationFrame(draw);const dt=Math.min(.05,(now-last)/1000||0);last=now;ctx.clearRect(0,0,w,h);ctx.fillStyle='#fff';
  for(const f of flakes){f.y+=f.v*dt;f.s+=dt*1.4;f.x+=Math.sin(f.s)*18*dt+12*dt*f.d;if(f.y>h+4){f.y=-4;f.x=Math.random()*w;}if(f.x>w+4)f.x=-4;
   ctx.globalAlpha=f.d;ctx.beginPath();ctx.arc(f.x,f.y,f.r,0,6.283);ctx.fill();}}
 function set(next){on=next;canvas.hidden=!on;button.setAttribute('aria-pressed',on);label.textContent=on?button.dataset.off:button.dataset.on;root.toggleAttribute('data-snowing',on);
  cancelAnimationFrame(frame);if(on){size();last=performance.now();frame=requestAnimationFrame(draw);}}
 button.hidden=false;button.addEventListener('click',()=>set(!on));
 addEventListener('resize',()=>{if(on)size();});
 document.addEventListener('visibilitychange',()=>{cancelAnimationFrame(frame);if(on&&!document.hidden){last=performance.now();frame=requestAnimationFrame(draw);}});
 // The opening scene already has its own snow and its own buttons; the button waits below it.
 // On a phone it also steps aside while the form is on screen, so it never sits on a field.
 const aside=[hero,matchMedia('(max-width:767px)').matches&&document.getElementById('ride-form')].filter(Boolean),seen=new Set();
 if(aside.length){const io=new IntersectionObserver(es=>{es.forEach(e=>e.isIntersecting?seen.add(e.target):seen.delete(e.target));button.classList.toggle('is-tucked',seen.size>0&&!on);},{threshold:.05});aside.forEach(el=>io.observe(el));}
}

// The film window in the films headline: it plays while it is on screen, and a press opens the film.
function filmWindow(moving){
 const win=document.getElementById('film-window'),video=win?.querySelector('video');if(!video)return;
 win.addEventListener('click',()=>document.getElementById('play-selected-film')?.click());
 if(!moving)return;
 new IntersectionObserver(es=>{for(const e of es){if(e.isIntersecting){if(!video.getAttribute('src'))video.src=video.dataset.src;video.play().catch(()=>{});}else video.pause();}},{threshold:.2}).observe(win);
}
// Any other film that loops in a window (the inner pages): it loads and plays only while it is on screen.
function loops(){
 const io=new IntersectionObserver(es=>{for(const e of es){const v=e.target;if(e.isIntersecting){if(!v.getAttribute('src'))v.src=v.dataset.loopSrc;v.play().catch(()=>{});}else v.pause();}},{threshold:.2});
 document.querySelectorAll('.pg-page video[data-loop-src]').forEach(v=>io.observe(v));
}
if(!calm.matches){reveals();snow();loops();}
filmWindow(!calm.matches);
window.__look={ready:true,calm:calm.matches};

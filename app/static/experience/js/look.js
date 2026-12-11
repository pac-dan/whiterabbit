// The favourites look: headings arrive letter by letter, pictures wipe in, and a
// button makes it snow. Nothing here runs for visitors who ask for less motion,
// and the page reads the same without it.
const root=document.documentElement;
const calm=matchMedia('(prefers-reduced-motion: reduce)');

// Split a heading into words and letters. Screen readers get the plain sentence.
function split(heading){
 const text=heading.textContent.replace(/\s+/g,' ').trim();let c=0;
 heading.setAttribute('aria-label',text);heading.textContent='';
 text.split(' ').forEach((word,i,all)=>{
  const w=document.createElement('span');w.className='look-w';w.setAttribute('aria-hidden','true');
  for(const letter of word){const ch=document.createElement('span');ch.className='look-ch';ch.style.setProperty('--c',c++);ch.textContent=letter;w.append(ch);}
  heading.append(w);if(i<all.length-1)heading.append(' ');
 });
}

function reveals(){
 const headings=[...document.querySelectorAll('[data-look-split]')],wipes=[...document.querySelectorAll('[data-look-wipe]')];
 headings.forEach(split);root.classList.add('look-js');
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
 if(hero)new IntersectionObserver(([e])=>button.classList.toggle('is-tucked',e.isIntersecting&&!on),{threshold:.05}).observe(hero);
}

if(!calm.matches){reveals();snow();}
window.__look={ready:true,calm:calm.matches};

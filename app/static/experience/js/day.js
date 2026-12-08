// One day with the crew: scrolling runs the clock from morning coffee to the last song.
// The sky, sun, moon, stars and snow all read the same clock, so the scene moves as one.
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const mix=(a,b,t)=>`rgb(${a.map((v,i)=>Math.round(v+(b[i]-v)*t)).join(' ')})`;
const NAVY=[5,8,22];
// minutes since midnight -> sky top, sky bottom, far ridge
const SKY=[[420,'#12254a','#f2a65a','#3b4d6f'],[540,'#1b4f9c','#ffd9a0','#4a6a96'],[720,'#17509f','#a9d3f0','#5c82ad'],
 [960,'#1a4c94','#bfdcf2','#587ba6'],[1080,'#2b2a63','#f39a6b','#4a4672'],[1170,'#131a40','#b4566b','#2c2c52'],[1290,'#060a1c','#152445','#101a33'],[1439,'#050816','#0e1a36','#0b1328']]
 .map(([m,a,b,c])=>[m,hex(a),hex(b),hex(c)]);
// When each part of the day starts; the last number is when the day ends.
const TIMES=[450,600,780,1110,1290,1439];
function sky(m){let i=1;while(i<SKY.length-1&&m>SKY[i][0])i++;const a=SKY[i-1],b=SKY[i],t=clamp((m-a[0])/(b[0]-a[0]));const far=a[3].map((v,k)=>v+(b[3][k]-v)*t);return [mix(a[1],b[1],t),mix(a[2],b[2],t),mix(far,far,0),mix(far,NAVY,.55)];}
export function createDay(section,allowed=()=>true){
 const pin=section.querySelector('.day-pin'),parts=[...section.querySelectorAll('[data-day-part]')],clock=section.querySelector('#day-clock');
 const dots=[...section.querySelectorAll('.day-dots li')],canvas=section.querySelector('.day-snow'),ctx=canvas.getContext('2d');
 const n=parts.length,cache=new Map();let live=false,near=false,now=-1,flakes=[],w=0,h=0,last=0,night=0;
 const set=(k,v)=>{if(cache.get(k)!==v){cache.set(k,v);section.style.setProperty(k,v);}};
 const observer=new IntersectionObserver(e=>{near=e.some(x=>x.isIntersecting);},{rootMargin:'200px'});observer.observe(section);
 function size(){const r=pin.getBoundingClientRect(),d=Math.min(2,devicePixelRatio||1);w=r.width;h=r.height;canvas.width=w*d;canvas.height=h*d;ctx.setTransform(d,0,0,d,0,0);
  const count=Math.round(Math.min(110,w/11));flakes=Array.from({length:count},()=>({x:Math.random()*w,y:Math.random()*h,r:.7+Math.random()*1.9,v:14+Math.random()*34,s:Math.random()*6.28,d:.3+Math.random()*.7}));}
 function enable(on){if(on===live)return;live=on;section.classList.toggle('day-live',on);cache.clear();now=-1;
  if(on){size();}else{parts.forEach((p,i)=>{p.classList.toggle('is-now',i===0);p.classList.remove('was-now');});}}
 addEventListener('resize',()=>{if(live)size();});
 function update(time){
  enable(allowed());if(!live||!near)return;
  const r=section.getBoundingClientRect(),p=clamp(-r.top/Math.max(1,r.height-innerHeight)),f=p*n,i=Math.min(n-1,Math.floor(f)),local=clamp(f-i);
  const m=TIMES[i]+(TIMES[i+1]-TIMES[i])*local,mm=Math.floor(m);
  const [top,bot,far,mid]=sky(m);set('--sky-top',top);set('--sky-bot',bot);set('--far',far);set('--mid',mid);
  const t=(m-405)/(1125-405),arc=Math.sin(Math.PI*clamp(t));
  set('--sun-x',`${(46+46*clamp(t)).toFixed(2)}%`);set('--sun-y',`${(70-arc*54).toFixed(2)}%`);set('--sun-o',clamp(arc*5).toFixed(3));
  night=clamp((m-1110)/150);const mt=clamp((m-1100)/(1439-1100));
  set('--night',night.toFixed(3));set('--moon-x',`${(66+16*mt).toFixed(2)}%`);set('--moon-y',`${(72-Math.sin(Math.PI*.5*mt)*50).toFixed(2)}%`);set('--moon-o',clamp(mt*4).toFixed(3));
  set('--drift',p.toFixed(4));
  const text=`${String(Math.floor(mm/60)).padStart(2,'0')}:${String(mm%60).padStart(2,'0')}`;if(clock.textContent!==text)clock.textContent=text;
  if(i!==now){parts.forEach((el,k)=>{el.classList.toggle('was-now',k===now&&k<i);el.classList.toggle('is-now',k===i);});now=i;}
  dots.forEach((d,k)=>{const v=(k<i?1:k===i?local:0).toFixed(3);if(d.dataset.v!==v){d.dataset.v=v;d.style.setProperty('--fill',v);}});
  // Snow drifts in as the light goes: none at midday, steady by night.
  const dt=Math.min(.05,(time-last)/1000||0);last=time;const strength=Math.max(night,clamp((480-m)/60)*.5);
  ctx.clearRect(0,0,w,h);if(strength<.02)return;
  for(const k of flakes){k.y+=k.v*dt;k.s+=dt*.8;k.x+=Math.sin(k.s)*10*dt;if(k.y>h+4){k.y=-4;k.x=Math.random()*w;}
   ctx.globalAlpha=strength*k.d*.85;ctx.fillStyle='#f4f8ff';ctx.beginPath();ctx.arc(k.x,k.y,k.r,0,6.283);ctx.fill();}
 }
 return {update,dispose(){observer.disconnect();enable(false);}};
}

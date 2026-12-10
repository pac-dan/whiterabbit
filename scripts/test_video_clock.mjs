import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const source=await fs.readFile(new URL('../app/static/experience/js/video-clock.js',import.meta.url),'utf8');
const {createCueCurve,createVideoClock,createBoxEase,createGlide}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const cues=[[0,0],[.25,0],[.42,.15],[.80,.72],[1,.995],[1.1,.995]];
class Video extends EventTarget{
 duration=9.041667;paused=true;seeking=false;_time=0;requests=[];
 get currentTime(){return this._time;}
 set currentTime(t){assert.equal(this.seeking,false,'only one seek in flight');this.seeking=true;this._time=t;this.requests.push(t);}
 pause(){this.paused=true;}
 finish(){this.seeking=false;this.dispatchEvent(new Event('seeked'));}
 removeAttribute(){}load(){}
}
test('cue map preserves every anchor, flat hold, monotonicity and continuous speed',()=>{
 const f=createCueCurve(cues);for(const [x,y] of cues)assert.ok(Math.abs(f(x)-y)<1e-9);
 let last=0;for(let i=0;i<=11000;i++){const y=f(i/10000);assert.ok(y>=last-1e-10&&y<=.995+1e-10);last=y;}
 assert.equal(f(.2),0);assert.equal(f(1.05),.995);
 for(const [x] of cues.slice(1,-1)){const h=1e-6,left=(f(x)-f(x-h))/h,right=(f(x+h)-f(x))/h;assert.ok(Math.abs(left-right)<.001,`${x}: ${left} vs ${right}`);}
});
test('rapid scrolling keeps only newest destination, reverses and holds one exact source frame',()=>{
 const v=new Video(),clock=createVideoClock(v,{fps:24,cues},()=>{});v.dispatchEvent(new Event('loadedmetadata'));
 clock.update(.5);assert.equal(v.requests.length,1);clock.update(.9);clock.update(.3);assert.equal(v.requests.length,1);
 const latest=clock.state.desired;v.finish();assert.equal(v.requests.length,2);assert.equal(v.currentTime,latest);v.finish();
 for(let i=0;i<100;i++)clock.update(.3);assert.equal(v.requests.length,2,'held frame makes no new seeks');
 clock.update(1);v.finish();assert.ok(v.currentTime>8.9&&v.currentTime<v.duration);clock.update(0);v.finish();assert.equal(v.currentTime,0);
 for(const t of v.requests)assert.ok(Math.abs(t*24-Math.round(t*24))<1e-8);
 assert.equal(clock.state.maxPending,1);assert.equal(v.paused,true);clock.dispose();clock.update(.8);assert.equal(v.currentTime,0);
});
test('missing metadata and failed media cannot enqueue seeks',()=>{
 const v=new Video(),statuses=[],clock=createVideoClock(v,{fps:24,cues},s=>statuses.push(s));clock.update(.9);assert.equal(v.requests.length,0);
 v.dispatchEvent(new Event('loadedmetadata'));v.dispatchEvent(new Event('error'));clock.update(.9);assert.equal(v.requests.length,0);assert.equal(statuses.at(-1),'error');clock.dispose();
});
test('decoded frame is presented before replacement, with a bounded callback fallback',()=>{
 const v=new Video();let callback,cancelled=false;
 v.requestVideoFrameCallback=cb=>{callback=cb;return 1;};v.cancelVideoFrameCallback=()=>{cancelled=true;};
 const clock=createVideoClock(v,{fps:24,cues},()=>{});v.dispatchEvent(new Event('loadedmetadata'));
 clock.update(.5);clock.update(.7);v.finish();assert.equal(v.requests.length,1,'do not replace the unpresented decoded frame');
 callback(performance.now(),{mediaTime:v.currentTime});assert.equal(v.requests.length,2);v.finish();
 clock.update(.8,performance.now()+100);assert.equal(v.requests.length,3,'missing frame callback cannot stall subsequent seeks');
 clock.dispose();assert.ok(cancelled);
});
test('box ease: slowest where the box has landed, quickest at the handover, ends stay put',()=>{
 const f=createBoxEase(.4,.9);assert.equal(f(0),0);assert.ok(Math.abs(f(1)-1)<1e-12);assert.equal(f(-1),0);assert.ok(Math.abs(f(2)-1)<1e-12);
 let last=0;for(let i=1;i<=1000;i++){const y=f(i/1000);assert.ok(y>last,'never rewinds');last=y;}
 const speed=u=>(f(u+1e-4)-f(u-1e-4))/2e-4;
 assert.ok(Math.abs(speed(.4)-.6)<.01,`landed ${speed(.4)}`);assert.ok(Math.abs(speed(.9)-1.4)<.01,`handover ${speed(.9)}`);
 for(let i=1;i<100;i++)assert.ok(speed(i/100)>=.59&&speed(i/100)<=1.41);
 assert.ok(Math.abs(speed(.0002)-speed(.9998))<.01,'speed carries across a stop boundary');
 assert.equal(createBoxEase(0)(.37),.37,'a dip of 0 is the old straight line');
 assert.equal(createBoxEase(-3)(.37),.37,'a dip below 0 is treated as 0');
 const wild=createBoxEase(7);let w=0;for(let i=1;i<=1000;i++){const y=wild(i/1000);assert.ok(y>w,'a dip above 1 still never rewinds');w=y;}
});
test('glide: the film eases to rest after the scroll stops, never overshoots, and a cut is instant',()=>{
 const g=createGlide(.2),fps=30;assert.equal(g.step(5,0),5,'first value is taken as it is');
 const seen=[5];for(let t=16;t<=3000;t+=16)seen.push(g.step(6,t));
 for(let i=1;i<seen.length;i++)assert.ok(seen[i]>=seen[i-1]&&seen[i]<=6,'rises to the target without passing it');
 assert.equal(seen.at(-1),6,'arrives exactly');
 const arrived=seen.findIndex(v=>v===6)*16;assert.ok(arrived>500&&arrived<1500,`comes to rest in ${arrived} ms`);
 // Frames shown per 100 ms taper off: it never goes from 5 or more straight to nothing.
 const per=[];for(let k=0;k*100<arrived+200;k++){const a=seen[Math.min(seen.length-1,Math.round(k*100/16))],b=seen[Math.min(seen.length-1,Math.round((k+1)*100/16))];per.push(Math.round((b-a)*fps));}
 for(let i=1;i<per.length;i++){assert.ok(per[i]<=per[i-1]+1,`slows down: ${per}`);assert.ok(!(per[i-1]>=5&&per[i]===0),`no dead stop: ${per}`);}
 assert.equal(g.step(12,3016,true),12,'a new stop is a cut, not a sweep through other footage');
 // A flick that crosses into the next shot: the cut lands inside the new shot and the trail is kept.
 const x=createGlide(.2);x.step(3,0);const trailing=x.step(3.4,16);assert.ok(3.4-trailing>.3,'trailing before the cut');
 const landed=x.step(10.15,32,true,10,14);assert.equal(landed,10,'starts on the first frame of the new shot, never before it');
 let xv=landed;for(let t=48;t<=2000;t+=16){const n=x.step(10.15,t);assert.ok(n>=xv&&n<=10.15);xv=n;}assert.equal(xv,10.15,'then eases to where the scroll stopped');
 const y=createGlide(.2);y.step(10.5,0);y.step(10.1,16);assert.equal(y.step(3.3,32,true,0,3.4),3.4,'the same going backwards: lands on the last frame of the earlier shot');
 const back=createGlide(.2);back.step(6,0);let v=6;for(let t=16;t<=3000;t+=16){const n=back.step(5,t);assert.ok(n<=v&&n>=5);v=n;}assert.equal(v,5,'the same going backwards');
 const off=createGlide(0);off.step(1,0);assert.equal(off.step(9,16),9,'0 seconds turns the glide off');
 const bad=createGlide(.2);bad.step(5,0);assert.equal(bad.step(NaN,16),5,'a bad number is ignored');assert.ok(Math.abs(bad.step(5.5,32)-5)<.2&&bad.step(5.5,5000)>5,'and does not stick');
 const idle=createGlide(.2);idle.step(1,0);assert.ok(idle.step(2,60000)<1.5,'a long pause between frames is not one giant step');
});

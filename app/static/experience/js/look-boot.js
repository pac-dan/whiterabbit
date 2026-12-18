// The loading box: the crew's mark, live. A particle shut in a box can only move in
// certain exact directions; this state has 24 of them, all the same length, each
// tip on a wall. The box turns while the page loads, a pulse runs from the centre
// out along every arrow to its tip, then the box settles front-on into the flat
// mark and the cover lifts. Drag it to spin it yourself. Runs once per visit, never
// for visitors who ask for less motion. The page does not depend on it: if this
// file fails the cover stays hidden, and a CSS timer hides it even if drawing stops.
//
// Smoothness: the page is busy loading its film and scripts while this shows, so the
// box is drawn from a worker (this same file, loaded a second time) where that work
// cannot hold up a frame. Browsers without a worker canvas draw it on the page. The
// drawing uses no blur and makes no garbage per frame.
(function(){
 var IN_WORKER=typeof document==='undefined';

 // ---------- the box: runs on the page or in the worker ----------
 function engine(canvas,raf,emit){
  var ctx=canvas.getContext('2d');if(!ctx)return null;
  // The 24 whole-number momentum arrows with length squared 5: every arrangement of (2, 1, 0) and their signs.
  var V=[],x,y,z,i,j,k;
  for(x=-2;x<=2;x++)for(y=-2;y<=2;y++)for(z=-2;z<=2;z++)if(x*x+y*y+z*z===5)V.push(x,y,z);
  var N=V.length/3,C=[],E=[];
  for(x=-2;x<=2;x+=4)for(y=-2;y<=2;y+=4)for(z=-2;z<=2;z+=4)C.push(x,y,z);
  for(i=0;i<8;i++)for(j=i+1;j<8;j++){var same=0;for(k=0;k<3;k++)if(C[i*3+k]===C[j*3+k])same++;if(same===2)E.push(i,j);}
  // Rotated arrows and corners, reused every frame.
  var RX=new Float32Array(N),RY=new Float32Array(N),RZ=new Float32Array(N),order=new Uint8Array(N),CXY=new Float32Array(16),CZ=new Float32Array(8);
  for(i=0;i<N;i++)order[i]=i;
  function qmul(a,b){return[a[0]*b[0]-a[1]*b[1]-a[2]*b[2]-a[3]*b[3],a[0]*b[1]+a[1]*b[0]+a[2]*b[3]-a[3]*b[2],a[0]*b[2]-a[1]*b[3]+a[2]*b[0]+a[3]*b[1],a[0]*b[3]+a[1]*b[2]-a[2]*b[1]+a[3]*b[0]];}
  function qaxis(ax,ay,az,ang){var l=Math.hypot(ax,ay,az)||1,s=Math.sin(ang/2);return[Math.cos(ang/2),ax/l*s,ay/l*s,az/l*s];}
  function qnorm(q){var l=Math.hypot(q[0],q[1],q[2],q[3]);return[q[0]/l,q[1]/l,q[2]/l,q[3]/l];}
  function qslerp(a,b,t){var dot=a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3];if(dot<0){b=[-b[0],-b[1],-b[2],-b[3]];dot=-dot;}
   if(dot>.9995)return qnorm([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t,a[3]+(b[3]-a[3])*t]);
   var th=Math.acos(dot),s=Math.sin(th),wa=Math.sin((1-t)*th)/s,wb=Math.sin(t*th)/s;return[a[0]*wa+b[0]*wb,a[1]*wa+b[1]*wb,a[2]*wa+b[2]*wb,a[3]*wa+b[3]*wb];}
  var FRONT=[1,0,0,0],q=qnorm(qmul(qaxis(1,0,0,-.45),qaxis(0,1,0,.7))),q0=q,depth=1,depth0=1;
  // spin, then settle front-on, hold the mark for a beat, lift. Times in seconds.
  var SPIN=1.5,SETTLE=.7,HOLD=.3,LIMIT=9,CAM=11,TR=.62;
  var mode='spin',clock=0,total=0,last=0,held=false,stopped=false,frames=0,px=0,stamps=[];
  function ease(t){return t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;}
  function state(full){return{mode:mode,frames:frames,arrows:N,edges:E.length/2,finished:stopped,stamps:full?stamps:null};}
  function finish(){if(stopped)return;stopped=true;emit('done',state(true));}
  function frame(now){
   if(stopped)return;
   // The clock follows the wall, so a slow device gets fewer frames, not a longer wait.
   var t=now/1000,real=Math.min(.3,t-last||0),dt=Math.min(.1,real);last=t;clock+=real;total+=real;
   if(mode==='spin'){q=qnorm(qmul(qaxis(.28,1,.12,dt*1.5),q));depth+=(1-depth)*Math.min(1,dt*3);if(clock>SPIN){mode='settle';clock=0;q0=q;depth0=depth;}}
   else if(mode==='settle'){var e=ease(Math.min(1,clock/SETTLE));q=qslerp(q0,FRONT,e);depth=depth0*(1-e);if(clock>=SETTLE){mode='hold';clock=0;q=FRONT;depth=0;}}
   else if(mode==='hold'){if(clock>HOLD){draw(t);finish();return;}}
   else{depth+=(1-depth)*Math.min(1,dt*3);}
   draw(t);frames++;if(stamps.length<900)stamps.push(now);
   if(frames%20===0)emit('state',state(false));
   if(total>LIMIT&&!held){finish();return;}
   raf(frame);
  }
  function draw(t){
   var w=px;if(!w)return;
   if(canvas.width!==w){canvas.width=w;canvas.height=w;}
   var cx=w/2,cy=w/2,s=w*(.104+.054*(1-depth)),lw=Math.max(1,w/360*1.5),dk=depth/CAM,f,zn,n,a,b;
   // one rotation matrix for the frame
   var qw=q[0],qx=q[1],qy=q[2],qz=q[3];
   var m00=1-2*(qy*qy+qz*qz),m01=2*(qx*qy-qw*qz),m02=2*(qx*qz+qw*qy),m10=2*(qx*qy+qw*qz),m11=1-2*(qx*qx+qz*qz),m12=2*(qy*qz-qw*qx),m20=2*(qx*qz-qw*qy),m21=2*(qy*qz+qw*qx),m22=1-2*(qx*qx+qy*qy);
   for(n=0;n<N;n++){x=V[n*3];y=V[n*3+1];z=V[n*3+2];RX[n]=m00*x+m01*y+m02*z;RY[n]=m10*x+m11*y+m12*z;RZ[n]=m20*x+m21*y+m22*z;}
   for(n=0;n<8;n++){x=C[n*3];y=C[n*3+1];z=C[n*3+2];var rz=m20*x+m21*y+m22*z;f=s/(1-dk*rz);CXY[n*2]=cx+(m00*x+m01*y+m02*z)*f;CXY[n*2+1]=cy-(m10*x+m11*y+m12*z)*f;CZ[n]=rz;}
   // far arrows first: the order barely changes between frames, so this is nearly free
   for(i=1;i<N;i++){k=order[i];for(j=i-1;j>=0&&RZ[order[j]]>RZ[k];j--)order[j+1]=order[j];order[j+1]=k;}
   ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,w,w);ctx.lineCap='round';ctx.lineJoin='round';ctx.globalCompositeOperation='source-over';
   // the box
   ctx.strokeStyle='rgb(215,203,211)';
   for(i=0;i<E.length;i+=2){a=E[i];b=E[i+1];zn=((CZ[a]+CZ[b])/2+3.5)/7;ctx.globalAlpha=.22+.6*zn;ctx.lineWidth=lw*(.9+.7*zn);ctx.beginPath();ctx.moveTo(CXY[a*2],CXY[a*2+1]);ctx.lineTo(CXY[b*2],CXY[b*2+1]);ctx.stroke();}
   // the arrows
   ctx.strokeStyle='rgb(255,90,60)';
   for(i=0;i<N;i++){n=order[i];zn=(RZ[n]+2.3)/4.6;f=s/(1-dk*RZ[n]);ctx.globalAlpha=.38+.55*zn;ctx.lineWidth=lw*(1.1+.8*zn);ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+RX[n]*f,cy-RY[n]*f);ctx.stroke();}
   // a pulse runs from the centre out along every arrow and stops at the tip: one path, a soft pass and a bright pass
   var p=(t/1.1)%1;
   if(p<TR){var u=p/TR;u=1-(1-u)*(1-u);var u0=Math.max(0,u-.3);
    ctx.beginPath();
    for(n=0;n<N;n++){f=s*u0/(1-dk*RZ[n]*u0);ctx.moveTo(cx+RX[n]*f,cy-RY[n]*f);f=s*u/(1-dk*RZ[n]*u);ctx.lineTo(cx+RX[n]*f,cy-RY[n]*f);}
    ctx.globalCompositeOperation='lighter';
    ctx.globalAlpha=.2;ctx.strokeStyle='rgb(255,90,60)';ctx.lineWidth=lw*7;ctx.stroke();
    ctx.globalAlpha=.95;ctx.strokeStyle='rgb(255,198,184)';ctx.lineWidth=lw*2.3;ctx.stroke();
    ctx.globalCompositeOperation='source-over';}
   // the tips: a small blink as the pulse lands
   var flash=p>=TR?Math.max(0,1-(p-TR)/.2):0;
   ctx.fillStyle='rgb(255,'+Math.round(120+110*flash)+','+Math.round(80+90*flash)+')';
   for(i=0;i<N;i++){n=order[i];zn=(RZ[n]+2.3)/4.6;f=1/(1-dk*RZ[n]);ctx.globalAlpha=.55+.45*zn;ctx.beginPath();ctx.arc(cx+RX[n]*s*f,cy-RY[n]*s*f,lw*(1.9+zn+.6*flash)*f,0,6.2832);ctx.fill();}
   // the centre: a soft glow and a bright core
   var beat=Math.exp(-p*7),r=lw*(3.4+2.6*beat),glow=r*(3+2*beat),g=ctx.createRadialGradient(cx,cy,r*.6,cx,cy,glow);
   g.addColorStop(0,'rgba(255,90,60,.55)');g.addColorStop(1,'rgba(255,90,60,0)');
   ctx.globalAlpha=1;ctx.fillStyle=g;ctx.beginPath();ctx.arc(cx,cy,glow,0,6.2832);ctx.fill();
   ctx.fillStyle='#fff1dc';ctx.beginPath();ctx.arc(cx,cy,r,0,6.2832);ctx.fill();
  }
  raf(frame);
  return{
   size:function(v){px=v;},
   down:function(){if(stopped)return;held=true;mode='drag';},
   move:function(dx,dy){if(!held)return;q=qnorm(qmul(qaxis(0,1,0,dx*.011),qmul(qaxis(1,0,0,dy*.011),q)));},
   up:function(){if(!held)return;held=false;mode='spin';clock=SPIN-.8;},
   stop:function(){stopped=true;},
   state:state
  };
 }

 // ---------- in the worker: take the canvas and the drags from the page ----------
 if(IN_WORKER){
  // Each frame is asked for twice: from the screen's own refresh, and from a 34 ms timer (two refreshes). Whichever
  // comes first draws it. The refresh signal can stall while the page is busy; the timer cannot, so the box keeps
  // its place in time and the cover lifts on schedule. Measured: a 24 ms timer made the normal rhythm uneven.
  var box=null,byTimer=0,tick=function(fn){var ran=false,id=0,tm=0;function go(now){if(ran)return;ran=true;if(id)self.cancelAnimationFrame(id);clearTimeout(tm);fn(now);}
   if(self.requestAnimationFrame)id=self.requestAnimationFrame(go);tm=setTimeout(function(){byTimer++;go(performance.now());},34);};
  self.onmessage=function(e){var m=e.data;
   if(m.t==='init'){box=engine(m.canvas,tick,function(kind,st){st.timer=byTimer;self.postMessage({t:kind,s:st});});if(box)box.size(m.px);else self.postMessage({t:'done',s:null});return;}
   if(!box)return;
   if(m.t==='size')box.size(m.px);else if(m.t==='down')box.down();else if(m.t==='move')box.move(m.dx,m.dy);else if(m.t==='up')box.up();else if(m.t==='stop')box.stop();
  };
  return;
 }

 // ---------- on the page ----------
 var d=document,cover=d.getElementById('look-loader'),canvas=d.getElementById('look-box');if(!cover||!canvas)return;
 try{if(matchMedia('(prefers-reduced-motion: reduce)').matches||sessionStorage.getItem('look-seen'))return;sessionStorage.setItem('look-seen','1');}catch(e){return;}
 var src=d.currentScript&&d.currentScript.src,finished=false,pulled=false,drag=null,thread='main',local=null,worker=null,seen={mode:'spin',frames:0,arrows:24,edges:12,stamps:null};
 cover.hidden=false;d.documentElement.classList.add('look-loading');
 // Enough pixels to stay sharp, capped so a big screen does not pay for a huge canvas.
 function pixels(){return Math.min(960,Math.round(canvas.clientWidth*Math.min(2,window.devicePixelRatio||1)));}
 function done(){if(finished)return;finished=true;if(worker)try{worker.postMessage({t:'stop'});}catch(e){}if(local)local.stop();d.documentElement.classList.remove('look-loading');cover.classList.add('is-done');setTimeout(function(){cover.hidden=true;if(worker)try{worker.terminate();}catch(e){}},650);}
 function heard(kind,st){if(st)seen=st;if(kind==='done')done();}
 function send(m){if(worker)worker.postMessage(m);}
 try{
  if(src&&window.Worker&&canvas.transferControlToOffscreen&&window.OffscreenCanvas){
   worker=new Worker(src);
   worker.onmessage=function(e){heard(e.data.t,e.data.s);};
   worker.onerror=function(){done();};
   var off=canvas.transferControlToOffscreen();
   worker.postMessage({t:'init',canvas:off,px:pixels()},[off]);thread='worker';
  }
 }catch(e){if(thread==='worker'){done();return;}worker=null;}
 if(thread==='main'){
  if(!canvas.getContext){done();return;}
  local=engine(canvas,function(fn){requestAnimationFrame(fn);},heard);
  if(!local){done();return;}
  local.size(pixels());
 }
 addEventListener('resize',function(){if(finished)return;if(local)local.size(pixels());else send({t:'size',px:pixels()});});
 canvas.addEventListener('pointerdown',function(e){if(finished)return;try{canvas.setPointerCapture(e.pointerId);}catch(err){}drag={x:e.clientX,y:e.clientY};pulled=true;cover.classList.add('is-held');if(local)local.down();else send({t:'down'});});
 canvas.addEventListener('pointermove',function(e){if(!drag)return;var dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag={x:e.clientX,y:e.clientY};if(local)local.move(dx,dy);else send({t:'move',dx:dx,dy:dy});});
 function up(){if(!drag)return;drag=null;cover.classList.remove('is-held');if(local)local.up();else send({t:'up'});}
 canvas.addEventListener('pointerup',up);canvas.addEventListener('pointercancel',up);
 // What the checks read: how far the box has got, and where it is drawn.
 window.__lookBox={state:function(){var st=local?local.state(true):seen;return{mode:finished?'done':st.mode,frames:st.frames,arrows:st.arrows,edges:st.edges,pulled:pulled,finished:finished,thread:thread,timer:st.timer||0,stamps:st.stamps};}};
 // A hidden tab draws no frames, so the clock on the wall lifts the cover too.
 setTimeout(function(){if(!drag&&!pulled)done();},4000);setTimeout(done,10000);
})();

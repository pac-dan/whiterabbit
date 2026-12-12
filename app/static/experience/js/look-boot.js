// The loading box: the crew's mark, live. A particle shut in a box can only move in
// certain exact directions; this state has 24 of them, all the same length, each
// tip on a wall. The box turns while the page loads, pulses run out along the
// arrows, then it settles front-on into the flat mark and the cover lifts.
// Drag it to spin it yourself. Runs once per visit, never for visitors who ask
// for less motion. The page does not depend on it: if this file fails the cover
// stays hidden, and a CSS timer hides it even if the drawing below stops.
(function(){
 var d=document,cover=d.getElementById('look-loader'),canvas=d.getElementById('look-box');if(!cover||!canvas)return;
 try{if(matchMedia('(prefers-reduced-motion: reduce)').matches||sessionStorage.getItem('look-seen'))return;sessionStorage.setItem('look-seen','1');}catch(e){return;}
 var ctx=canvas.getContext('2d');if(!ctx)return;
 // The 24 whole-number momentum arrows with length squared 5: every arrangement of (2, 1, 0) and their signs.
 var VEC=[],x,y,z,i,j,k;
 for(x=-2;x<=2;x++)for(y=-2;y<=2;y++)for(z=-2;z<=2;z++)if(x*x+y*y+z*z===5)VEC.push([x,y,z]);
 var CV=[],CE=[];
 [-2,2].forEach(function(a){[-2,2].forEach(function(b){[-2,2].forEach(function(c){CV.push([a,b,c]);});});});
 for(i=0;i<8;i++)for(j=i+1;j<8;j++){var same=0;for(k=0;k<3;k++)if(CV[i][k]===CV[j][k])same++;if(same===2)CE.push([i,j]);}
 function qmul(a,b){return[a[0]*b[0]-a[1]*b[1]-a[2]*b[2]-a[3]*b[3],a[0]*b[1]+a[1]*b[0]+a[2]*b[3]-a[3]*b[2],a[0]*b[2]-a[1]*b[3]+a[2]*b[0]+a[3]*b[1],a[0]*b[3]+a[1]*b[2]-a[2]*b[1]+a[3]*b[0]];}
 function qaxis(ax,ay,az,ang){var l=Math.hypot(ax,ay,az)||1,s=Math.sin(ang/2);return[Math.cos(ang/2),ax/l*s,ay/l*s,az/l*s];}
 function qnorm(q){var l=Math.hypot(q[0],q[1],q[2],q[3]);return[q[0]/l,q[1]/l,q[2]/l,q[3]/l];}
 function qslerp(a,b,t){var dot=a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3];if(dot<0){b=[-b[0],-b[1],-b[2],-b[3]];dot=-dot;}
  if(dot>.9995)return qnorm([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t,a[3]+(b[3]-a[3])*t]);
  var th=Math.acos(dot),s=Math.sin(th),wa=Math.sin((1-t)*th)/s,wb=Math.sin(t*th)/s;return[a[0]*wa+b[0]*wb,a[1]*wa+b[1]*wb,a[2]*wa+b[2]*wb,a[3]*wa+b[3]*wb];}
 function qrot(q,v){var w=q[0],qx=q[1],qy=q[2],qz=q[3],a=v[0],b=v[1],c=v[2],tx=2*(qy*c-qz*b),ty=2*(qz*a-qx*c),tz=2*(qx*b-qy*a);
  return[a+w*tx+(qy*tz-qz*ty),b+w*ty+(qz*tx-qx*tz),c+w*tz+(qx*ty-qy*tx)];}
 var FRONT=[1,0,0,0],q=qnorm(qmul(qaxis(1,0,0,-.45),qaxis(0,1,0,.7))),q0=q,depth=1,depth0=1;
 // spin, then settle front-on, hold the mark for a beat, lift. Times in seconds.
 var SPIN=1.5,SETTLE=.7,HOLD=.3,LIMIT=9,mode='spin',clock=0,total=0,last=0,drag=null,finished=false,frames=0,pulled=false;
 cover.hidden=false;d.documentElement.classList.add('look-loading');
 function done(){if(finished)return;finished=true;d.documentElement.classList.remove('look-loading');cover.classList.add('is-done');setTimeout(function(){cover.hidden=true;},650);}
 canvas.addEventListener('pointerdown',function(e){if(finished)return;try{canvas.setPointerCapture(e.pointerId);}catch(err){}drag={x:e.clientX,y:e.clientY};mode='drag';pulled=true;cover.classList.add('is-held');});
 canvas.addEventListener('pointermove',function(e){if(!drag)return;var dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag={x:e.clientX,y:e.clientY};q=qnorm(qmul(qaxis(0,1,0,dx*.011),qmul(qaxis(1,0,0,dy*.011),q)));});
 function up(){if(!drag)return;drag=null;cover.classList.remove('is-held');mode='spin';clock=SPIN-.8;}
 canvas.addEventListener('pointerup',up);canvas.addEventListener('pointercancel',up);
 function ease(t){return t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;}
 function frame(now){
  if(finished)return;
  // The clock follows the wall, so a slow device gets fewer frames, not a longer wait.
  var t=now/1000,real=Math.min(.3,t-last||0),dt=Math.min(.05,real);last=t;clock+=real;total+=real;
  if(mode==='spin'){q=qnorm(qmul(qaxis(.28,1,.12,dt*1.5),q));depth+=(1-depth)*Math.min(1,dt*3);if(clock>SPIN){mode='settle';clock=0;q0=q;depth0=depth;}}
  else if(mode==='settle'){var e=ease(Math.min(1,clock/SETTLE));q=qslerp(q0,FRONT,e);depth=depth0*(1-e);if(clock>=SETTLE){mode='hold';clock=0;q=FRONT;depth=0;}}
  else if(mode==='hold'){if(clock>HOLD){draw(t);done();return;}}
  else{depth+=(1-depth)*Math.min(1,dt*3);}
  draw(t);frames++;
  if(total>LIMIT&&!drag){done();return;}
  requestAnimationFrame(frame);
 }
 function draw(t){
  var dpr=Math.min(2,window.devicePixelRatio||1),w=Math.round(canvas.clientWidth*dpr);if(!w)return;
  if(canvas.width!==w){canvas.width=w;canvas.height=w;}
  var cx=w/2,cy=w/2,s=w*(.104+.054*(1-depth)),lw=Math.max(1,w/360*1.5),CAM=11;
  function P(v){var r=qrot(q,v),f=1/(1-depth*r[2]/CAM);return[cx+r[0]*s*f,cy-r[1]*s*f,r[2],f];}
  ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,w,w);ctx.lineCap='round';ctx.lineJoin='round';ctx.globalCompositeOperation='source-over';
  var pv=CV.map(P);
  CE.forEach(function(e){var a=pv[e[0]],b=pv[e[1]],zn=((a[2]+b[2])/2+3.5)/7;ctx.strokeStyle='rgba(143,230,247,'+(.22+.6*zn).toFixed(3)+')';ctx.lineWidth=lw*(.9+.7*zn);ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1]);ctx.stroke();});
  var o=P([0,0,0]),p=(t/1.1)%1,TR=.62;
  var arrows=VEC.map(function(n){return{n:n,tip:P(n)};}).sort(function(a,b){return a.tip[2]-b.tip[2];});
  arrows.forEach(function(a){var zn=(a.tip[2]+2.3)/4.6;ctx.strokeStyle='rgba(255,90,60,'+(.38+.55*zn).toFixed(3)+')';ctx.lineWidth=lw*(1.1+.8*zn);ctx.beginPath();ctx.moveTo(o[0],o[1]);ctx.lineTo(a.tip[0],a.tip[1]);ctx.stroke();});
  // A pulse runs out along every arrow, then rings on the wall its tip touches.
  ctx.globalCompositeOperation='lighter';
  arrows.forEach(function(a){var n=a.n;
   if(p<TR){var u=p/TR;u=1-(1-u)*(1-u);var u0=Math.max(0,u-.3),h=P([n[0]*u,n[1]*u,n[2]*u]),tl=P([n[0]*u0,n[1]*u0,n[2]*u0]);
    ctx.shadowColor='#ff5a3c';ctx.shadowBlur=lw*7;ctx.strokeStyle='rgba(255,226,170,.95)';ctx.lineWidth=lw*2.3;ctx.beginPath();ctx.moveTo(tl[0],tl[1]);ctx.lineTo(h[0],h[1]);ctx.stroke();ctx.shadowBlur=0;}
   else{var rp=(p-TR)/(1-TR),rad=.12+rp*.8,ax=Math.abs(n[0])===2?0:Math.abs(n[1])===2?1:2,u1=(ax+1)%3,u2=(ax+2)%3;
    ctx.strokeStyle='rgba(255,200,140,'+((1-rp)*.75*(.2+.8*depth)).toFixed(3)+')';ctx.lineWidth=lw*1.2;ctx.beginPath();
    for(var m=0;m<=28;m++){var an=m/28*Math.PI*2,pt=[n[0],n[1],n[2]];pt[u1]+=Math.cos(an)*rad;pt[u2]+=Math.sin(an)*rad;var pp=P(pt);if(m)ctx.lineTo(pp[0],pp[1]);else ctx.moveTo(pp[0],pp[1]);}
    ctx.stroke();}});
  ctx.globalCompositeOperation='source-over';
  var flash=p>=TR?Math.max(0,1-(p-TR)/.2):0;
  arrows.forEach(function(a){var zn=(a.tip[2]+2.3)/4.6;ctx.fillStyle='rgba(255,'+Math.round(120+110*flash)+','+Math.round(80+90*flash)+','+(.55+.45*zn).toFixed(3)+')';ctx.beginPath();ctx.arc(a.tip[0],a.tip[1],lw*(1.9+zn+1.6*flash)*a.tip[3],0,7);ctx.fill();});
  var beat=Math.exp(-p*7);ctx.shadowColor='#ff5a3c';ctx.shadowBlur=lw*(8+18*beat);ctx.fillStyle='#fff1dc';ctx.beginPath();ctx.arc(o[0],o[1],lw*(3.4+2.6*beat),0,7);ctx.fill();ctx.shadowBlur=0;
 }
 // What the checks read: how far the box has got.
 window.__lookBox={state:function(){return{mode:mode,frames:frames,arrows:VEC.length,edges:CE.length,pulled:pulled,finished:finished};}};
 requestAnimationFrame(frame);
 // A hidden tab draws no frames, so the clock on the wall lifts the cover too.
 setTimeout(function(){if(!drag&&!pulled)done();},(SPIN+SETTLE+HOLD)*1000+1500);setTimeout(done,(LIMIT+1)*1000);
})();

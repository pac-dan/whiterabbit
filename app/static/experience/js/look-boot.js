// The loading count. Runs before the first paint, once per visit, never for visitors
// who ask for less motion. The page does not depend on it: if this file fails the
// cover stays hidden, and a CSS timer hides it even if the count below stops.
(function(){
 var d=document,cover=d.getElementById('look-loader');if(!cover)return;
 try{if(matchMedia('(prefers-reduced-motion: reduce)').matches||sessionStorage.getItem('look-seen'))return;sessionStorage.setItem('look-seen','1');}catch(e){return;}
 var count=d.getElementById('look-count'),start=performance.now(),LENGTH=900,finished=false;
 cover.hidden=false;d.documentElement.classList.add('look-loading');
 function done(){if(finished)return;finished=true;count.textContent='100';d.documentElement.classList.remove('look-loading');cover.classList.add('is-done');setTimeout(function(){cover.hidden=true;},650);}
 function tick(now){var p=Math.min(1,(now-start)/LENGTH);count.textContent=Math.round(100*(1-Math.pow(1-p,3)));if(p<1)requestAnimationFrame(tick);else done();}
 requestAnimationFrame(tick);setTimeout(done,LENGTH+300);
})();

// Exact seeks, one in flight. A fast jump replaces the destination, not a queue.
export function interpolate(points,x) {
    if(x<=points[0][0])return points[0][1];
    for(let i=1;i<points.length;i++)if(x<=points[i][0]){
        const [a,b]=points[i-1],[c,d]=points[i];
        return b+(d-b)*(x-a)/(c-a);
    }
    return points.at(-1)[1];
}
// Shape-preserving cubic: continuous speed at cue boundaries, exact flat holds.
// Harmonic interior slopes cannot overshoot or briefly rewind a rising cue.
export function createCueCurve(points){
    const widths=points.slice(1).map((p,i)=>p[0]-points[i][0]);
    const slopes=widths.map((h,i)=>(points[i+1][1]-points[i][1])/h);
    const tangents=points.map((_,i)=>{
        if(i===0||i===points.length-1)return 0;
        const a=slopes[i-1],b=slopes[i];
        if(a*b<=0)return 0;
        const w1=2*widths[i]+widths[i-1],w2=widths[i]+2*widths[i-1];
        return (w1+w2)/(w1/a+w2/b);
    });
    return x=>{
        if(x<=points[0][0])return points[0][1];
        for(let i=0;i<widths.length;i++)if(x<=points[i+1][0]){
            const h=widths[i],t=(x-points[i][0])/h,t2=t*t,t3=t2*t;
            return (2*t3-3*t2+1)*points[i][1]+(t3-2*t2+t)*h*tangents[i]
                +(-2*t3+3*t2)*points[i+1][1]+(t3-t2)*h*tangents[i+1];
        }
        return points.at(-1)[1];
    };
}
// A stop's own pace: the film is slowest where the stop's box has landed and
// quickest at the handover between boxes (peakAt, as a share of the stop). The
// speed runs from 1-dip to 1+dip of the straight-line speed; 0 and 1 stay put.
// A dip outside 0 to .9 is pulled back in: past 1 the film would run backwards.
export function createBoxEase(dip=.4,peakAt=.9){
    dip=Math.max(0,Math.min(.9,Number(dip)||0));peakAt=Number.isFinite(peakAt)?peakAt:.9;
    const turn=2*Math.PI,k=dip/turn,c=turn*peakAt,base=Math.sin(c);
    return u=>{u=Math.max(0,Math.min(1,u));return dip?u+k*(Math.sin(turn*u-c)+base):u;};
}
// The film's own momentum. It chases the time the scroll asks for and eases to
// rest after the scroll stops, instead of freezing mid-move. `seconds` is how
// long it trails; the floor speed ends the slow tail on an exact frame.
export function createGlide(seconds=.2,floor=.25){
    let value=null,last=0,asked=0;
    return {step(target,time,cut=false,from=-Infinity,to=Infinity){
        // One bad number must not stick: hold the last good time until a real one comes.
        if(!Number.isFinite(target))return value===null?target:value;
        if(value===null||!(seconds>0)){value=asked=target;last=time;return value;}
        // A new shot (from..to): jump to it, but keep how far the film was trailing, so a
        // scroll that ends just past the cut still eases to rest instead of stopping dead.
        if(cut){value=Math.max(from,Math.min(to,target-(asked-value)));asked=target;last=time;return value;}
        const dt=Math.min(100,Math.max(0,time-last))/1000,gap=target-value;last=time;asked=target;
        const move=Math.max(Math.abs(gap)*(1-Math.exp(-dt/seconds)),floor*dt);
        value=move>=Math.abs(gap)?target:value+Math.sign(gap)*move;
        return value;
    }};
}
export function createVideoClock(video,config,onStatus) {
    let desired=0,issued=0,completed=0,maxPending=0,disposed=false,source='';
    let pending=false,failed=false,ready=false,displayed=0,frameCallback=0,awaitingFrame=false,completedAt=0;
    const fps=config.fps||24,cue=createCueCurve(config.cues);
    const usableEnd=()=>Math.max(0,video.duration-Math.max(.06,1/(config.fps||24)));
    const status=()=>({ready,failed,duration:Number.isFinite(video.duration)?video.duration:0,
        desired,current:video.currentTime,displayed,seeking:pending,issued,completed,maxPending,paused:video.paused});
    const metadata=()=>{if(Number.isFinite(video.duration)&&video.duration>0){ready=true;onStatus('ready');}};
    const error=()=>{failed=true;pending=false;onStatus('error');};
    const pump=()=>{
        if(!ready||failed||disposed||pending||awaitingFrame||video.seeking||Math.abs(video.currentTime-desired)<.25/fps)return;
        pending=true;awaitingFrame=!!video.requestVideoFrameCallback;maxPending=Math.max(maxPending,1);issued++;
        try{video.currentTime=desired;}catch{error();}
    };
    // No queued historical destinations: on decode completion take the latest.
    const done=()=>{pending=false;completed++;completedAt=performance.now();if(!video.requestVideoFrameCallback)displayed=video.currentTime;pump();};
    const pause=()=>video.pause();
    function aim(target,start,end,time){
        // A source frame has one seek target, avoiding redundant same-frame decodes.
        const first=Math.ceil(start*fps-1e-6),last=Math.floor(Math.min(usableEnd(),end)*fps+1e-6);
        desired=Math.max(first,Math.min(last,Math.round(target*fps)))/fps;
        // Let the compositor present a decoded frame before replacing it.
        // Some browsers omit callbacks for same-frame seeks; do not deadlock.
        if(awaitingFrame&&!pending&&time-completedAt>80)awaitingFrame=false;
        pump();
    }
    video.addEventListener('loadedmetadata',metadata);
    video.addEventListener('error',error);
    video.addEventListener('seeked',done);
    video.addEventListener('play',pause);
    if(video.requestVideoFrameCallback){
        const frame=(_,meta)=>{displayed=meta.mediaTime;awaitingFrame=false;if(!disposed){frameCallback=video.requestVideoFrameCallback(frame);pump();}};
        frameCallback=video.requestVideoFrameCallback(frame);
    }
    video.muted=true;video.defaultMuted=true;video.loop=false;video.pause();
    return {
        update(progress,time=performance.now()){
            if(!ready||failed||disposed)return;
            aim(Math.max(0,cue(progress)*video.duration),0,Infinity,time);
        },
        // A stop's clip range: the frame is kept inside [start, end] of the slot.
        seek(seconds,start=0,end=Infinity,time=performance.now()){
            if(!ready||failed||disposed)return;
            aim(seconds,start,end,time);
        },
        // Swap the film file when a stop's slot names another source.
        source(url){
            if(disposed||source===url)return;
            source=url;ready=false;failed=false;pending=false;awaitingFrame=false;
            video.src=url;video.load();
        },
        get state(){return status();},
        dispose(){disposed=true;video.pause();video.removeEventListener('loadedmetadata',metadata);
            video.removeEventListener('error',error);video.removeEventListener('seeked',done);video.removeEventListener('play',pause);
            if(frameCallback)video.cancelVideoFrameCallback(frameCallback);
            source='';video.removeAttribute('src');video.load();}
    };
}

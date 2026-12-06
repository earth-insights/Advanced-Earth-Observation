'use strict';
(() => {
  const canvas = document.querySelector('#earth-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d', {alpha: true});
  if (!ctx) return;
  const stage = document.querySelector('.globe-stage');
  const control = document.querySelector('#globe-toggle');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const rad = Math.PI / 180;
  const tilt = 18 * rad;
  const sinTilt = Math.sin(tilt), cosTilt = Math.cos(tilt);
  let land = [], size = 500, yaw = 103 * rad, paused = motion.matches;
  let visible = true, dragging = false, pointerX = 0, previous = 0, frame = 0, lastPaint = 0;
  let lastWidth = 0;
  const grid = [];
  const vector = ([lon, lat]) => {
    const l = lon * rad, p = lat * rad;
    return [Math.cos(p) * Math.sin(l), Math.sin(p), Math.cos(p) * Math.cos(l)];
  };
  for (let lat = -60; lat <= 60; lat += 30) grid.push(Array.from({length:181}, (_,i)=>vector([-180+i*2,lat])));
  for (let lon = -180; lon < 180; lon += 30) grid.push(Array.from({length:91}, (_,i)=>vector([lon,-90+i*2])));
  function project(v, s, c) {
    const x = v[0]*c-v[2]*s, z = v[0]*s+v[2]*c;
    return [x, -(cosTilt*v[1]-sinTilt*z), sinTilt*v[1]+cosTilt*z];
  }
  function horizon(a,b) {
    const t=a[2]/(a[2]-b[2]);
    const x=a[0]+t*(b[0]-a[0]), y=a[1]+t*(b[1]-a[1]);
    const n=Math.hypot(x,y)||1;
    return [x/n,y/n,0];
  }
  function drawLine(vertices,s,c) {
    let previous=null, drawing=false;
    for (const v of vertices) {
      const p=project(v,s,c);
      if (p[2]>=0) {
        if (!drawing) {const start=previous?horizon(previous,p):p;ctx.moveTo(start[0],start[1]);}
        ctx.lineTo(p[0],p[1]);drawing=true;
      } else if (drawing) {const end=horizon(previous,p);ctx.lineTo(end[0],end[1]);drawing=false;}
      previous=p;
    }
  }
  function drawLand(vertices,s,c) {
    const points=vertices.map(v=>project(v,s,c));
    const back=points.findIndex(v=>v[2]<0);
    if (back===-1) {
      ctx.moveTo(points[0][0],points[0][1]);
      for (const p of points) ctx.lineTo(p[0],p[1]);
      ctx.closePath();return;
    }
    let start=null;
    for(let i=0;i<points.length;i++) {
      const a=points[(back+i)%points.length],b=points[(back+i+1)%points.length];
      if(a[2]<0&&b[2]>=0){start=horizon(a,b);ctx.moveTo(start[0],start[1]);ctx.lineTo(b[0],b[1]);}
      else if(a[2]>=0&&b[2]>=0)ctx.lineTo(b[0],b[1]);
      else if(a[2]>=0&&b[2]<0&&start){
        const end=horizon(a,b);ctx.lineTo(end[0],end[1]);
        const from=Math.atan2(end[1],end[0]), to=Math.atan2(start[1],start[0]);
        const delta=((to-from+Math.PI*3)%(Math.PI*2))-Math.PI;
        ctx.arc(0,0,1,from,from+delta,delta<0);ctx.closePath();start=null;
      }
    }
  }
  function paint() {
    const pixelRatio=Math.min(devicePixelRatio||1,2);
    ctx.setTransform(pixelRatio,0,0,pixelRatio,0,0);
    ctx.clearRect(0,0,size,size);
    const radius=size*.371;
    ctx.translate(size/2,size/2);ctx.scale(radius,radius);
    const ocean=ctx.createRadialGradient(-.4,-.4,0,0,0,1.1);
    ocean.addColorStop(0,'#132e42');ocean.addColorStop(.58,'#0d2135');ocean.addColorStop(1,'#06101f');
    ctx.beginPath();ctx.arc(0,0,1,0,Math.PI*2);ctx.fillStyle=ocean;ctx.fill();
    ctx.save();ctx.clip();
    const s=Math.sin(yaw),c=Math.cos(yaw);
    ctx.beginPath();grid.forEach(line=>drawLine(line,s,c));
    ctx.strokeStyle='#36627788';ctx.lineWidth=.0026;ctx.stroke();
    ctx.beginPath();land.forEach(ring=>drawLand(ring,s,c));
    ctx.fillStyle='#67b6b99c';ctx.fill();ctx.strokeStyle='#91dddcb0';ctx.lineWidth=.0025;ctx.stroke();
    const shade=ctx.createLinearGradient(-1,-.25,1,.25);
    shade.addColorStop(0,'#04102000');shade.addColorStop(.38,'#0410200a');shade.addColorStop(1,'#020811cc');
    ctx.fillStyle=shade;ctx.fillRect(-1,-1,2,2);ctx.restore();
    ctx.beginPath();ctx.arc(0,0,1,0,Math.PI*2);ctx.strokeStyle='#84e8e68a';ctx.lineWidth=.004;ctx.stroke();
    canvas.dataset.longitude=((yaw/rad)%360).toFixed(2);
  }
  function syncState() {
    stage.dataset.motion=paused?'paused':'playing';
    stage.classList.toggle('is-static',paused||motion.matches);
    control.setAttribute('aria-pressed',String(paused));
    control.querySelector('[data-globe-action]').textContent=paused?'▶':'Ⅱ';
    control.querySelector('[data-i18n]').dataset.i18n=paused?'resumeGlobe':'pauseGlobe';
    const zh=document.documentElement.lang.startsWith('zh');
    control.querySelector('[data-i18n]').textContent=zh?(paused?'继续旋转':'暂停旋转'):(paused?'Resume rotation':'Pause rotation');
  }
  function animate(now) {
    frame=0;
    if (!visible||document.hidden||paused||dragging) {previous=0;return;}
    if (!previous) previous=now;
    yaw+=Math.min(now-previous,80)*.000032;previous=now;
    if (now-lastPaint>40) {paint();lastPaint=now;}
    frame=requestAnimationFrame(animate);
  }
  function schedule() {if(!frame&&visible&&!document.hidden&&!paused&&!dragging)frame=requestAnimationFrame(animate);}
  function resize() {
    const width=Math.round(stage.getBoundingClientRect().width);
    if(!width||width===lastWidth)return;
    lastWidth=width;size=width;
    canvas.width=Math.round(size*Math.min(devicePixelRatio||1,2));canvas.height=canvas.width;
    paint();
  }
  control.addEventListener('click',()=>{paused=!paused;syncState();schedule();});
  stage.addEventListener('pointerdown',e=>{
    if(e.button!==0)return;dragging=true;pointerX=e.clientX;
    stage.setPointerCapture(e.pointerId);stage.classList.add('dragging');
  });
  stage.addEventListener('pointermove',e=>{if(!dragging)return;yaw-=(e.clientX-pointerX)*.008;pointerX=e.clientX;paint();});
  const release=()=>{dragging=false;previous=0;stage.classList.remove('dragging');schedule();};
  stage.addEventListener('pointerup',release);stage.addEventListener('pointercancel',release);stage.addEventListener('lostpointercapture',release);
  stage.addEventListener('keydown',e=>{
    if(!['ArrowLeft','ArrowRight'].includes(e.key))return;
    e.preventDefault();yaw+=(e.key==='ArrowLeft'?-1:1)*.15;paint();
  });
  new ResizeObserver(resize).observe(stage);
  new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;previous=0;schedule();},{rootMargin:'50px'}).observe(stage);
  document.addEventListener('visibilitychange',()=>{previous=0;schedule();});
  motion.addEventListener('change',()=>{paused=motion.matches;syncState();schedule();});
  const url=new URL('land.json',document.currentScript.src);
  fetch(url).then(r=>{if(!r.ok)throw Error('Land geometry unavailable');return r.json();}).then(rings=>{
    land=rings.map(ring=>{
      const dense=[];
      for(let i=0;i<ring.length-1;i++){
        const a=ring[i],b=ring[i+1],dl=((b[0]-a[0]+540)%360)-180;
        const steps=Math.max(1,Math.ceil(Math.max(Math.abs(dl),Math.abs(b[1]-a[1]))/2));
        for(let j=0;j<steps;j++)dense.push(vector([a[0]+dl*j/steps,a[1]+(b[1]-a[1])*j/steps]));
      }
      return dense;
    }).filter(r=>r.length>=3);
    stage.dataset.ready='true';paint();
  }).catch(()=>{stage.dataset.ready='fallback';});
  resize();syncState();schedule();
})();

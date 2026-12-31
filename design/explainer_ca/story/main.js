// Scroll chooses the object; everything else follows from where the reader is.
const SEC=[...document.querySelectorAll('#stage section')], ORDER=['bath','pacific','thermo','tank','pacific','pacific','ridge','sponge'], GAP=1.35, LAST=SEC.length-1;
let W=0,H=0,q=1,areas=[],cur=null,heatUser=null,cams=[],moved=true,shown=-1; const heatEl=document.querySelector('#heat'), after=document.querySelector('#after');
const lab=n=>document.querySelector('[data-l='+n+']'), place=(el,x,y,ax=0,ay=0)=>{ el.style.transform='translate('+Math.round(x)+'px,'+Math.round(y)+'px) translate('+(-ax*100)+'%,'+(-ay*100)+'%)'; };
const PRG={}; if(G){ G.bindVertexArray(G.createVertexArray()); for(const n in SCENES){ const s=SCENES[n]; if(s.prep)s.prep(); const p=PRG[n]=GLX.program(s.body); G.useProgram(p.p); G.uniform1i(p.u.uN,GLX.noise.unit); for(const k in s.units||{})if(p.u[k])G.uniform1i(p.u[k],s.units[k]); } }

function layout(){ W=document.documentElement.clientWidth; H=innerHeight; const wide=W>=1000, ph=W<700; document.documentElement.style.setProperty('--split',(W*.695)+'px');
  areas=SEC.map(s=>{ if(wide)return {x:W*.42,y:0,w:W*.55,h:H,cx:W*.695}; const w=s.querySelector('.words'), y=w.offsetTop+w.offsetHeight+8; return {x:0,y,w:W,h:H-y,cx:W/2}; });
  for(const n of ['thermo','tank','ridge'])SCENES[n].layout(areas[ORDER.indexOf(n)],W,H);
  // two views of the same ocean: the whole hot sea, then the river crossing it. A camera is [longitude, latitude, pixels per degree]
  const K=SCENES.pacific.K, a=areas[1], b=areas[4];
  if(wide){ const s1=Math.max(H/50,W/(94*K)), s2=s1*1.9; cams=[[207,22,H/66],[207.6,35.2,s1],[236-W*.20/(K*s2),35.5,s2]]; }
  else { const top=a.y+a.h*.16, s=(H-top)/47, r=b.h/(ph?54:48); cams=[[238-(W*(ph?.20:.27))/(K*s),38-(H/2-top)/s,s],[238-(W*(ph?.20:.28))/(K*r),58-(H/2-b.y)/r,r]]; const r2=r*1.75, B=areas[5]; cams.push([236-W*(ph?.18:.16)/(K*r2),35.5+(B.y+B.h*.44-H/2)/r2,r2]); }
  const at=(c,lo,la)=>[W/2+(lo-c[0])*K*c[2],H/2+(c[1]-la)*c[2]]; let p;
  p=at(cams[0],243,39.5); place(lab('cal'),wide?Math.min(p[0],W-52-lab('cal').offsetWidth):W-(ph?25:44),p[1],wide?0:1,.5); p=at(cams[0],ph?226:232,1.2); place(lab('belt'),p[0],p[1],.5,.5);
  p=at(cams[1],243,39); place(lab('cal2'),wide?Math.min(p[0],W-24-lab('cal2').offsetWidth):W-(ph?14:34),p[1],wide?0:1,.5); p=at(cams[1],ph?236.5:238.5,26); place(lab('hot'),p[0],p[1],.5,0);
  p=at(cams[2],ph?241.2:242.5,37.4); place(lab('cal3'),Math.min(p[0],W-(wide?24:14)-lab('cal3').offsetWidth),p[1],0,.5); p=at(cams[2],ph?233.6:233.8,ph?27.6:28.4); place(lab('hot2'),p[0],p[1],.5,.5);
  const g=SCENES.ridge.g, mx=i=>g.px(MT.marks[i].mi), my=g.base+(ph?14:18); place(lab('m0'),g.px(0)+(ph?7:14),my); place(lab('m1'),mx(1)+(ph?16:0),my-(ph?8:12),.5); place(lab('m2'),Math.min(W-(wide?30:14),mx(2)+(wide?70:34)),my,1);
  const jg=SCENES.tank.g; place(lab('norm'),jg.x0+jg.pw*.012,jg.top-17,0,1); place(lab('more'),jg.x0+jg.pw*.988,jg.top-17,1,1); place(lab('temp'),jg.cx,(jg.water+H-SLIDER_H)/2+3,.5,.5);
  for(const n in PRG)PRG[n].box=SCENES[n].box?SCENES[n].box(areas[ORDER.indexOf(n)],W,H):null; size(); moved=true; }
function size(){ cv.width=Math.round(W*q); cv.height=Math.round(cv.clientHeight*q); moved=true; }

heatEl.addEventListener('input',()=>{ heatUser=heatEl.value/100; say(); moved=true; });
const tempEl=document.querySelector('#temp'), moreEl=document.querySelector('#more'); let DT=0;
function say(){ const h=heatEl.value/100; tempEl.textContent=Math.round(57.63+5.98*h)+'°F'; heatEl.setAttribute('aria-valuetext',Math.round(57.6+6*h)+'°F. The air can hold '+Math.round((Math.pow(1.07,3.32*h)-1)*100)+'% more water than over a normal sea'); }

function paint(i,p,veil,t){ const n=ORDER[i], P=PRG[n], u=P.u, S=SCENES[n], dh=cv.clientHeight-H, wide=W>=1000; G.useProgram(P.p); let b=[0,0,0], x=[0,0,0,0], uq=0;
  if(P.box)b=[P.box[0]*q,(P.box[1]+dh)*q,P.box[2]*q];
  if(n==='bath')x[0]=W; if(n==='pacific'){ // one ocean, three views: the river comes in, then the reader moves in on the warm water it crosses
    const riv=i>=4, d=i-4+p, m=STILL?+(d>.5):sm(.22,.82,d), A=cams[riv?1:0], Z=cams[2], c=riv?[mix(A[0],Z[0],m),mix(A[1],Z[1],m),A[2]*Math.pow(Z[2]/A[2],m)]:A, z=riv?1:1+Math.max(0,-p)*.35; x=[c[0],c[1]-dh/2/c[2],c[2]*z*q,riv?(STILL?1+m:sm(-.42,-.16,d)+sm(.62,1.0,d)):0]; uq=STILL?11:clamp(11+d*7,7,11); b=[riv&&!wide?1+.42*m:1,wide?.80:1-(areas[i].y+20)/H*1.15,riv?(wide?1:0):-Math.max(.001,1+Math.max(0,p-.05)*6)]; }
  else if(n==='tank'){ S.step(p,DT); if(heatUser===null&&Math.abs(heatEl.value-S.heat*100)>.5){ heatEl.value=S.heat*100; say(); } const o=S.uni(); b=[o.box[0]*q,(o.box[1]+dh)*q,o.box[2]*q]; x=o.x; moreEl.style.opacity=sm(.30,.75,S.lev); }
  else if(S.uni){ if(S.step)S.step(p,DT); const o=S.uni(p); if(o.box)b=n==='ridge'?o.box:[o.box[0]*q,(o.box[1]+dh)*q,o.box[2]*q]; x=o.x; }
  G.uniform2f(u.uRes,cv.width,cv.height); G.uniform1f(u.uT,t); G.uniform1f(u.uP,p); G.uniform1f(u.uV,veil); G.uniform1f(u.uQ,uq); G.uniform3f(u.uBox,...b); G.uniform4f(u.uX,...x); if(u.uQ2)G.uniform1f(u.uQ2,q); G.drawArrays(G.TRIANGLES,0,3); }

const LATE='.lab,.tip,.fc';
function words(s){ SEC.forEach((e,i)=>{ const d=s-i, o=i===LAST&&d>0?1:1-sm(.29,.39,Math.abs(d)); e.classList.toggle('on',o>.01); if(o>.01)for(const c of e.children)c.style.opacity=c.matches(LATE)&&!STILL?o*sm(-.22,-.06,d):o; }); }
const stageEl=document.querySelector('#stage'); let dy=-1;
let last=0,clock=20,slow=0,cnt=0,tried=0;
function frame(now){ const raw=now-last, dt=Math.min(.05,raw/1000||0); last=now; const T=clamp((scrollY-stageEl.offsetTop)/SEC[0].offsetHeight,0,LAST+.35);
  { const d=Math.max(0,stageEl.offsetTop-scrollY); if(d!==dy){ dy=d; document.documentElement.style.setProperty('--dy',d+'px'); } }
  if(cur===null||STILL||Math.abs(T-cur)>3)cur=T; else { const d=(T-cur)*(1-Math.exp(-dt*11)), m=dt*2.6; cur+=clamp(d,-m,m); } DT=dt;      // a fast scroll still passes through every screen
  if(!(STILL&&!moved&&Math.abs(T-shown)<.0005)&&scrollY<after.offsetTop){ shown=T; moved=false; if(!STILL)clock+=dt; words(cur);
    const near=Math.min(Math.round(cur),LAST), p=cur-near, same=(p>0&&ORDER[near]===ORDER[near+1])||(p<0&&ORDER[near]===ORDER[near-1]), veil=same||(near===LAST&&p>0)?0:clamp((Math.abs(p)-.355)/.125), was=ACTIVE; ACTIVE=ORDER[near]; if(ACTIVE!=='tank'&&was==='tank')heatUser=null;
    if(G){ G.viewport(0,0,cv.width,cv.height); paint(near,p,veil,clock); }
    // give up sharpness before smoothness
    if(!STILL&&raw<200){ slow+=raw; if(++cnt===24){ if(slow/24>24&&q>.6&&tried<6){ q=Math.max(.6,q*.84); tried++; size(); } slow=0; cnt=0; } } }
  requestAnimationFrame(frame); }
// One swipe or turn of the wheel, one screen. The browser alone either stops between two screens or, with small wheel steps, never leaves the first.
{ let until=0, step=0, used=false, sum=0, lastT=0, lastA=0, dir=0; const tops=()=>[0,...SEC.slice(1).map(e=>stageEl.offsetTop+e.offsetTop),after.offsetTop];
  const to=y=>scrollTo({top:y,behavior:STILL?'instant':'smooth'});
  addEventListener('wheel',e=>{ if(e.ctrlKey||Math.abs(e.deltaX)>Math.abs(e.deltaY)||!e.deltaY)return; const T=tops(), end=T[T.length-1], y=scrollY, d=e.deltaY*(e.deltaMode===1?33:e.deltaMode===2?H:1), now=e.timeStamp, a=Math.abs(d), quiet=now-lastT, turn=d*dir<0;
    if(quiet>200||turn||(now>until&&(a>lastA*1.5+8||(now-step>1300&&a>=30)))){ used=false; if(quiet>400||turn)sum=0; }        // a new push, not the tail of the last one
    lastT=now; lastA=a; dir=d;
    if(!used&&y>end-2&&(d>0||y+d>end))return;                                                     // below the screens the page scrolls as any other
    e.preventDefault(); if(used||now<until)return; sum+=d; if(Math.abs(sum)<16)return;
    let i=0; while(i<T.length-1&&T[i+1]<=y+2)i++; const n=d>0?Math.min(i+1,T.length-1):y>T[i]+2?i:Math.max(i-1,0); used=true; sum=0; step=now; until=now+650; to(T[n]); },{passive:false}); }
function go(){ q=Math.min(devicePixelRatio||1,innerWidth>=1000?1.25:1.6); layout(); requestAnimationFrame(frame); }
let rt; addEventListener('resize',()=>{ if(document.documentElement.clientWidth===W&&Math.abs(innerHeight-H)<110&&'ontouchstart' in window)return; clearTimeout(rt); rt=setTimeout(layout,80); });
Promise.race([Promise.all(['500 27px Spectral','400 17px Spectral'].map(f=>document.fonts.load(f))),new Promise(r=>setTimeout(r,1500))]).then(go,go);

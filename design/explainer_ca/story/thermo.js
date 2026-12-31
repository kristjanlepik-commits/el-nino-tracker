// 3. The bath thermometer. Forty-five Decembers are scratched into the enamel at their real readings; the red column is this year.
{ const F=c=>57.63+c*1.8, T0=54, T1=65.2, NOW_F=F(SEA.years['2026']), OLD_F=F(SEA.years['2014']), c=document.createElement('canvas'), x=c.getContext('2d'); let tx=null, geo=null;
  const yOf=f=>geo.y1-(f-T0)/(T1-T0)*(geo.y1-geo.y0);
  function draw(A,pw){ const dpr=Math.min(2,Math.max(1.5,devicePixelRatio||1)); c.width=Math.round(pw*dpr); c.height=Math.round(pw*A*dpr); x.setTransform(dpr,0,0,dpr,0,0); const w=pw, h=pw*A; x.fillStyle='#e9e6dc'; x.fillRect(0,0,w,h); const ink='#0d1a24', u=clamp(pw/310,.95,1.3);
    let sd=5; const r=()=>{sd=(sd*16807)%2147483647;return sd/2147483647;}; const tube=.40*w;
    // plain degree lines, very quiet, so the scratches are the loud thing
    x.strokeStyle='#0d1a2430'; x.lineWidth=1; for(let f=54;f<=65;f++){ const y=yOf(f)*pw; x.beginPath(); x.moveTo(tube+.055*w,y); x.lineTo(tube+.095*w,y); x.stroke(); }
    x.strokeStyle=ink; x.lineCap='round'; for(const k in SEA.years){ if(k==='2026')continue; const y=yOf(F(SEA.years[k]))*pw, L=(.15+.13*r())*w, a=(r()-.5)*5*u; x.globalAlpha=.5+.45*r(); x.lineWidth=(.8+.7*r())*u; x.beginPath(); x.moveTo(tube-.06*w,y); x.quadraticCurveTo(tube-.06*w-L*.5,y+a*.4,tube-.06*w-L,y+a); x.stroke(); } x.globalAlpha=1;
    const lab=(f,big,small,col,wt)=>{ const y=yOf(f)*pw; x.fillStyle=col; x.textBaseline='alphabetic'; x.textAlign='left'; x.font='500 '+Math.round(27*u*wt)+'px Spectral,Georgia,serif'; x.fillText(big,tube+.115*w,y+8*u*wt); x.font='400 '+Math.round(Math.max(16.5,17*u))+'px Spectral,Georgia,serif'; x.fillText(small,tube+.115*w,y+8*u*wt+19*u); };
    lab(NOW_F,'64°F','this year','#a3210f',1.35); lab(OLD_F-.12,'62°F','old record, 2014',ink,1); lab(57.63,'58°F','normal',ink,1); }
  SCENES.thermo={ prep(){ tx=GLX.tex(); this.units={uM:tx.unit}; },
    layout(a,W,H){ const wide=W>=1000, water=wide?H*.86:H*.885, top=a.y+(wide?H*.04:6), pw=Math.min(a.w*(wide?.62:.86),(water-top)*.78,470), A=(H-top)/pw+.3, x0=a.cx-pw/2; geo={y0:.115,y1:(water-top)/pw-.09}; this.g={x0,top,pw,A,water,W,H}; draw(A,pw); if(tx)tx.up(c); },
    uni(p){ const g=this.g, k=STILL?1:sm(-.36,-.02,p), f=mix(57.63,NOW_F,k); return {box:[g.x0,g.H-g.top,g.pw],x:[g.A,(g.water-g.top)/g.pw,yOf(f),k]}; },
    body:`
uniform sampler2D uM;
float rbx(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return min(max(q.x,q.y),0.)+length(max(q,0.))-r; }
void main(){ vec2 f=gl_FragCoord.xy; float px=1./uBox.z; vec2 q=vec2(f.x-uBox.x,uBox.y-f.y)*px; float A=uX.x, wl=uX.y, heat=uX.w;
  float wave=(N(vec2(q.x*.10+uT*.012,uT*.02)).b-.5)*.045; float line=wl+wave; float under=smoothstep(-px,px,q.y-line);
  vec2 u=f/uRes; vec3 back=mix(vec3(.040,.066,.080),vec3(.018,.030,.038),u.y); vec2 wc=(f-vec2(uBox.x+uBox.z*1.02,uBox.y-uBox.z*.35))/uRes.y; back+=vec3(.10,.17,.20)*exp(-dot(wc,wc)*7.); back+=vec3(.20,.045,.015)*heat*exp(-max(line-q.y,0.)*1.9)*.55;
  vec2 rf=(vec2(N(q*.35+vec2(0.,uT*.03)).b,N(q*.35+vec2(.4,-uT*.025)).b)-.5)*.10*under*smoothstep(0.,.12,q.y-line); vec2 p=q+rf; p.x=mix(p.x,(p.x-.5)*.955+.5,under);
  float d=rbx(p-vec2(.5,A*.5),vec2(.5,A*.5),.075); vec3 c=back; c*=1.-.65*smoothstep(.16,-.04,rbx(q-vec2(.545,A*.5+.05),vec2(.5,A*.5),.09))*(1.-under);
  vec3 wat=mix(vec3(.05,.135,.165),vec3(.155,.022,.010),heat)*mix(1.,.45,sat((q.y-line)*1.8)); c=mix(c,wat,under);
  float e=px*1.2; if(d<e){ vec2 tuv=vec2(p.x,1.-p.y/A); vec3 a=pow(texture(uM,tuv).rgb,vec3(2.2)); vec2 h=vec2(px*1.3,0.); float bx=texture(uM,tuv+h.xy).g-texture(uM,tuv-h.xy).g, by=texture(uM,tuv+h.yx/A).g-texture(uM,tuv-h.yx/A).g;
    float rim=smoothstep(-.045,0.,d); vec2 ed=vec2(abs(p.x-.5)>.455?sign(p.x-.5):0.,p.y<.05?-1.:0.); vec3 n=normalize(vec3(ed*rim*.9+vec2(bx,by)*.28,1.));
    vec3 L=normalize(vec3(.62,-.42,.75)); float df=sat(dot(n,L)); float wear=N(p*.6).r; a*=mix(.94,1.03,wear); vec3 pl=a*(.24+.95*df)*mix(1.02,.70,sat(p.y/A*1.1)); pl+=pow(sat(dot(reflect(-L,n),vec3(0.,0.,1.))),30.)*.18; pl+=vec3(.16,.03,.008)*heat*exp(-max(line-q.y,0.)*3.2)*(1.-under);
    // chipped to the iron at the edges
    float ch=N(p*1.7).g+d*3.4-.055; vec3 iron=vec3(.045,.038,.036); pl=mix(pl,iron,smoothstep(.665,.685,ch)*step(p.y,wl)*smoothstep(-.10,-.03,d));
    // glass tube and the red column
    float tx=(p.x-.40)/.036; float tb=max(abs(p.x-.40)-.036,.055-p.y); vec2 bc=vec2(.40,wl+.17); float bl=length(p-bc)-.085; pl*=1.-.40*smoothstep(.035,-.01,min(max(abs(p.x-.416)-.036,.06-p.y),1.));
    float tm=smoothstep(px,-px,tb); vec3 gl=vec3(.56,.57,.54)*(1.-.55*tx*tx); float col=step(uX.z,p.y)*smoothstep(px,-px,abs(p.x-.40)-.0215); vec3 rd_=vec3(.60,.030,.012)*(1.25-pow(abs(tx/.62),2.)); gl=mix(gl,rd_,col); gl+=smoothstep(.16,.02,abs(tx-.42))*.55+smoothstep(.12,.0,abs(tx+.66))*.16; pl=mix(pl,gl,tm);
    float bm=smoothstep(px,-px,bl); vec2 bn=(p-bc)/.085; pl=mix(pl,vec3(.60,.028,.012)*(1.1-.6*dot(bn,bn))+smoothstep(.25,.0,length(bn-vec2(.35,-.4)))*.6,bm);
    pl=mix(pl,mix(pl*mix(vec3(.34,.62,.68),vec3(.62,.13,.08),heat),wat,.58+.35*sat((q.y-line)*1.3)),under); c=mix(c,pl,smoothstep(e,-e,d)); }
  // the water's skin
  float s=smoothstep(.012,.0,abs(q.y-line-.006)); c+=s*mix(vec3(.30,.44,.48),vec3(.95,.38,.20),heat)*(.35+.65*N(vec2(q.x*.33,uT*.03)).b)*.8; float ca=pow(sat(1.-abs(N(q*vec2(.5,1.1)+vec2(uT*.012,0.)).b-.5)*6.),3.); c+=under*ca*mix(vec3(.03,.06,.06),vec3(.10,.03,.012),heat)*exp(-(q.y-line)*4.);
  float hh=line-q.y; if(hh>0.){ float s2=smoothstep(.40,.86,fog(vec2(q.x*.62,-q.y*.40)*.8,uT*.8)); s2*=exp(-hh*mix(3.2,1.5,heat))*smoothstep(0.,.04,hh); c=mix(c,vec3(.56,.62,.64),s2*mix(.42,.72,heat)*mix(1.,.30,step(d,0.))); }
  put(film(c*1.12)); }` }; }

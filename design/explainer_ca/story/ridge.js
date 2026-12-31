// 6. The mountains. The river in the sky, seen from the side, flows over the real ground from Santa Cruz to San Jose.
// Kristjan, 31 December: "the airflow over mountains was better and we should skip the cold mirror".
{ const pic=document.createElement('canvas'), x=pic.getContext('2d'); let pt,rt,g=null;
  const lerp=(T,q)=>{ if(q<=T[0][0])return T[0][1]; for(let i=1;i<T.length;i++)if(q<=T[i][0]){const u=(q-T[i-1][0])/(T[i][0]-T[i-1][0]);return mix(T[i-1][1],T[i][1],u*u*(3-2*u));} return T[T.length-1][1]; };
  const X0=-5,X1=33.5;
  function picture(){ const {W,H,base,top}=g, s=Math.min(1.5,devicePixelRatio||1)*Math.min(1,1500/W); pic.width=W*s; pic.height=H*s; x.setTransform(s,0,0,s,0,0); const px=q=>(q-X0)/(X1-X0)*W, py=f=>base-f/2199*(base-top);
    let r=x.createLinearGradient(0,0,0,base); r.addColorStop(0,'#1b2a33'); r.addColorStop(.55,'#3b515b'); r.addColorStop(1,'#6b838b'); x.fillStyle=r; x.fillRect(0,0,W,H);
    let sd=9; const rnd=()=>{sd=(sd*16807)%2147483647;return sd/2147483647;};
    for(let i=0;i<46;i++){ const a=rnd()*W,b=rnd()*base*.72,q=(60+rnd()*160)*(W/900+.5), v=rnd()>.5?'14,24,31':'150,170,176'; x.save(); x.translate(a,b); x.scale(1,.5); const z=x.createRadialGradient(0,0,0,0,0,q); z.addColorStop(0,'rgba('+v+',.20)'); z.addColorStop(1,'rgba('+v+',0)'); x.fillStyle=z; x.fillRect(-q,-q,q*2,q*2); x.restore(); }
    const N1=(q,k)=>Math.sin(q*1.7+k)*.5+Math.sin(q*4.1+k*2.3)*.28+Math.sin(q*9.7+k*1.1)*.14+Math.sin(q*21+k*3)*.08;
    // paler ranges behind, for depth only
    for(const [k,up,co] of [[2,.50,'#5a727b'],[5,.30,'#40565f']]){ x.fillStyle=co; x.beginPath(); x.moveTo(0,H); for(let i=0;i<=W;i+=2){ const q=mix(X0,X1,i/W); x.lineTo(i,base-(base-top)*(up*(.55+.45*Math.exp(-Math.pow((q-12-k)/11,2)))+N1(q*.55,k)*.055)*sm(-3,3,q+k)); } x.lineTo(W,H); x.fill(); }
    // the real profile, with trees along the crest
    r=x.createLinearGradient(0,top,0,H); r.addColorStop(0,'#13211f'); r.addColorStop(1,'#0a1316'); x.fillStyle=r; x.beginPath(); x.moveTo(px(0),H); for(let i=px(0);i<=W;i+=1.5){ const q=mix(X0,X1,i/W), f=lerp(MT.ground,q); x.lineTo(i,py(f)-(1+rnd()*5*clamp(f/900))*(H/800+.3)); } x.lineTo(W,H); x.fill();
    // the hot sea at its foot
    r=x.createLinearGradient(0,base-2,0,H); r.addColorStop(0,'#c0412a'); r.addColorStop(.25,'#8e2413'); r.addColorStop(1,'#3a1210'); x.fillStyle=r; x.fillRect(0,base,px(0)+1,H-base); x.fillStyle='#ffc8b4'; for(let i=0;i<70;i++){ const a=rnd()*px(0), b=base+Math.pow(rnd(),1.6)*(H-base); x.globalAlpha=.3*rnd(); x.fillRect(a,b,Math.min(px(0)-a,8+rnd()*26),1.2); } x.globalAlpha=1;
    // the lights of San Jose
    for(let i=0;i<60;i++){ const q=24+rnd()*9; x.fillStyle='rgba(255,214,160,'+(.3+.6*rnd())+')'; x.fillRect(px(q),py(lerp(MT.ground,q))+3+rnd()*(H-base)*.35,1.7,1.7); }
    if(pt)pt.up(pic); g.px=px; g.py=py; }
  // across the picture: the ground, the ground as the air meets it (a little ahead, rounded off), and the rain its gauges measured
  function across(){ const n=512, d=new Uint8Array(n*4), land=q=>q<0?0:lerp(MT.ground,q)/2199; for(let i=0;i<n;i++){ const q=mix(X0,X1,(i+.5)/n); let s=0,w=0; for(let k=-14;k<=14;k++){ const z=Math.exp(-k*k/60); s+=z*land(q+1.0+k*.35); w+=z; } d[i*4]=255*land(q); d[i*4+1]=255*s/w; d[i*4+2]=255*clamp((q<0?MT.rain[0][1]:lerp(MT.rain,q))/10.5); d[i*4+3]=255; } rt.up(d,n,1); }
  SCENES.ridge={ prep(){ pt=GLX.tex({mip:true}); rt=GLX.tex(); this.units={uM:pt.unit,uR:rt.unit}; across(); },
    layout(a,W,H){ const wide=W>=1000; g={W,H,base:H*(wide?.79:.775),top:wide?H*.53:a.y+a.h*.40}; picture(); this.g=g; },
    uni(){ return {box:[1-g.base/g.H,(g.base-g.top)/g.H,0],x:[X0,X1,0,0]}; },
    body:`
uniform sampler2D uM,uR;
float h1(vec2 p){ return textureLod(uN,(floor(p)+.5)/512.,0.).a; }
float rain(vec2 f,float g){ float s=0.; for(int i=0;i<3;i++){ float z=1.+float(i)*.55; vec2 p=f/uRes.y*vec2(120.,5.2)*z; p.x+=p.y*.9; float col=floor(p.x); p.y+=uT*(4.2+2.*h1(vec2(col,7.+float(i))))+h1(vec2(col,3.))*9.; float r=h1(vec2(col,floor(p.y)+float(i)*31.)); float on=step(1.-.80*g*g-.03,r); float x=abs(fract(p.x)-.5); s+=on*smoothstep(.34,.08,x)*smoothstep(0.,.5,fract(p.y))*smoothstep(1.,.86,fract(p.y))*(.95-.22*float(i)); } return s; }
// streaks drawn out along the flow. b runs across the river of air, from its underside to its top
float air(float x,float b){ float w=(N(vec2(x*.16-uT*.018,b*.22)).r-.5)*.30; float a=N(vec2(x*.20-uT*.040,(b+w)*.55)).r, c=N(vec2(x*.34-uT*.072,(b+w)*1.70+.3)).g, d=N(vec2(x*.62-uT*.120,(b+w)*4.6+.1)).b, e=N(vec2(x*1.1-uT*.19,(b+w)*10.)).r; float v=a*.34+c*.34+d*.22+e*.10; return smoothstep(.36,.70,v); }
void main(){ vec2 f=gl_FragCoord.xy,v=f/uRes; float asp=uRes.x/uRes.y, m=mix(uX.x,uX.y,v.x), R=uBox.y; vec3 t=textureLod(uR,vec2(v.x,.5),0.).rgb; float gy=uBox.x+t.r*R, lift=t.g*R;
  vec3 c=textureLod(uM,v,0.).rgb; c=c*c; float sky=smoothstep(gy-.002,gy+.004,v.y)*step(uBox.x,v.y);
  float b=(v.y-uBox.x-lift-.035-.035*smoothstep(.2,1.,t.b))/(.10*1.+.42*R+.02-.42*lift);                 // the band narrows over the crest, as air does
  float wet=1.-.80*smoothstep(12.,21.,m), body=smoothstep(-.12,.30,b)*smoothstep(1.12,.62,b);
  // rain from the underside of the river to the ground, as heavy as the gauges measured
  float ro=rain(f,t.b*1.12)*step(uBox.x,v.y)*smoothstep(.95,.25,b)*smoothstep(uBox.x,uBox.x+.05,v.y+.05*sky); c=mix(c,vec3(.66,.76,.79),sat(ro*mix(.30,.80,sky))); c=mix(c,vec3(.20,.27,.30),t.b*t.b*.42*sky*smoothstep(.5,.0,b));
  float x=v.x*max(asp,.9)*1.15, s=air(x,b), hi=air(x+.012,b+.06); float cloud=exp(-pow((m-10.)/6.5,2.));
  float den=body*wet*sat(s*.92+.20+cloud*.30); vec3 col=mix(vec3(.30,.38,.41),vec3(.88,.91,.91),sat(.35+s*.75+(s-hi)*.8)); c=mix(c,col*mix(1.,.82,cloud*smoothstep(.45,0.,b)),den*.95*mix(sky,1.,.0));
  // over the hot sea the lowest air is lit from below
  c+=vec3(.20,.040,.012)*smoothstep(3.,-3.,m)*exp(-max(v.y-uBox.x,0.)*9.)*sky;
  c*=1.-.30*pow(length((v-.5)*vec2(1.1,1.)),2.); put(sqrt(max(c,0.))); }` };
}

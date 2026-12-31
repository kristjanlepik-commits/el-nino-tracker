// 1. The bath. A rolled-rim enamel tub, still water, steam against a window. The camera then rises until there is only water.
SCENES.bath={ body:`
float rb(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return min(max(q.x,q.y),0.)+length(max(q,0.))-r; }
const vec2 TB=vec2(1.12,2.15);
float map(vec3 p){ float d=rb(p.xz,TB,1.05); float lip=length(vec2(d-.085,p.y-.30))-.085; float w=max(abs(d-.035+min(p.y,0.)*.12)-.03,p.y-.30); return min(lip,w); }
vec3 nor(vec3 p){ vec2 e=vec2(.004,0.); return normalize(vec3(map(p+e.xyy)-map(p-e.xyy),map(p+e.yxy)-map(p-e.yxy),map(p+e.yyx)-map(p-e.yyx))); }
float march(vec3 ro,vec3 rd,float t,float far,int n){ for(int i=0;i<n;i++){ float d=map(ro+rd*t); if(d<.0025*t)return t; t+=d*.92; if(t>far)break; } return -1.; }
// the room: a tall window with a cross bar, on a dark tiled wall
vec3 room(vec3 ro,vec3 rd){ vec3 c=vec3(.018,.030,.037)*(1.+.5*rd.y); float z=-6.4; if(rd.z<-.01){ float t=(z-ro.z)/rd.z; vec2 w=(ro+rd*t).xy, p=w-vec2(2.15,2.55);
   vec2 q=abs(p)-vec2(.86,1.5); float d=max(q.x,q.y), s=.05+.02*t; float win=smoothstep(s,-s,d); float bar=smoothstep(.0,.09,abs(p.x))*smoothstep(.0,.09,abs(p.y-.35)); c+=vec3(.62,.80,.90)*1.25*win*mix(.40,1.,bar)*(.75+.25*N(p*.12).r); c+=vec3(.10,.15,.18)*exp(-max(d,0.)*1.1)*.55;
   vec2 g=abs(fract(w*vec2(1.6,3.2)+vec2(.5*step(.5,fract(w.y*1.6)),0.))-.5); c*=1.-.25*smoothstep(.47,.495,max(g.x,g.y))*(1.-win); }
  return c; }
vec3 enamel(vec3 p,vec3 n,vec3 rd){ vec3 L=normalize(vec3(2.1,2.7,-5.6)-p); float df=sat(dot(n,L)*.8+.2); float up=.5+.5*n.y; vec3 c=vec3(.72,.71,.66)*(df*vec3(.62,.78,.86)*.95+up*vec3(.07,.095,.11)); vec3 r=reflect(rd,n); float f=.04+.96*pow(1.-sat(dot(-rd,n)),5.); c+=room(p,r)*f*1.6; float sh=sat(p.y*3.2+.45); return c*mix(.45,1.,sh); }
void main(){ vec2 uv=(gl_FragCoord.xy-uBox.xy)/uBox.z; float lift=smoothstep(.06,.62,uP);
  float pitch=mix(.235,1.5,lift); vec3 ta=vec3(0.,.12,mix(-.25,.0,lift)); float R=mix(4.7,2.6,lift); vec3 fw=vec3(0.,-sin(pitch),-cos(pitch)), ro=ta-fw*R, up=vec3(0.,cos(pitch),-sin(pitch)); vec3 rd=normalize(fw*mix(2.3,1.3,lift)+vec3(1.,0.,0.)*uv.x+up*uv.y);
  float tb=march(ro,rd,1.2,11.,72), tw=rd.y<0.?-ro.y/rd.y:-1.; vec3 pw=ro+rd*tw; float din=rb(pw.xz,TB,1.05);
  vec3 c; float tz=12.;
  if(tw>0.&&din<.03&&(tb<0.||tw<tb)){ vec2 q=pw.xz; float t=uT*.05; vec2 g=(vec2(N(q*.16+vec2(t*.4,t)).b,N(q*.16+vec2(.37-t,.61+t*.5)).b)-.5)*.5+(vec2(N(q*.41-vec2(t,t*.7)).b,N(q*.41+vec2(.2+t,.8)).b)-.5)*.22; vec3 n=normalize(vec3(g.x*.16,1.,g.y*.16));
    float f=.02+.98*pow(1.-sat(dot(-rd,n)),5.); vec3 r=reflect(rd,n); vec3 rc=room(pw,r); float tr=march(pw+n*.01,r,.02,4.5,26); if(tr>0.){ vec3 p=pw+r*tr; rc=enamel(p,nor(p),r); }
    float ca=pow(sat(1.-abs(N(q*.22+g*.10+t*.3).b-.5)*5.),3.); vec3 deep=mix(vec3(.030,.105,.125),vec3(.085,.215,.235),sat(1.+din*1.4)); deep+=ca*vec3(.05,.11,.115)*mix(.5,1.,lift); c=mix(deep,rc,f); tz=tw; }
  else if(tb>0.){ vec3 p=ro+rd*tb; c=enamel(p,nor(p),rd); tz=tb; }
  else { c=room(ro,rd); if(rd.y<0.){ float t=(-1.6-ro.y)/rd.y; vec3 p=ro+rd*t; if(p.z>-6.4)c=vec3(.012,.019,.023)+room(p,reflect(rd,vec3(0.,1.,0.)))*.10; } }
  // steam: thin sheets standing over the water, back to front, brightest where the window is behind them
  float amt=mix(1.,.35,lift); for(int i=0;i<9;i++){ float z=-1.95+float(i)*.44; float t=(z-ro.z)/rd.z; if(rd.z>-.02||t<.3||t>tz)continue; vec3 p=ro+rd*t; float h=p.y; if(h<0.)continue;
    float sway=(N(vec2(z*.31,h*.10-uT*.021)).r-.5)*h*1.1; float e=smoothstep(1.35,.2,abs(p.x-sway*.8)/(1.+h*.35))*smoothstep(0.,.10,h)*exp(-h*.62); vec2 s=vec2(p.x+sway,h*.62-uT*.115)*.34+vec2(float(i)*.37,float(i)*.19); float d=N(s+(N(s*.7+.3).rg-.5)*.16).r*N(s*2.1+vec2(.4,.1)).g; d=smoothstep(.17,.52,d)*e; float lt=.35+1.5*exp(-length(p.xy-vec2(1.15,1.7))*.75); c=mix(c,vec3(.52,.62,.66)*lt,sat(d*.36*amt)); }
  { vec2 v=gl_FragCoord.xy/uRes; float wd=step(1000.,uX.x); c*=1.-mix(.80*smoothstep(.66,.90,v.y)*smoothstep(1.25,.70,v.x),.62*smoothstep(.55,.0,v.x),wd); } c*=1.-.35*pow(length((gl_FragCoord.xy/uRes-.5)*vec2(1.1,1.)),2.); put(film(c*1.35)); }`,
  box:(a,W,H)=>W>=1000?[a.cx,H*.47,H*.62]:[W/2,H*.36,Math.min(W*.98,H*.72)] };

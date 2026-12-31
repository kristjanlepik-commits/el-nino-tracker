// 4. The same warm sea, now with five glass jars standing in it. Over a normal sea the air fills four; over this one it fills the
// fifth as well. Kristjan, 31 December, of a single tank whose mist rose by a quarter: "it does not look like a big enough change".
// Same number, 1.07^3.32 = 1.25, but empty to full instead of a slightly higher line.
SCENES.tank={ MORE:Math.pow(1.07,3.32)-1, heat:0, lev:0, t0:null,
  layout(a,W,H){ const wide=W>=1000, ph=W<700, water=Math.round(H*(wide?.735:.725)), top=a.y+(wide?H*.07:10)+(ph?54:66), pw=Math.min(a.w*(wide?.86:ph?.90:.80),(water-top)*1.75); this.g={x0:a.cx-pw/2,cx:a.cx,top,pw,water,W,H}; },
  // the sea warms by itself once, from the moment the jars come into view (Kristjan: "otherwise they scroll forwards"); then it is the reader's. The air follows the sea with a lag, as cause and effect
  step(p,dt){ if(STILL){ this.heat=heatUser??1; this.lev=this.want(); return; } if(Math.abs(p)<.34)this.t0=(this.t0??0)+dt; else if(Math.abs(p)>.4){ this.t0=null; }
    this.heat=heatUser??1-Math.pow(1-clamp(((this.t0??0)-.1)/3.4),1.6); this.lev+=(this.want()-this.lev)*(1-Math.exp(-dt*2.6)); },
  want(){ return (Math.pow(1.07,3.32*this.heat)-1)/this.MORE; },          // how full the fifth jar is
  uni(){ const g=this.g; return {box:[g.x0,g.H-g.top,g.pw],x:[(g.water-g.top)/g.pw,this.heat,this.lev,0]}; },
  body:`
float rbx(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return min(max(q.x,q.y),0.)+length(max(q,0.))-r; }
float wl,heat;
// how thick the mist is: slow billows, drawn out upward near the water where it lifts off. lv is how full this jar is
float mist(vec2 q,float lv,float id){ float h=wl-q.y; vec2 s=vec2(q.x*1.7+id*.37,q.y*.95+id*.19); vec2 w=(N(s*.30+vec2(uT*.005,uT*.016)).rg-.5)*.42; float a=N(s*.62+w+vec2(0.,uT*.034)).r, b=N(s*1.45+w*1.25+vec2(.3,uT*.066)).g, c=N(s*3.6+w*1.5+vec2(.1,uT*.12)).r;
  float v=a*.50+b*.32+c*.18; float edge=(N(vec2(s.x*.6+uT*.008,uT*.016)).g-.5)*.06+(b-.5)*.09; float top=h-wl*lv*mix(1.,1.16,smoothstep(.75,1.,lv))-edge*smoothstep(0.,.2,lv); float fill=smoothstep(.035,-.060,top)*smoothstep(0.,.05,lv);
  float st=N(vec2(s.x*1.9+w.x*1.4,s.y*.30+uT*.075)).g; st=smoothstep(.50,.80,st)*exp(-h*4.2)*mix(.35,.85,heat);
  return fill*sat(smoothstep(.14,.74,v)*.80+st+.32); }
void main(){ vec2 f=gl_FragCoord.xy; float px=1./uBox.z; vec2 q=vec2(f.x-uBox.x,uBox.y-f.y)*px; wl=uX.x; heat=uX.y; float lev=uX.z;
  float line=wl+(N(vec2(q.x*.10+uT*.012,uT*.02)).b-.5)*.030, under=smoothstep(-px,px,q.y-line), hh=line-q.y; vec2 u=f/uRes;
  vec3 back=mix(vec3(.036,.060,.073),vec3(.016,.027,.034),u.y); vec2 wc=(f-vec2(uBox.x+uBox.z*1.02,uBox.y-uBox.z*.25))/uRes.y; back+=vec3(.070,.120,.142)*exp(-dot(wc,wc)*6.); back+=vec3(.23,.050,.016)*heat*exp(-max(hh,0.)*2.3)*.55;
  vec3 c=back; float id=clamp(floor(q.x*5.),0.,4.), ex=step(3.5,id), bot=wl+.12; vec2 j=q-vec2((id+.5)*.2,bot*.5); float d=rbx(j,vec2(.088,bot*.5),.050);
  // clear air in each jar, then the mist, lit from the window side and from the hot sea under it. The extra jar glows with the sea's own red
  if(d<0.&&hh>0.){ c=mix(c*.75,vec3(.016,.030,.038),.50); float lv=mix(1.,lev,ex), m=mist(q,lv,id); vec2 L=vec2(.034,-.030); float lit=sat(.50+(m-mist(q+L,lv,id))*1.15+(m-.5)*.35); vec3 fogc=mix(vec3(.20,.27,.30),vec3(.74,.80,.82),lit); fogc=mix(fogc,fogc*vec3(1.10,.62,.50)+vec3(.20,.035,.008),heat*exp(-hh*5.)*.70*(1.-ex)); fogc=mix(fogc,mix(vec3(.30,.105,.085),vec3(.86,.47,.40),lit),ex); fogc*=1.-.42*pow(abs(j.x)/.088,3.); c=mix(c,fogc,sat(m*1.15)*.95); }
  // water: cool blue to hot red, as on the screen before
  vec3 wat=mix(vec3(.045,.135,.170),vec3(.205,.028,.012),heat)*mix(1.,.42,sat((q.y-line)*1.7)); float ca=pow(sat(1.-abs(N(q*vec2(.42,.95)+vec2(uT*.012,uT*.006)).b-.5)*6.),3.); wat+=ca*mix(vec3(.04,.085,.09),vec3(.22,.055,.020),heat)*exp(-max(q.y-line,0.)*3.); c=mix(c,wat,under);
  float s=smoothstep(.010,.0,abs(q.y-line-.004)); c+=s*mix(vec3(.30,.44,.48),vec3(.98,.42,.22),heat)*(.4+.6*N(vec2(q.x*.33,uT*.03)).b)*.8;
  // the glass: a thin bright edge, a soft inner wall, a long reflection
  float fade=1.-smoothstep(line-.01,line+.05,q.y); float e=smoothstep(px*2.6,px*.6,abs(d+px*1.5)); c+=e*vec3(.50,.60,.63)*.80*fade; c+=smoothstep(-.016,0.,d)*step(d,0.)*vec3(.09,.12,.13)*fade; if(d<0.&&hh>0.){ float r=smoothstep(.007,.002,abs(j.x+.060))*.20+smoothstep(.012,.004,abs(j.x-.062))*.08; c+=r*vec3(.8,.92,1.)*smoothstep(.0,.10,q.y-.06)*smoothstep(0.,.10,hh); }
  // a rule over the four jars of a normal December, and one over the jar that is new
  float ry=smoothstep(px*1.6,px*.6,abs(q.y+px*11.)); c=mix(c,vec3(.80,.80,.76),ry*step(.012,q.x)*step(q.x,.788)*.9); c=mix(c,vec3(.85,.30,.22),ry*step(.812,q.x)*step(q.x,.988)*smoothstep(.10,.55,lev));
  c*=1.-.35*pow(length((u-.5)*vec2(1.1,1.)),2.); put(film(c*1.15)); }` };

"""The California explainer as a short square clip for social posts: MP4 for quality, GIF because Kristjan asked for one.

Frames come from the page itself with its clock driven by hand, so the motion is even however slow the capture is.
Run:  python3 design/california_clip.py <out folder>        (outside the repo: qa_check blocks every push over a 5 MB file. Needs system python,
                                                          playwright, PIL, swiftc and the preview server)
      python3 design/california_clip.py <out folder> 3 0    (one of three parts, so that three can run side by side; then "join")
"""
import subprocess
import sys
from pathlib import Path

FPS, SIDE, SCALE = 25, 720, 1.5
GIF, GIF_STEP, COLOURS = 480, 3, 104                      # X takes a GIF of up to 15 MB
URL = "http://127.0.0.1:8099/floods/a-river-in-the-sky/index.html"
# (seconds, screen at the start, screen at the end, footer). Screens are counted from 0, as the page counts them
SHOTS = [(1.6, 0, 0, ""), (1.0, 2.55, 3, ""), (4.0, 3, 3, "Sea temperature: NOAA. The jars are an illustration."),
         (1.6, 3.62, 4, "NOAA analysis, Tuesday 29 December"), (1.4, 4, 4, "NOAA analysis, Tuesday 29 December"),
         (1.6, 4, 5, "NOAA analysis, Tuesday 29 December. The rising vapour is drawn."), (2.2, 5, 5, "NOAA analysis, Tuesday 29 December. The rising vapour is drawn."),
         (.9, 5.55, 6, ""), (2.6, 6, 6, "Rain, 28 to 30 December: NOAA gauges, preliminary")]
CLOCK = """(()=>{ let q=[],n=0; window.__t=0; window.requestAnimationFrame=f=>{q.push(f);return ++n;}; window.__tick=ms=>{ window.__t+=ms; const r=q; q=[]; for(const f of r)f(window.__t); }; })()"""
CSS = """html{scroll-snap-type:none!important;scrollbar-width:none} ::-webkit-scrollbar{display:none} .cue,.tip,#stage .heat{display:none!important} .mast-over{display:none}
#foot{position:fixed;left:44px;right:44px;bottom:20px;display:flex;justify-content:space-between;align-items:baseline;gap:20px;font:400 15px/1.2 Spectral,serif;color:#f1f0ec;text-shadow:0 0 8px #0d1a24,0 0 3px #0d1a24;z-index:9} #foot b{font-weight:500;font-size:18px;white-space:nowrap}"""


def plan():
    out = []
    for sec, a, b, foot in SHOTS:
        n = round(sec * FPS)
        for i in range(n):
            u = (i + 1) / n
            out.append((a + (b - a) * u * u * (3 - 2 * u), foot))
    return out


def capture(out, parts, part):
    from playwright.sync_api import sync_playwright
    P = plan()
    lo, hi = len(P) * part // parts, len(P) * (part + 1) // parts
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-angle=metal", "--ignore-gpu-blocklist", "--enable-gpu"])
        g = b.new_page(viewport=dict(width=SIDE, height=SIDE), device_scale_factor=SCALE)
        g.add_init_script(CLOCK)
        g.goto(URL)
        g.wait_for_timeout(1800)
        g.add_style_tag(content=CSS)
        g.evaluate("()=>{ const f=document.createElement('div'); f.id='foot'; f.innerHTML='<span></span><b>The Long Swell</b>'; document.body.append(f); tried=99; q=%s; layout(); __tick(40); }" % SCALE)
        for i, (k, foot) in enumerate(P[:hi]):
            g.evaluate("([k,t])=>{ scrollTo({top:stageEl.offsetTop+k*SEC[0].offsetHeight,behavior:'instant'}); document.querySelector('#foot span').textContent=t; __tick(%s); }" % (1000 / FPS), [k, foot])
            if i >= lo:                                             # earlier frames are played, not photographed, so each part starts in the right state
                g.screenshot(path=str(out / f"f{i:04d}.jpg"), type="jpeg", quality=95)
        b.close()
    print("part", part, lo, hi)


def card():
    """The share picture, 1200 x 630: the first screen, with its title large enough to read in a feed."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-angle=metal", "--ignore-gpu-blocklist", "--enable-gpu"])
        g = b.new_page(viewport=dict(width=1200, height=630))
        g.add_init_script(CLOCK)
        g.goto(URL)
        g.wait_for_timeout(1500)
        g.add_style_tag(content=CSS + "#stage [data-s=bath] h1{font-size:88px!important;line-height:1!important} #stage [data-s=bath] .words p{font-size:32px!important;max-width:13em!important} #foot b{font-size:26px} ")
        g.evaluate("()=>{ const f=document.createElement('div'); f.id='foot'; f.innerHTML='<span></span><b>The Long Swell</b>'; document.body.append(f); tried=99; q=1.5; layout(); for(let i=0;i<90;i++)__tick(40); }")
        g.screenshot(path=str(Path(__file__).with_name("explainer_ca") / "card.jpg"), type="jpeg", quality=90)
        b.close()


def join(out):
    from PIL import Image
    tool = out / "frames_to_mp4"
    subprocess.run(["swiftc", "-O", str(Path(__file__).with_name("frames_to_mp4.swift")), "-o", str(tool)], check=True)
    subprocess.run([str(tool), str(out), str(FPS), str(out / "california-flooding.mp4")], check=True)
    # the GIF: every third frame, smaller, each with its own colours, since the clip runs from blue to red
    F = [Image.open(f).convert("RGB").resize((GIF, GIF), Image.LANCZOS) for f in sorted(out.glob("f*.jpg"))[::GIF_STEP]]
    Q = [f.quantize(COLOURS, method=Image.MEDIANCUT, dither=Image.Dither.NONE) for f in F]
    Q[0].save(out / "california-flooding.gif", save_all=True, append_images=Q[1:], duration=1000 * GIF_STEP // FPS, loop=0, optimize=False)
    for n in ("mp4", "gif"):
        print(n, round((out / f"california-flooding.{n}").stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    if sys.argv[2:] == ["card"]:
        card()
    elif sys.argv[2:] == ["join"]:
        join(out)
    elif len(sys.argv) > 2:
        capture(out, int(sys.argv[2]), int(sys.argv[3]))
    else:
        capture(out, 1, 0)
        join(out)

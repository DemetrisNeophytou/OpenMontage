#!/usr/bin/env python3
"""Neopoly premium shorts editor (HyperFrames). Replaces the old Pillow render.py.
Usage:
  python3 build.py SHORT_DIR/plan.json            # write SHORT_DIR/hf/index.html (+ assets)
  python3 build.py SHORT_DIR/plan.json snap 1 9 27 # snapshots -> SHORT_DIR/snaps/
  python3 build.py SHORT_DIR/plan.json render      # video.mp4 -> mix -> final.mp4 (-14 LUFS) + final_upload.mp4 (<25 MB)
Needs: node>=22.19, ffmpeg, ~/np_hf/node_modules (npm i hyperframes@0.10.27 gsap@3.14.2), fonts/grain/sfx in ~/np_hf/kit.
Schema: see PIPELINE_HF.md. Words come from words.py (exact timings, script spelling).
"""
import json, os, sys, shutil, subprocess, re

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.environ.get('NP_HF_KIT', os.path.join(HERE, 'kit'))
NODE = os.environ.get('NP_HF_NODE', os.path.join(HERE, 'node'))  # folder with node_modules/hyperframes
ENV = dict(os.environ, HYPERFRAMES_NO_TELEMETRY='1', DO_NOT_TRACK='1')

pj = os.path.abspath(sys.argv[1]); ROOT = os.path.dirname(pj); P = json.load(open(pj))
END = float(P['end']); OUT = os.path.join(ROOT, 'hf')

# ---------- captions ----------
W = json.load(open(os.path.join(ROOT, P.get('words', 'words.json'))))
cmap = P.get('caption_map', [])          # [["δώδεκα κόμμα πέντε τοις εκατό", "12,5%"], ...]
hide = P.get('hide', [])                 # [[t0,t1], ...] windows without captions (big graphics talk)
def clean(w): return re.sub(r'[^\w%,.$€\']', '', w.lower()).strip('.,')
gold = {clean(g) for g in P.get('gold', [])}
toks = []; i = 0
while i < len(W):
    hit = None
    for sp, disp in cmap:
        n = len(sp.split())
        if [clean(x['w']) for x in W[i:i + n]] == [clean(x) for x in sp.split()]:
            tail = W[i + n - 1]['w'][-1] if W[i + n - 1]['w'][-1] in ',.;:' else ''
            hit = ({'w': disp + tail, 's': W[i]['s'], 'e': W[i + n - 1]['e'], 'g': True}, n); break
    if hit: toks.append(hit[0]); i += hit[1]
    else:
        w = W[i]; toks.append({'w': w['w'], 's': w['s'], 'e': w['e'], 'g': clean(w['w']) in gold}); i += 1
groups, cur = [], []
for k, t in enumerate(toks):
    cur.append(t); nx = toks[k + 1] if k + 1 < len(toks) else None
    if nx is None or len(cur) >= P.get('cap_words', 3) or t['w'][-1] in ',.;:?' or nx['s'] - t['e'] > 0.15:
        groups.append(cur); cur = []

H, JS = [], []
def clip(id_, t0, t1, track, inner, cls='', style=''):
    H.append(f'<div id="{id_}" class="clip {cls}" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{track}" style="{style}">{inner}</div>')

# ---------- shots ----------
os.makedirs(os.path.join(OUT, 'assets'), exist_ok=True)
MOVES = {'in': ('scale:1.06', 'scale:1.17'), 'out': ('scale:1.18', 'scale:1.05'), 'left': ('scale:1.14,x:40', 'scale:1.14,x:-40'),
         'right': ('scale:1.14,x:-40', 'scale:1.14,x:40'), 'up': ('scale:1.14,y:50', 'scale:1.14,y:-50'), 'down': ('scale:1.14,y:-50', 'scale:1.14,y:50')}
cuts = []
for i, s in enumerate(P['shots']):
    t0, t1 = float(s['t0']), float(s['t1'])
    t1x = min(END, t1 + 0.15) if i + 1 < len(P['shots']) else END   # 0.15 s overlap for the cross-dissolve
    src = os.path.join(ROOT, s['src']); name = f'shot{i:02d}'
    if s['src'].endswith('.mp4'):
        shutil.copy(src, os.path.join(OUT, 'assets', name + '.mp4'))
        H.append(f'<video id="s{i}" class="clip shot" src="assets/{name}.mp4" data-start="{t0:.3f}" data-duration="{t1x - t0:.3f}" data-media-start="{s.get("off", 0.15)}" data-track-index="{i % 2}" muted playsinline></video>')
        JS.append(f'tl.fromTo("#s{i}",{{scale:1.18}},{{scale:1.0,duration:{t1x - t0:.2f},ease:"power2.out"}},{t0:.2f});')
    else:
        dst = os.path.join(OUT, 'assets', name + '.jpg')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', 'scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,unsharp=5:5:0.6', '-q:v', '2', dst], check=True)
        H.append(f'<img id="s{i}" class="clip shot" src="assets/{name}.jpg" data-start="{t0:.3f}" data-duration="{t1x - t0:.3f}" data-track-index="{i % 2}">')
        frm, to = MOVES[s.get('move', 'in')]
        JS.append(f'tl.fromTo("#s{i}",{{{frm}}},{{{to},duration:{t1x - t0:.2f},ease:"sine.inOut"}},{t0:.2f});')
    if i > 0:
        cuts.append(t0)
        JS.append(f'tl.fromTo("#s{i}",{{opacity:0}},{{opacity:1,duration:0.18,ease:"none",immediateRender:false}},{t0:.2f});')
        JS.append(f'tl.fromTo("#flash",{{opacity:0}},{{opacity:0.55,duration:0.07,ease:"none",yoyo:true,repeat:1,immediateRender:false}},{t0:.2f});')
        JS.append(f'tl.fromTo("#sweep",{{x:-1400}},{{x:1400,duration:0.55,ease:"power2.inOut",immediateRender:false}},{t0:.2f});')

# ---------- captions ----------
for gi, g in enumerate(groups):
    t0 = g[0]['s'] - 0.04
    t1 = min((groups[gi + 1][0]['s'] - 0.04) if gi + 1 < len(groups) else END, g[-1]['e'] + 0.6)
    if any(t0 < h1 and t1 > h0 for h0, h1 in hide): continue
    spans = ' '.join(f'<span id="w{gi}_{k}" class="wd{" gold" if w["g"] else ""}">{w["w"]}</span>' for k, w in enumerate(g))
    clip(f'cap{gi}', t0, t1, 5, f'<div class="capline">{spans}</div>', 'cap')
    JS.append(f'tl.fromTo("#cap{gi} .capline",{{y:26,scale:0.92,opacity:0}},{{y:0,scale:1,opacity:1,duration:0.16,ease:"back.out(2.2)"}},{t0:.3f});')
    for k, w in enumerate(g):
        JS.append(f'tl.fromTo("#w{gi}_{k}",{{opacity:0.45}},{{opacity:1,duration:0.06,ease:"none"}},{w["s"]:.3f});')
        if w['g']:
            JS.append(f'tl.fromTo("#w{gi}_{k}",{{scale:1}},{{scale:1.12,duration:0.12,ease:"power2.out",yoyo:true,repeat:1}},{w["s"]:.3f});')

# ---------- graphics ----------
hits, clicks = [], []
def fade_out(id_, t1, d=0.25): JS.append(f'tl.to("#{id_}",{{opacity:0,y:-30,duration:{d},ease:"power2.in"}},{t1 - d:.2f});')
for n, g in enumerate(P.get('gfx', [])):
    ty, t0, t1, gid = g['type'], float(g['t0']), float(g['t1']), f'g{n}'
    if ty in ('hook', 'big'):
        kick = f'<div class="kicker">{g["kicker"]}</div>' if g.get('kicker') else ''
        q = f'<div class="hookq">{g["q"]}</div>' if g.get('q') else ''
        sub = f'<div class="tag">{g["sub"]}</div>' if g.get('sub') else ''
        src = f'<div class="srcpill">{g["source"]}</div>' if g.get('source') else ''
        size = ' small' if len(g['num']) > 5 else ''
        clip(gid, t0, t1, 7, f'{kick}<div class="mega{size}" id="{gid}n">{g["num"]}</div>{q}{sub}{src}', 'gfx top')
        JS.append(f'tl.fromTo("#{gid}n",{{scale:1.5,opacity:0,filter:"blur(16px)"}},{{scale:1,opacity:1,filter:"blur(0px)",duration:0.55,ease:"expo.out"}},{t0:.2f});')
        if kick: JS.append(f'tl.from("#{gid} .kicker",{{y:-30,opacity:0,duration:0.4,ease:"power3.out"}},{t0 + 0.05:.2f});')
        for sel, dt in (('.hookq', g.get('q_at', t0 + 1.2) - t0), ('.tag', 0.2), ('.srcpill', 0.6)):
            JS.append(f'tl.from("#{gid} {sel}",{{y:30,opacity:0,duration:0.4,ease:"power3.out"}},{t0 + dt:.2f});') if sel[1:] in H[-1] else None
        hits.append(t0); fade_out(gid, t1)
    elif ty == 'formula':
        clip(gid, t0, t1, 7, f'<div class="fcard"><div class="fname" style="{"font-size:56px" if len(g["name"]) > 10 else ""}">{g["name"]}</div><div class="frac"><div class="fnum">{g["top"]}</div><div class="fbar"></div><div class="fden">{g["bottom"]}</div></div><div class="fsub">{g.get("sub", "")}</div></div>', 'gfx top')
        JS += [f'tl.fromTo("#{gid} .fcard",{{y:-60,opacity:0}},{{y:0,opacity:1,duration:0.5,ease:"power3.out"}},{t0:.2f});',
               f'tl.fromTo("#{gid} .fbar",{{scaleX:0}},{{scaleX:1,duration:0.45,ease:"power2.inOut"}},{t0 + 0.25:.2f});',
               f'tl.from("#{gid} .fnum",{{y:20,opacity:0,duration:0.35}},{t0 + 0.35:.2f});',
               f'tl.from("#{gid} .fden",{{y:-20,opacity:0,duration:0.35}},{t0 + 0.55:.2f});']
        clicks.append(t0 + 0.25); fade_out(gid, t1)
    elif ty == 'chip':
        clip(gid, t0, t1, 7, f'<div class="chip">{g["text"]}</div>', 'gfx top')
        JS.append(f'tl.fromTo("#{gid} .chip",{{scale:0.6,opacity:0}},{{scale:1,opacity:1,duration:0.4,ease:"back.out(2)"}},{t0:.2f});')
        clicks.append(t0); fade_out(gid, t1, 0.2)
    elif ty == 'compare':
        rows = ''
        for r_i, r in enumerate(g['rows']):
            rows += (f'<div class="row" id="{gid}r{r_i}"><div class="lab">{r["label"]}</div><div class="track"><div class="bar{" b2" if not r.get("hl", r_i == 0) else ""}" id="{gid}b{r_i}"></div></div><div class="val" id="{gid}v{r_i}">{r["text"]}</div></div>')
        src = f'<div class="srcpill">{g["source"]}</div>' if g.get('source') else ''
        clip(gid, t0, t1, 8, f'<div class="cmp"><div class="ctitle">{g.get("title", "")}</div>{rows}{src}</div>', 'gfx top', 'z-index:8')
        JS.append(f'tl.from("#{gid} .ctitle",{{opacity:0,y:-20,duration:0.4}},{t0:.2f});')
        mx = max(r['value'] for r in g['rows'])
        for r_i, r in enumerate(g['rows']):
            at = float(r.get('at', t0 + 0.3 + r_i * 0.8))
            JS += [f'tl.from("#{gid}r{r_i}",{{opacity:0,x:-60,duration:0.4,ease:"power3.out"}},{at - 0.45:.2f});',
                   f'tl.fromTo("#{gid}b{r_i}",{{scaleX:0}},{{scaleX:{r["value"] / mx:.4f},duration:0.9,ease:"expo.out"}},{at - 0.3:.2f});',
                   f'tl.fromTo("#{gid}v{r_i}",{{scale:1.8,opacity:0}},{{scale:1,opacity:1,duration:0.45,ease:"back.out(2)"}},{at:.2f});']
            hits.append(at)
        if src: JS.append(f'tl.from("#{gid} .srcpill",{{opacity:0,duration:0.4}},{t0 + 1.3:.2f});')
        if g.get('glow_at'):
            JS.append(f'tl.fromTo("#{gid}b0",{{boxShadow:"0 0 0px rgba(255,200,90,0)"}},{{boxShadow:"0 0 46px rgba(255,200,90,0.95)",duration:0.35,yoyo:true,repeat:1}},{g["glow_at"]:.2f});')
        fade_out(gid, t1, 0.3)
    elif ty == 'save':
        clip(gid, t0, t1, 7, f'<div class="savebadge">{g.get("text", "ΣΩΣ&#39; ΤΟ")}</div>', 'gfx top', 'padding-top:1050px')
        JS.append(f'tl.fromTo("#{gid} .savebadge",{{scale:0.5,opacity:0}},{{scale:1,opacity:1,duration:0.4,ease:"back.out(2.5)"}},{t0:.2f});')
        P.setdefault('_sparkle', t0); fade_out(gid, t1, 0.25)
lp = P.get('loop')  # {"kicker":..., "num":...} -> fades back in over the last 0.55 s (seamless loop to the hook)
if lp:
    clip('loop', END - 0.55, END, 7, (f'<div class="kicker">{lp["kicker"]}</div>' if lp.get('kicker') else '') + f'<div class="mega{" small" if len(lp["num"]) > 5 else ""}">{lp["num"]}</div>', 'gfx top')
    JS.append(f'tl.fromTo("#loop",{{opacity:0}},{{opacity:1,duration:0.45}},{END - 0.55:.2f});')
JS.append(f'tl.fromTo("#prog",{{scaleX:0}},{{scaleX:1,duration:{END},ease:"none"}},0);')
for k in range(int(END * 12)):
    JS.append(f'tl.set("#grain",{{x:{(k * 137) % 200 - 100},y:{(k * 71) % 200 - 100}}},{k / 12:.3f});')

# ---------- write project ----------
for f in ('gsap.min.js', 'grain.png'): shutil.copy(os.path.join(KIT, f), os.path.join(OUT, 'assets', f))
shutil.copytree(os.path.join(KIT, 'fonts'), os.path.join(OUT, 'assets', 'fonts'), dirs_exist_ok=True)
CSS = open(os.path.join(HERE, 'style.css')).read()
html = f'''<!doctype html>
<html lang="el"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<title>Neopoly short</title><script src="assets/gsap.min.js"></script><style>{CSS}</style></head>
<body><div id="root" data-composition-id="main" data-width="1080" data-height="1920" data-duration="{END}">
<div id="bg" class="clip" data-start="0" data-duration="{END}" data-track-index="0" style="z-index:-1"></div>
{chr(10).join(H)}
<div id="fx" class="clip" data-start="0" data-duration="{END}" data-track-index="9"><div id="grade"></div><div id="vig"></div><div id="grain"></div><div id="sweep"></div><div id="flash"></div></div>
<div id="top" class="clip" data-start="0" data-duration="{END}" data-track-index="10"><div id="progwrap"><div id="prog"></div></div></div>
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{paused:true}});
{chr(10).join(JS)}
window.__timelines["main"] = tl;
</script></body></html>'''
open(os.path.join(OUT, 'index.html'), 'w').write(html)
for f in ('package.json',):
    if not os.path.exists(os.path.join(OUT, f)): open(os.path.join(OUT, f), 'w').write('{"name":"neopoly-short","private":true}')
nm = os.path.join(OUT, 'node_modules')
if not os.path.exists(nm): os.symlink(os.path.join(NODE, 'node_modules'), nm)
print(f'built {OUT}/index.html · {len(P["shots"])} shots · {len(groups)} caption groups')
HF = ['npx', '--no-install', 'hyperframes']

mode = sys.argv[2] if len(sys.argv) > 2 else ''
if mode == 'snap':
    at = ','.join(sys.argv[3:]) or '1,10,20,30'
    subprocess.run(HF + ['snapshot', '--at', at, '--no-end', '-o', os.path.join(ROOT, 'snaps')], cwd=OUT, env=ENV, check=True)
elif mode in ('render', 'mix'):   # mix = keep the rendered video.mp4, redo only the audio
    vid = os.path.join(ROOT, 'video.mp4')
    if mode == 'render':
        subprocess.run(HF + ['render', '-f', '30', '-q', 'looks', '-o', vid], cwd=OUT, env=ENV, check=True)
    # ---------- audio: voice + ducked bed + SFX, -14 LUFS ----------
    S = os.path.join(KIT, 'sfx')
    sfx = [('whoosh-short', t - 0.12, -27) for t in cuts] + [('impact-bass-1', t, -15) for t in hits] + [('click-soft', t, -17) for t in clicks]
    if '_sparkle' in P: sfx.append(('sparkle', P['_sparkle'], -20))
    sfx += [(s['f'], s['t'], s.get('db', -18)) for s in P.get('sfx', [])]
    b = P.get('bed', 'neutral')   # serious | neutral | upbeat (kit/music, Higgsfield ElevenLabs Music 9 Dec 2026) or a file path
    bed = os.path.join(KIT, 'music', b + '.mp3') if b in ('serious', 'neutral', 'upbeat') else (b if os.path.isabs(b) else os.path.join(ROOT, b))
    ins = ['-i', os.path.join(ROOT, P.get('voice', 'voice.mp3')), '-stream_loop', '-1', '-i', bed]
    fl = [f'[1:a]atrim=0:{END},volume={P.get("bed_db", -22)}dB,afade=t=in:d=0.6,afade=t=out:st={END - 1.2}:d=1.2[bed]',
          f'[0:a]apad=whole_dur={END},asplit=2[v][vk]', '[bed][vk]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=300[bedd]']
    lab = ['[v]', '[bedd]']
    for k, (f, t, db) in enumerate(sfx):
        ins += ['-i', os.path.join(S, f + '.mp3')]; ms = max(0, int(t * 1000))
        fl.append(f'[{k + 2}:a]volume={db}dB,adelay={ms}|{ms}[s{k}]'); lab.append(f'[s{k}]')
    fl.append(''.join(lab) + f'amix=inputs={len(lab)}:normalize=0,atrim=0:{END},loudnorm=I=-12.3:TP=-1.5:LRA=11[a]')
    mix = os.path.join(ROOT, 'mix.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', ';'.join(fl), '-map', '[a]', '-ar', '48000', mix], check=True)
    fin = os.path.join(ROOT, P.get('out', 'final.mp4'))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', vid, '-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-crf', '18', '-preset', 'slow',
                    '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', fin], check=True)
    up = fin.replace('.mp4', '_upload.mp4')  # <25 MB copy for the PC folder (device upload limit)
    br = max(2.5, min(6.0, 22 * 8 / END - 0.25))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', fin, '-c:v', 'libx264', '-preset', 'slow', '-b:v', f'{br:.1f}M', '-maxrate', f'{br + 0.6:.1f}M',
                    '-bufsize', '8M', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', up], check=True)
    lufs = subprocess.run(['ffmpeg', '-hide_banner', '-i', fin, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    print(fin, up, re.findall(r'I:\s+(-?[\d.]+) LUFS', lufs)[-1], 'LUFS')

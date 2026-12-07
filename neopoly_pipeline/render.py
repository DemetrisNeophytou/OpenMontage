#!/usr/bin/env python3
"""Neopoly generic shorts renderer (data-driven).
Usage: python3 render.py plan.json [test t1 t2 ...]
Reads plan.json (schema in PIPELINE.md), writes video.mp4 (silent) in the plan's folder.
Pillow frames -> ffmpeg. Images get Ken Burns; clips are pre-extracted PNG frames (clipN/f0001.png...).
"""
import json, subprocess, math, os, sys
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
INK=(30,27,24); TERRA=(214,104,74); BEIGE=(233,223,207); WHITE=(255,255,255); DARK=(20,16,12)
FD=os.environ.get('NP_FONTS', os.path.expanduser('~/np/fonts'))
B=f'{FD}/NotoSans-Bold.ttf'; XB=f'{FD}/NotoSans-ExtraBold.ttf'; IT=f'{FD}/NotoSerif-Italic.ttf'; MO=f'{FD}/NotoSansMono-Medium.ttf'
CX=513          # text centre: keeps text inside x 108..918 (right 15% free for platform buttons)
MAXW=800
_fc={}
def F(n,s):
    k=(n,s)
    if k not in _fc: _fc[k]=ImageFont.truetype(n,s)
    return _fc[k]
def ease(x): x=max(0,min(1,x)); return 1-(1-x)**3
def fit(text,font,size,maxw=MAXW):
    while size>28 and F(font,size).getlength(text)>maxw: size-=2
    return F(font,size)
def ctext(d,y,text,font,fill,shadow=True):
    x=CX-font.getlength(text)/2
    if shadow: d.text((x+3,y+3),text,font=font,fill=(0,0,0))
    d.text((x,y),text,font=font,fill=fill)
def fade(o,al):
    if al<1: o.putalpha(o.getchannel('A').point(lambda v:int(v*al)))
    return o
def span_alpha(t,t0,t1,fi=0.3,fo=0.3): return ease((t-t0)/fi)*ease((t1-t)/fo)

def build_masks():
    g=Image.new('L',(1,H),0)
    for y in range(H): g.putpixel((0,y),int(255*0.95*max(0,(y-900)/(H-900))**1.2))
    tg=Image.new('L',(1,H),0)
    for y in range(H): tg.putpixel((0,y),int(255*0.78*max(0,1-y/720)))
    return g.resize((W,H)), tg.resize((W,H))
GRAD,TOPG=build_masks()
DARKIM=Image.new('RGBA',(W,H),DARK+(255,))

_ic={}
def load(p):
    if p not in _ic:
        im=Image.open(p).convert('RGB'); s=max(W/im.width,H/im.height)
        _ic[p]=im.resize((math.ceil(im.width*s),math.ceil(im.height*s)),Image.LANCZOS)
    return _ic[p]
def kb(im,z,pan=0.0):
    cw,ch=im.width/z,im.height/z; x=(im.width-cw)/2+pan*(im.width-cw)/2; y=(im.height-ch)/2
    return im.crop((int(x),int(y),int(x+cw),int(y+ch))).resize((W,H),Image.BILINEAR)
def clipframe(d,t):
    n=int(round(t*FPS))+1; p=f'{d}/f{n:04d}.png'
    if not os.path.exists(p):
        fs=sorted(os.listdir(d)); p=f'{d}/{fs[-1]}'
    return Image.open(p).convert('RGB').resize((W,H),Image.BILINEAR)

def src_pill(d,s,y=1440):
    f=F(MO,24); w=f.getlength(s)
    d.rounded_rectangle((CX-w/2-16,y,CX+w/2+16,y+42),8,fill=(245,239,228)); d.text((CX-w/2,y+6),s,font=f,fill=(90,80,70))

_lc={}
def low(fr,a,b,al):
    k=(a,b)
    if k not in _lc:
        o=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(o)
        fa=fit(a,XB,66); ctext(d,1300,a,fa,WHITE+(255,))
        if b: fb=fit(b,XB,66); ctext(d,1300+fa.size+14,b,fb,TERRA+(255,))
        _lc[k]=o
    o=_lc[k]
    fr.alpha_composite(fade(o.copy(),al) if al<1 else o)

def wash(fr,al): fr.alpha_composite(Image.new('RGBA',(W,H),BEIGE+(int(228*al),)))

def g_bars(fr,t,c):
    al=span_alpha(t,c['t0'],c['t1']); wash(fr,al)
    o=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(o)
    ctext(d,330,c['title'],fit(c['title'],XB,46),INK,False)
    if c.get('sub'): ctext(d,392,c['sub'],fit(c['sub'],XB,40),TERRA,False)
    bars=c['bars']; n=len(bars); base=1180; maxh=560; left=108; width=810
    bw=min(170,width/(n*1.5)); gap=(width-n*bw)/max(1,n-1)
    vmax=max(abs(b['value']) for b in bars) or 1
    d.line((left,base,left+width,base),fill=INK,width=4)
    for i,b in enumerate(bars):
        x=left+i*(bw+gap); g=ease((t-b.get('at',c['t0']))/0.5)
        fy=fit(b['label'],XB,40,bw+gap-10); d.text((x+bw/2-fy.getlength(b['label'])/2,base+16),b['label'],font=fy,fill=INK)
        if g<=0: continue
        h=maxh*abs(b['value'])/vmax*g; col=TERRA if b.get('hl') else INK
        d.rectangle((x,base-h,x+bw,base),fill=col)
        lab=b.get('text',str(b['value'])); fv=fit(lab,XB,48,bw+gap-6)
        d.text((x+bw/2-fv.getlength(lab)/2,base-h-64),lab,font=fv,fill=col)
    if c.get('note') and t>=c.get('note_at',c['t0']): ctext(d,1260,c['note'],fit(c['note'],XB,40),TERRA,False)
    src_pill(d,c['source'],1340)
    fr.alpha_composite(fade(o,al))

def g_compare(fr,t,c):
    """two horizontal bars: rows=[{label,value,text,at}], second highlighted"""
    al=span_alpha(t,c['t0'],c['t1']); wash(fr,al)
    o=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(o)
    ctext(d,330,c['title'],fit(c['title'],XB,46),INK,False)
    if c.get('sub'): ctext(d,392,c['sub'],fit(c['sub'],XB,40),TERRA,False)
    rows=c['rows']; vmax=max(r['value'] for r in rows); x0=108; full=560
    for i,r in enumerate(rows):
        y=560+i*300; g=ease((t-r.get('at',c['t0']))/0.55)
        d.text((x0,y),r['label'],font=fit(r['label'],XB,44,780),fill=INK)
        if g<=0: continue
        w=full*r['value']/vmax*g; col=TERRA if r.get('hl') else INK
        d.rectangle((x0,y+70,x0+w,y+170),fill=col)
        f=fit(r['text'],XB,64,300); lab=r['text']
        if x0+w+20+f.getlength(lab)<918: d.text((x0+w+20,y+80),lab,font=f,fill=col)
        else: d.text((918-f.getlength(lab),y+180),lab,font=f,fill=col)
    if c.get('note') and t>=c.get('note_at',c['t0']): ctext(d,1170,c['note'],fit(c['note'],XB,58),TERRA,False)
    src_pill(d,c['source'],1340)
    fr.alpha_composite(fade(o,al))

def g_bignum(fr,t,c):
    """big number over darkened photo (no wash): top line, number counts up, bottom line"""
    al=span_alpha(t,c['t0'],c['t1'],0.25,0.25)
    fr.alpha_composite(Image.new('RGBA',(W,H),DARK+(int(150*al),)))
    o=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(o)
    if c.get('top'): ctext(d,520,c['top'],fit(c['top'],XB,48),WHITE)
    num=c['num']; ctext(d,600,num,fit(num,XB,190),TERRA)
    if c.get('bottom'): ctext(d,840,c['bottom'],fit(c['bottom'],XB,48),WHITE)
    if c.get('source'): src_pill(d,c['source'],960)
    fr.alpha_composite(fade(o,al))

GFX={'bars':g_bars,'compare':g_compare,'bignum':g_bignum}

_cc={}
def cover(fr,c,al):
    fr.paste(DARKIM,(0,0),TOPG)
    if 'k' in _cc: fr.alpha_composite(fade(_cc['k'].copy(),al) if al<1 else _cc['k']); return
    o=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(o)
    if c.get('part'): d.text((108,40),c['part'],font=F(XB,30),fill=TERRA)
    ctext(d,88,c['top'],fit(c['top'],XB,38),WHITE)
    ctext(d,130,c['num'],fit(c['num'],XB,210),TERRA)
    if c.get('sub'): ctext(d,395,c['sub'],fit(c['sub'],XB,42),WHITE)
    ctext(d,1400,c['concept'],fit(c['concept'],IT,64),WHITE)
    _cc['k']=o
    fr.alpha_composite(fade(o.copy(),al) if al<1 else o)

_pc={}
class R:
    def __init__(s,plan,root):
        s.p=plan; s.root=root
    def path(s,x): return x if os.path.isabs(x) else os.path.join(s.root,x)
    def frame(s,t):
        P=s.p; SH=P['shots']
        for i,sh in enumerate(SH):
            if sh['t0']<=t<sh['t1'] or (i==len(SH)-1 and t>=sh['t0']): break
        if sh.get('kind')=='clip': base=clipframe(s.path(sh['src']),sh.get('off',0)+(t-sh['t0']))
        else:
            u=(t-sh['t0'])/max(0.01,sh['t1']-sh['t0']); zin=sh.get('zoom','in')=='in'
            z=1+0.08*(u if zin else 1-u); base=kb(load(s.path(sh['src'])),z,sh.get('pan',0)*(u-0.5))
        fr=base.convert('RGBA')
        g=[c for c in P.get('gfx',[]) if c['t0']<=t<c['t1']]
        washed=any(c['type'] in('bars','compare') for c in g)
        if not washed: fr.paste(DARKIM,(0,0),GRAD)
        for c in g: GFX[c['type']](fr,t,c)
        cv=P.get('cover')
        if cv and t<cv.get('until',1.9):
            u=cv.get('until',1.9); cover(fr,cv,ease((u-t)/0.25) if t>u-0.25 else 1)
        if cv and P.get('loop_cover',True) and t>P['end']-0.6:
            cover(fr,cv,ease((t-(P['end']-0.6))/0.3))
        if not washed:
            for l in P.get('lows',[]):
                if l['t0']<=t<l['t1']: low(fr,l['a'],l.get('b',''),ease((t-l['t0'])/0.2))
            for sp in P.get('sources',[]):
                if sp['t0']<=t<sp['t1']:
                    y=1250 if any(l['t0']<=t<l['t1'] for l in P.get('lows',[])) else 1440
                    k=(sp['text'],y)
                    if k not in _pc:
                        o=Image.new('RGBA',(W,H),(0,0,0,0)); src_pill(ImageDraw.Draw(o),sp['text'],y); _pc[k]=o
                    fr.alpha_composite(_pc[k])
        return fr.convert('RGB')

def main():
    pj=sys.argv[1]; root=os.path.dirname(os.path.abspath(pj)); plan=json.load(open(pj)); r=R(plan,root)
    if len(sys.argv)>2 and sys.argv[2]=='test':
        for t in map(float,sys.argv[3:]): r.frame(t).resize((540,960)).save(os.path.join(root,f'test_{t}.jpg'),quality=80)
        return
    N=int(plan['end']*FPS); a,b=0,N; out=os.path.join(root,'video.mp4')
    if len(sys.argv)>3 and sys.argv[2]=='part':   # render.py plan.json part k n -> video_k.mp4 (concat later)
        k,n_=int(sys.argv[3]),int(sys.argv[4]); a,b=N*k//n_,N*(k+1)//n_; out=os.path.join(root,f'video_{k}.mp4')
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',out],stdin=subprocess.PIPE)
    for n in range(a,b):
        p.stdin.write(r.frame(n/FPS).tobytes())
        if n%300==0: print(n,'/',N,flush=True)
    p.stdin.close(); p.wait(); print('done',out)
if __name__=='__main__': main()

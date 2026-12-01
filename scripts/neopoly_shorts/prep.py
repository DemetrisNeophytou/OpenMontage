import json,subprocess,sys,re
sys.path.insert(0,'/tmp/sh'); from clips import *
def srt(f):
    out=[]
    for b in open(f,encoding='utf-8').read().strip().split('\n\n'):
        l=b.split('\n'); a,b2=l[1].split(' --> ')
        t=lambda s:int(s[:2])*3600+int(s[3:5])*60+float(s[6:].replace(',','.'))
        out.append([t(a),t(b2),' '.join(l[2:])])
    return out
S={v:srt(f'/mnt/project-files/neopoly_video{v}/video{v}_el.srt') for v in (2,3)}
def idx(v,t):
    c=[i for i,x in enumerate(S[v]) if abs(x[0]-t)<0.02]; assert c,(v,t); return c[0]
WORDRE=re.compile(r'\S+')
for c in CLIPS:
    v=c['v']; cues=S[v]; parts=[]; words=[]; off=0.0
    for seg in c['segs']:
        i=idx(v,seg[0]); j=idx(v,seg[1])
        tin=max(0,cues[i][0]-0.10)
        tout=seg[2] if len(seg)>2 else min(cues[j][1]+0.22, cues[j+1][0]-0.04 if j+1<len(cues) else 1e9)
        parts.append((tin,tout))
        for k in range(i,j+1):
            st,en,tx=cues[k]; en=min(en,tout)
            if len(seg)>2 and k==j: # truncated cue: keep only up to sentence end
                tx=tx.rsplit('.',1)[0]+'.' if '.' in tx else tx
            ws=WORDRE.findall(tx); L=sum(len(w)+1 for w in ws); acc=0
            for w in ws:
                a=st+(en-st)*acc/L; acc+=len(w)+1; b=st+(en-st)*acc/L
                words.append(dict(t=w,s=round(a-tin+off,3),e=round(b-tin+off,3)))
        off+=tout-tin
    c['parts']=parts; c['dur']=round(off,3); c['words']=words
    # cut + concat with tiny audio fades, crop away burned subs (keep top 924px)
    inputs=[];fc=[]
    for n,(a,b) in enumerate(parts):
        inputs+=['-ss',f'{a:.3f}','-t',f'{b-a:.3f}','-i',f'/mnt/project-files/neopoly_video{v}/video{v}_full.mp4']
        d=b-a
        fc.append(f'[{n}:v]crop=1920:924:0:0,setpts=PTS-STARTPTS[v{n}];[{n}:a]asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={d-0.06:.3f}:d=0.06[a{n}]')
    k=len(parts)
    fc.append(''.join(f'[v{n}][a{n}]' for n in range(k))+f'concat=n={k}:v=1:a=1[vv][aa];[aa]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[ao]')
    out=f'/home/user/openmontage/remotion-composer/public/neopoly/{c["id"]}.mp4'
    subprocess.run(['ffmpeg','-v','error','-y',*inputs,'-filter_complex',';'.join(fc),'-map','[vv]','-map','[ao]','-c:v','libx264','-crf','16','-preset','fast','-r','30','-c:a','aac','-b:a','192k',out],check=True)
    print(c['id'],c['dur'],len(words))
json.dump(CLIPS,open('/tmp/sh/clips.json','w'),ensure_ascii=False,indent=1)

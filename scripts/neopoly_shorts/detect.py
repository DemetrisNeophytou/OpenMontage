import json,subprocess,numpy as np
C=json.load(open('clips.json'))
for c in C:
    f=f"/home/user/openmontage/remotion-composer/public/neopoly/{c['id']}.mp4"
    raw=subprocess.run(['ffmpeg','-v','error','-i',f,'-vf','fps=4,scale=192:92','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
    a=np.frombuffer(raw,np.uint8).reshape(-1,92,192,3).astype(int)
    bg=np.array([240,232,214])
    frac=(np.abs(a-bg).sum(-1)<40).mean((1,2))
    flags=frac>0.72
    # ranges
    rngs=[];st=None
    for i,fl in enumerate(list(flags)+[False]):
        if fl and st is None: st=i
        if not fl and st is not None:
            if i-st>=4: rngs.append([round(st/4,2),round(i/4,2)])
            st=None
    c['wide']=rngs
    print(c['id'],rngs, np.round(frac[::8],2).tolist())
json.dump(C,open('clips.json','w'),ensure_ascii=False,indent=1)

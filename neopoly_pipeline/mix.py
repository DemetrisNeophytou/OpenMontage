#!/usr/bin/env python3
"""Mix voice + music bed + SFX from plan.json, then mux with video.mp4 -> final.mp4.
Voice is NEVER time-stretched or pause-cut. Bed -24 dB (~20 dB under voice). Loudness -14 LUFS, TP -1.5.
Usage: python3 mix.py plan.json
plan: "voice":"voice.mp3", "bed":"bed", "sfx":[{"f":"pop","t":18.9,"db":-10}], "end":52.0
SFX files: $NP_SFX/<name>.mp3 (default ~/np/sfx)."""
import json,subprocess,os,sys
pj=sys.argv[1]; root=os.path.dirname(os.path.abspath(pj)); P=json.load(open(pj))
SFX=os.environ.get('NP_SFX',os.path.expanduser('~/np/sfx')); end=P['end']
ins=['-i',os.path.join(root,P.get('voice','voice.mp3')),'-stream_loop','-1','-i',f"{SFX}/{P.get('bed','bed')}.mp3"]
fl=[f"[1:a]atrim=0:{end},volume={P.get('bed_db',-24)}dB,afade=t=in:d=1,afade=t=out:st={end-1.5}:d=1.5[bed]"]
labels=['[0:a]','[bed]']
for i,s in enumerate(P.get('sfx',[])):
    ins+=['-i',f"{SFX}/{s['f']}.mp3"]; ms=int(s['t']*1000)
    fl.append(f"[{i+2}:a]volume={s.get('db',-12)}dB,adelay={ms}|{ms}[s{i}]"); labels.append(f'[s{i}]')
fl.append(''.join(labels)+f"amix=inputs={len(labels)}:normalize=0,atrim=0:{end},loudnorm=I=-14:TP=-1.5:LRA=11[a]")
mix=os.path.join(root,'mix.wav')
subprocess.run(['ffmpeg','-v','error','-y',*ins,'-filter_complex',';'.join(fl),'-map','[a]','-ar','48000','-c:a','pcm_s16le',mix],check=True,stdin=subprocess.DEVNULL)
out=os.path.join(root,P.get('out','final.mp4'))
subprocess.run(['ffmpeg','-v','error','-y','-i',os.path.join(root,'video.mp4'),'-i',mix,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',out],check=True,stdin=subprocess.DEVNULL)
print(out)

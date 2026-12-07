#!/usr/bin/env python3
"""Word timings + cut plan from the voice.
Usage: python3 timings.py voice.mp3 [min=2.0] [max=3.2]
Writes words.json and cuts.txt (one line per shot: t0 t1 | narration words in that window).
Cuts fall on word gaps, preferring punctuation/pauses, so every image matches the exact phrase heard.
Check words.json against the script: whisper sometimes drops the first sentence; patch by hand."""
import json,sys
from faster_whisper import WhisperModel
a=sys.argv[1]; mn=float(sys.argv[2]) if len(sys.argv)>2 else 2.0; mx=float(sys.argv[3]) if len(sys.argv)>3 else 3.2
m=WhisperModel('small',device='cpu',compute_type='int8')
segs,info=m.transcribe(a,language='el',word_timestamps=True,vad_filter=False)
W=[{'w':w.word.strip(),'s':round(w.start,2),'e':round(w.end,2)} for s in segs for w in s.words]
json.dump({'duration':info.duration,'words':W},open('words.json','w'),ensure_ascii=False,indent=0)
cuts=[]; t0=0.0; cur=[]
for i,w in enumerate(W):
    cur.append(w['w']); dur=w['e']-t0
    gap=(W[i+1]['s']-w['e']) if i+1<len(W) else 9
    punct=w['w'][-1:] in '.,;:!?»'
    if i+1==len(W) or dur>=mx or (dur>=mn and (punct or gap>0.25)):
        t1=round((w['e']+W[i+1]['s'])/2,2) if i+1<len(W) else round(info.duration,2)
        cuts.append((round(t0,2),t1,' '.join(cur))); t0=t1; cur=[]
with open('cuts.txt','w') as f:
    for c in cuts: f.write(f'{c[0]:6.2f} {c[1]:6.2f} | {c[2]}\n')
print(open('cuts.txt').read()); print('duration',round(info.duration,2),'words',len(W),'wpm',round(len(W)/info.duration*60))

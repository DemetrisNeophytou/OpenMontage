#!/usr/bin/env python3
"""Exact word timings for a Greek voice-over whose script we already know.
Usage: python3 words.py voice.mp3 script.txt out_words.json
- ASR: sherpa-onnx omnilingual CTC (Meta, Apache-2.0) -> per-character timestamps (works offline, no HuggingFace).
  Model: github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/
         sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12.tar.bz2  (set NP_ASR to its folder)
- The KNOWN script is aligned to the recognised characters (difflib on accent-free letters), so spelling
  errors of the ASR never reach the captions. Output: [{"w": word_as_in_script, "s": start, "e": end}].
"""
import sys, os, json, subprocess, unicodedata, difflib, re
import numpy as np, soundfile as sf, sherpa_onnx

voice, script_f, out = sys.argv[1:4]
M = os.environ.get('NP_ASR', os.path.expanduser('~/asr/sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12'))
wav = out + '.16k.wav'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', voice, '-ar', '16000', '-ac', '1', wav], check=True)
a, sr = sf.read(wav, dtype='float32'); os.remove(wav)

# chunk at silences (<= 18 s per chunk)
sil = subprocess.run(['ffmpeg', '-hide_banner', '-i', voice, '-af', 'silencedetect=noise=-38dB:d=0.18', '-f', 'null', '-'],
                     capture_output=True, text=True).stderr
mids = [(float(s) + float(e)) / 2 for s, e in re.findall(r'silence_start: ([\d.]+).*?silence_end: ([\d.]+)', sil, re.S)]
dur = len(a) / sr; bounds = [0.0]
for m in mids:
    if m - bounds[-1] > 12: bounds.append(m)
bounds.append(dur)

rec = sherpa_onnx.OfflineRecognizer.from_omnilingual_asr_ctc(model=f'{M}/model.int8.onnx', tokens=f'{M}/tokens.txt', num_threads=4)
chars = []  # (letter, time)
for b0, b1 in zip(bounds, bounds[1:]):
    s = rec.create_stream(); s.accept_waveform(sr, a[int(b0 * sr):int(b1 * sr)]); rec.decode_stream(s)
    for tok, t in zip(s.result.tokens, s.result.timestamps):
        for ch in tok:
            chars.append((ch, b0 + t))

def norm(c):
    c = unicodedata.normalize('NFD', c.lower())
    c = ''.join(x for x in c if unicodedata.category(x) != 'Mn')
    return {'ς': 'σ', 'η': 'ι', 'υ': 'ι', 'ω': 'ο'}.get(c, c)  # rough phonetic folding: Greek vowels that sound alike

rec_letters = [(norm(c), t) for c, t in chars if norm(c).isalnum()]
text = open(script_f, encoding='utf-8').read()
text = re.sub(r'\[[^\]]*\]', ' ', text)
words = text.split()
scr = []  # (letter, word_index)
for wi, w in enumerate(words):
    for c in w:
        n = norm(c)
        if n.isalnum(): scr.append((n, wi))
sm = difflib.SequenceMatcher(None, [x for x, _ in scr], [x for x, _ in rec_letters], autojunk=False)
t_of = [None] * len(scr)
for blk in sm.get_matching_blocks():
    for k in range(blk.size):
        t_of[blk.a + k] = rec_letters[blk.b + k][1]
# first/last matched letter time per word
ws = [None] * len(words); we = [None] * len(words)
for (c, wi), t in zip(scr, t_of):
    if t is None: continue
    if ws[wi] is None: ws[wi] = t
    we[wi] = t
# drop suspicious matches (non-monotonic, or a word stretched far beyond normal speech), then interpolate
L = [max(1, sum(1 for c in w if norm(c).isalnum())) for w in words]
for i in range(len(words)):
    if ws[i] is not None and (we[i] - ws[i]) / L[i] > 0.14 and L[i] > 2:
        ws[i] = we[i] = None
for i in range(1, len(words)):
    if ws[i] is not None and ws[i-1] is not None and ws[i] <= ws[i-1] + 0.03:
        ws[i] = ws[i-1] = we[i] = we[i-1] = None
# fill gaps: spread unknown words over the gap in proportion to their letter count
i = 0
while i < len(words):
    if ws[i] is not None: i += 1; continue
    j = i
    while j < len(words) and ws[j] is None: j += 1
    t0 = (we[i-1] + 0.05) if i > 0 else 0.0
    t1 = (ws[j] - 0.05) if j < len(words) else dur
    tot = sum(L[i:j]); t = t0
    for k in range(i, j):
        d = (t1 - t0) * L[k] / tot; ws[k] = t + 0.02; we[k] = t + d - 0.05; t += d
    i = j
res = []
for i, w in enumerate(words):
    s = max(0.0, ws[i] - 0.04)
    e = we[i] + 0.12
    if i + 1 < len(words): e = min(e, ws[i + 1] - 0.02)
    res.append({'w': w, 's': round(s, 3), 'e': round(max(e, s + 0.08), 3)})
json.dump(res, open(out, 'w'), ensure_ascii=False, indent=0)
matched = sum(1 for t in t_of if t is not None) / max(1, len(scr))
print(f'words {len(res)} · letters matched {matched:.0%} · duration {dur:.2f}s')

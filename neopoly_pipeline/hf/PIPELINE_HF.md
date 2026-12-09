# Neopoly premium editor (HyperFrames) · αντικαθιστά το render.py/mix.py (9 Δεκ 2026)
Ροή ανά short: voice.mp3 + script.txt (το κείμενο του VO, χωρίς [tags]) → words.py → plan.json → build.py snap (έλεγχος καρέ) → build.py render.

## Setup (μία φορά ανά sandbox, ~1 λεπτό + 290 MB μοντέλο)
mkdir -p ~/np_hf/node && cd ~/np_hf/node && npm init -y && npm i hyperframes@0.10.27 gsap@3.14.2   # node >= 22.19, ffmpeg, Chrome (doctor: npx hyperframes doctor)
cp /mnt/project-files/neopoly_pipeline/hf/{build.py,words.py,style.css} ~/np_hf/
kit: ~/np_hf/kit/{music/{serious,neutral,upbeat}.mp3 (από hf/music/), gsap.min.js (node_modules/gsap/dist), grain.png, fonts/InterDisplay-{Black,ExtraBold,Bold,SemiBold}.otf + Inter-SemiBold.otf, sfx/*.mp3 (openmontage .agents/skills/hyperframes-media/assets/sfx), bed_default.wav}
pip install sherpa-onnx soundfile; ASR model (Apache-2.0, GitHub, όχι HuggingFace):
curl -L https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12.tar.bz2 | tar xj -C ~/asr
Telemetry off: build.py βάζει HYPERFRAMES_NO_TELEMETRY=1.

## Εντολές
python3 ~/np_hf/words.py X/voice.mp3 X/script.txt X/words.json      # ~7s, τυπώνει % ταιριάσματος (>85% ok)
python3 ~/np_hf/build.py X/plan.json snap 1 8 20 30 40               # PNG σε X/snaps/ → κοίτα τα πριν το render
python3 ~/np_hf/build.py X/plan.json mix   # ξαναφτιάχνει μόνο τον ήχο πάνω στο υπάρχον video.mp4
python3 ~/np_hf/build.py X/plan.json render                          # ~6 λεπτά/40s σε 4 CPU → X/final.mp4 (-14 LUFS) + X/final_upload.mp4 (<25 MB για το PC)

## plan.json (παράδειγμα: example_plan_markup.json)
end (s, = διάρκεια φωνής +0.05) · voice · words
caption_map: [["δώδεκα κόμμα πέντε τοις εκατό","12,5%"], ...]  (προφορικά νούμερα → ψηφία στους υπότιτλους· βάλε τα μεγαλύτερα πρώτα)
gold: λέξεις-κλειδιά σε χρυσό (όρος, αγγλικός όρος, νούμερα μπαίνουν αυτόματα χρυσά)
hide: [[t0,t1]] χωρίς υπότιτλους όσο ένα μεγάλο γραφικό λέει το ίδιο
shots: [{t0,t1,src:"img.png"|"clip.mp4",move:in|out|left|right|up|down, off}] (0.15s cross-dissolve, χρυσό πέρασμα φωτός σε κάθε cut)
gfx types: hook{kicker,num,q,q_at} · big{kicker,num,sub,source} · formula{name,top,bottom,sub} · chip{text} ·
           compare{title,source,glow_at,rows:[{label,value,text,at,hl}]} · save{text}
loop: {kicker,num} → ξαναεμφανίζεται τα τελευταία 0.55s (loop στο hook)
SFX αυτόματα: whoosh σε cuts, impact σε hook/big/κάθε τιμή compare, click σε formula/chip, sparkle στο save. Extra: sfx:[{f,t,db}]. bed: "serious" | "neutral" (default) | "upbeat" (kit/music, 3 instrumental 120s loops, ElevenLabs Music μέσω Higgsfield 9 Δεκ, 11,5 cr, normalised -16 LUFS; αντίγραφο στο hf/music/) ή path. bed_db -22 (~20 dB κάτω από τη φωνή), ducking αυτόματο.
serious = ρίσκο/απάτες/κρίσεις, neutral = ορισμοί/συγκρίσεις, upbeat = ανατοκισμός/θετικά.
Layout: όλα στο κέντρο 810px (x 108–918), πάνω γραφικά από y 250, υπότιτλοι y 1270–1570, κάτω 20% και δεξί 15% ελεύθερα.

## Κανόνες (Herk playbook, προσαρμοσμένοι)
Κάθε πλάνο κινείται · υπότιτλοι 1–3 λέξεις, ανάβουν στη λέξη · νούμερα μόνο σε κώδικα, ποτέ από το image model · πηγή σε pill όποτε λέγεται νούμερο ·
ήχοι μόνο σε στιγμές που μετράνε, μαλακοί · μηδέν μαύρα καρέ/intro · loop στο τέλος. Πριν το render: snap και έλεγχος ότι τίποτα δεν κόβεται/επικαλύπτεται.
Gotchas: d2ol7oe51mr4n9.cloudfront.net (τελικά mp4 του Higgsfield) blocked· τα raw generations (d8j0ntlcm91z4) περνάνε. device_commit_files ≤25 MB/αρχείο.

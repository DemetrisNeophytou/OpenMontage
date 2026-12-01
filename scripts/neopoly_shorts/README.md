# Neopoly vertical shorts (clip-factory, Remotion)

1. `clips.py`: clip list (SRT cue start times per segment, hook text, source line).
2. `prep.py`: cuts segments from the full video, crops the burned-subtitle band (top 924 px kept),
   loudnorm -14 LUFS, writes `remotion-composer/public/neopoly/<id>.mp4` and word timings (from the .srt).
3. `detect.py`: marks chart frames (flat cream background) to show fit-to-width instead of the tight crop.
4. Build props JSON per clip, then `render.sh` renders the `NeopolyShort` composition (1080x1920, 10 Mbps).

Assets expected in `remotion-composer/public/neopoly/`: Inter-*.otf, neopoly_logo.png, whoosh-short.mp3.

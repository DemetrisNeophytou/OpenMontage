cd /home/user/openmontage/remotion-composer
B=/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell
mkdir -p /tmp/sh/out
for p in /tmp/sh/props/*.json; do id=$(basename $p .json)
  [ -f /tmp/sh/out/$id.mp4 ] && continue
  npx remotion render src/index.tsx NeopolyShort /tmp/sh/out/$id.tmp.mp4 --props=$p --browser-executable=$B --concurrency=4 --video-bitrate=10M --audio-bitrate=192k --log=error && mv /tmp/sh/out/$id.tmp.mp4 /tmp/sh/out/$id.mp4
  echo "$(date +%T) $id done"
done
echo ALLDONE

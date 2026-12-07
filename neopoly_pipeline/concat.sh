#!/bin/bash
# concat.sh DIR N : joins DIR/video_0..N-1.mp4 -> DIR/video.mp4
d=$1; n=$2; : > $d/parts.txt; for ((i=0;i<n;i++)); do echo "file 'video_$i.mp4'" >> $d/parts.txt; done
ffmpeg -v error -y -f concat -safe 0 -i $d/parts.txt -c copy $d/video.mp4 </dev/null && echo joined $d

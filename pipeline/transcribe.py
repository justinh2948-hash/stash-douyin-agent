#!/usr/bin/env python3
"""视频转写：ffmpeg 抽音频 + faster-whisper small（中文）。
用法: transcribe.py <video.mp4>  -> 同目录生成 transcript.txt 并打印
注意：av 19.x 与 faster-whisper decode_audio 不兼容，所以用 wave+numpy 喂音频。
"""
import os, subprocess, sys, wave
import numpy as np
from faster_whisper import WhisperModel

def main():
    video = os.path.abspath(sys.argv[1])
    d = os.path.dirname(video)
    wav = os.path.join(d, "audio.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vn", "-ac", "1",
                    "-ar", "16000", wav], check=True)
    w = wave.open(wav)
    audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
    m = WhisperModel("small", device="cpu", compute_type="int8", download_root=root)
    segs, _ = m.transcribe(audio, language="zh", beam_size=1, vad_filter=True)
    text = "\n".join(s.text.strip() for s in segs)
    open(os.path.join(d, "transcript.txt"), "w", encoding="utf-8").write(text)
    print(text)

if __name__ == "__main__":
    main()

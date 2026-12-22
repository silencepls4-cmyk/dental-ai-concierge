#!/usr/bin/env python3
"""Motion + emotion kahani reel: scene badlega, camera chalega,
awaaz emotion ke hisaab se dheere tez hogi, stock clip mile to real motion."""
import argparse, asyncio, json, os, subprocess, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SCENES = [
  {"image": "assets/scenes/scene1-raat-phone.jpg",
   "stock": "woman using phone night bed", "emotion": "intezaar",
   "line": "Raat ke das baje the. Priya ne salon ka rate pucha. Jawab ka intezaar karti rahi.",
   "rate": "-8%", "pitch": "-4Hz", "move": "right",
   "caption": "Raat 10 baje rate pucha.\nJawab ka intezaar..."},
  {"image": "assets/scenes/scene2-subah-pareshan.jpg",
   "stock": "sad woman salon phone empty chair", "emotion": "pareshani",
   "line": "Subah jawab gaya. Par tab tak Priya dusre salon chali gayi thi. Kursi khali reh gayi.",
   "rate": "-12%", "pitch": "-8Hz", "move": "left",
   "caption": "Jawab late gaya.\nCustomer chali gayi. Kursi khali."},
  {"image": "assets/scenes/scene3-website-booking.jpg",
   "stock": "woman booking appointment smartphone", "emotion": "ummeed",
   "line": "Phir website bani. Rate saaf, offer saaf, booking ek dabane par. Raat ko bhi jawab ready.",
   "rate": "+2%", "pitch": "+3Hz", "move": "zoom",
   "caption": "Rate saaf. Offer saaf.\nBooking ek dabane par."},
  {"image": "assets/scenes/scene4-khush-customer.jpg",
   "stock": "happy woman hair salon haircut", "emotion": "khushi",
   "line": "Ab Priya yahi aati hai. Muskura kar. Apni dukaan ke naam wala demo chahiye to DEMO likho.",
   "rate": "+5%", "pitch": "+6Hz", "move": "right",
   "caption": "Ab customer muskura kar aati hai.\nDemo chahiye to DEMO likho."},
]

def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True)

def duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)], text=True)
    return float(out.strip())

async def voice_line(text, rate, pitch, out):
    import edge_tts
    await edge_tts.Communicate(text, "hi-IN-SwaraNeural",
                               rate=rate, pitch=pitch).save(str(out))

def download(url, out, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "apex-reel"})
    with urllib.request.urlopen(req, timeout=60) as r, open(out, "wb") as f:
        f.write(r.read())
    return out.exists() and out.stat().st_size > 50000

def stock_clip(query, out):
    pix = os.getenv("PIXABAY_API_KEY", "")
    if pix:
        try:
            url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
                {"key": pix, "q": query, "per_page": 5, "video_type": "film"})
            data = json.loads(urllib.request.urlopen(url, timeout=30).read())
            for hit in data.get("hits", []):
                for size in ("medium", "small", "large", "tiny"):
                    link = hit.get("videos", {}).get(size, {}).get("url")
                    if link and download(link, out):
                        return True
        except Exception as e:
            print("Pixabay nahi chala:", e)
    pex = os.getenv("PEXELS_API_KEY", "")
    if pex:
        try:
            url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
                {"query": query, "per_page": 5, "orientation": "portrait"})
            req = urllib.request.Request(url, headers={"Authorization": pex})
            data = json.loads(urllib.request.urlopen(req, timeout=30).read())
            for video in data.get("videos", []):
                files = sorted(video.get("video_files", []),
                               key=lambda f: abs((f.get("width") or 0) - 720))
                for f in files:
                    if f.get("link") and download(f["link"], out):
                        return True
        except Exception as e:
            print("Pexels nahi chala:", e)
    return False

def codec_args():
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                         capture_output=True, text=True).stdout
    if "libx264" in enc:
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"]
    return ["-c:v", "mpeg4", "-q:v", "5"]

def segment(scene, seconds, caption_file, out, work, index):
    clip = work / f"stock{index}.mp4"
    use_stock = stock_clip(scene["stock"], clip)
    screen = ROOT / "assets" / "screen.mp4"
    if index == 2 and screen.exists() and screen.stat().st_size > 10000:
        clip, use_stock = screen, True
    img = ROOT / scene["image"]
    frames = max(1, int(seconds * 30))
    if scene["move"] == "right":
        pan = f"x='(in_w-out_w)*n/{frames}'"
    elif scene["move"] == "left":
        pan = f"x='(in_w-out_w)*(1-n/{frames})'"
    else:
        pan = "x='(in_w-out_w)/2'"
    if use_stock:
        inputs = ["-stream_loop", "-1", "-i", str(clip), "-loop", "1", "-i", str(img)]
        fg = ("[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
              "boxblur=28:2,eq=brightness=-0.16[bg];"
              "[0:v]scale=1080:1180:force_original_aspect_ratio=increase,crop=1080:1180,"
              f"fps=30,trim=duration={seconds:.2f},setpts=PTS-STARTPTS[main];"
              "[bg][main]overlay=0:300[v1];")
    else:
        inputs = ["-loop", "1", "-framerate", "30", "-i", str(img)]
        fg = ("[0:v]split=2[a][b];"
              "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
              "boxblur=28:2,eq=brightness=-0.16[bg];"
              "[b]scale=1500:667:force_original_aspect_ratio=increase,"
              f"crop=1080:620:{pan}:y='(in_h-out_h)/2',fps=30[main];"
              "[bg][main]overlay=0:430[v1];")
    fg += ("[v1]drawbox=x=0:y=0:w=1080:h=250:color=black@0.34:t=fill,"
           f"drawtext=fontfile={FONT}:text='Roz Ek Dukaan':fontcolor=white:"
           "fontsize=58:x=(w-text_w)/2:y=70,"
           f"drawtext=fontfile={FONT}:text='{scene['emotion']}':fontcolor=#FFD166:"
           "fontsize=40:x=(w-text_w)/2:y=150,"
           "drawbox=x=0:y=1450:w=1080:h=330:color=black@0.48:t=fill,"
           f"drawtext=fontfile={FONT}:textfile={caption_file}:fontcolor=white:"
           "fontsize=52:line_spacing=14:x=(w-text_w)/2:y=1510,"
           f"fade=t=in:st=0:d=0.45,fade=t=out:st={max(0, seconds-0.45):.2f}:d=0.45[vout]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", fg, "-map", "[vout]",
         "-t", f"{seconds:.2f}", "-r", "30", *codec_args(),
         "-pix_fmt", "yuv420p", "-an", str(out)])
    return use_stock

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--business", default="Glow Studio")
    ap.add_argument("--city", default="Indore")
    ap.add_argument("--out", default=str(ROOT / "output" / "motion-reel.mp4"))
    ap.add_argument("--silent-test", action="store_true")
    args = ap.parse_args()
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    work = out.parent / "work"; work.mkdir(exist_ok=True)
    seg_files, voice_files, total = [], [], 0.0
    for i, scene in enumerate(SCENES):
        line = scene["line"]
        if i == 3 and args.business:
            line = line.replace("Apni dukaan", args.business)
        vfile = work / f"voice{i}.mp3"
        if args.silent_test:
            run(["ffmpeg", "-y", "-f", "lavfi", "-i",
                 "anullsrc=channel_layout=stereo:sample_rate=44100",
                 "-t", "6", str(vfile)])
        else:
            asyncio.run(voice_line(line, scene["rate"], scene["pitch"], vfile))
        seconds = duration(vfile) + 0.55
        total += seconds
        cap = work / f"caption{i}.txt"
        cap.write_text(scene["caption"], encoding="utf-8")
        seg = work / f"seg{i}.mp4"
        used = segment(scene, seconds, cap, seg, work, i)
        print(f"scene {i+1} {scene['emotion']} {seconds:.1f}s stock={used}")
        seg_files.append(seg); voice_files.append(vfile)
    inputs, filt = [], ""
    for i, v in enumerate(voice_files):
        inputs += ["-i", str(v)]
        filt += f"[{i}:a]aresample=44100,apad=pad_dur=0.55[a{i}];"
    filt += "".join(f"[a{i}]" for i in range(len(voice_files)))
    filt += f"concat=n={len(voice_files)}:v=0:a=1[voice]"
    music = ROOT / "assets" / "music.mp3"
    if music.exists() and music.stat().st_size > 10000:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        filt += (f";[{len(voice_files)}:a]volume=0.08,atrim=duration={total:.2f}[music];"
                 "[voice][music]amix=inputs=2:duration=first[aout]")
        amap = "[aout]"
    else:
        amap = "[voice]"
    voice_full = work / "voice-full.m4a"
    run(["ffmpeg", "-y", *inputs, "-filter_complex", filt, "-map", amap,
         "-c:a", "aac", "-b:a", "160k", str(voice_full)])
    concat_list = work / "segments.txt"
    concat_list.write_text("".join(f"file '{p.resolve()}'\n" for p in seg_files),
                           encoding="utf-8")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
         "-i", str(voice_full), "-map", "0:v", "-map", "1:a",
         "-t", f"{total:.2f}", "-c:v", "copy", "-c:a", "aac",
         "-movflags", "+faststart", str(out)])
    (out.parent / "caption.txt").write_text(
        f"Roz Ek Dukaan: {args.business}, {args.city}\n"
        "Raat ko rate pucha, jawab late gaya, customer chali gayi. "
        "Phir website bani aur booking asaan ho gayi.\n"
        "Meera AI character hai, website real hai. "
        "Apni dukaan ke naam wala demo chahiye to DEMO likho.\n\n"
        "Pinned comment: Tumhari dukaan me bhi aisa hota hai? "
        "Naam aur sheher likho, demo bana kar bhejti hu.", encoding="utf-8")
    print(f"READY {out} total={total:.1f}s")

if __name__ == "__main__":
    main()

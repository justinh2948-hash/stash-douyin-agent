#!/usr/bin/env python3
"""抖音链接抓取：基于 gdSHAY/douyin-wm-downloader 的 douyin_parser 解析逻辑，
网络层改用 curl（本机 python requests 过不了出口代理，curl 可以）。
用法: scrape.py <分享文案或链接> [--save-video] [--out DIR]
输出 JSON 到 stdout，并把元数据/封面/图集/(可选)视频存到 out 目录。
"""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "douyin-wm-downloader"))
from douyin_parser import extract_first_url, pick_item, normalize, ROUTER_DATA_PATTERN, ID_PATTERN, HEADERS

UA = HEADERS["User-Agent"]

def curl(url, binary=False, follow=True, timeout=60):
    cmd = ["curl", "-s", "--max-time", str(timeout), "-A", UA,
           "-H", "Accept-Language: zh-CN,zh;q=0.9",
           "-H", "Referer: https://www.douyin.com/"]
    if follow:
        cmd.append("-L")
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl 失败 {url}: {r.stderr.decode(errors='ignore')[:200]}")
    return r.stdout if binary else r.stdout.decode("utf-8", "ignore")

def final_url(url):
    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{url_effective}",
                        "--max-time", "60", "-L", "-A", UA, url],
                       capture_output=True, text=True)
    return r.stdout.strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--save-video", action="store_true")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads"))
    a = ap.parse_args()

    url = extract_first_url(a.text)
    if not url:
        print(json.dumps({"ok": False, "error": "没找到链接"}, ensure_ascii=False)); return 1
    eff = final_url(url)
    m = ID_PATTERN.search(eff) or ID_PATTERN.search(url)
    if not m:
        print(json.dumps({"ok": False, "error": f"没解析出作品ID: {eff}"}, ensure_ascii=False)); return 1
    aweme_id = m.group(1)
    kind = "slides" if "/note/" in eff or "/slides/" in eff else "video"
    html = curl(f"https://www.iesdouyin.com/share/{kind}/{aweme_id}/")
    mm = ROUTER_DATA_PATTERN.search(html)
    if not mm:
        # 换另一种形态再试
        other = "video" if kind == "slides" else "slides"
        html = curl(f"https://www.iesdouyin.com/share/{other}/{aweme_id}/")
        mm = ROUTER_DATA_PATTERN.search(html)
    if not mm:
        print(json.dumps({"ok": False, "error": "分享页没有作品数据（可能被风控或作品不可见）"}, ensure_ascii=False)); return 1
    item = pick_item(json.loads(mm.group(1)))
    if not item:
        print(json.dumps({"ok": False, "error": "作品数据为空"}, ensure_ascii=False)); return 1
    info = normalize(item, aweme_id)
    info["source_url"] = url
    info["ok"] = True

    outdir = os.path.join(a.out, aweme_id)
    os.makedirs(outdir, exist_ok=True)
    saved = {}
    # 封面
    cover = info.get("cover") or info.get("cover_url")
    if isinstance(cover, dict):
        cover = (cover.get("url_list") or [None])[0]
    if cover:
        try:
            data = curl(cover, binary=True, timeout=20)
            if len(data) > 1000:
                p = os.path.join(outdir, "cover.jpg"); open(p, "wb").write(data); saved["cover"] = p
        except Exception as e:
            saved["cover_error"] = str(e)[:200]
    # 图集
    images = info.get("images") or []
    img_paths = []
    for i, im in enumerate(images):
        u = im.get("url") if isinstance(im, dict) else im
        if not u:
            continue
        try:
            data = curl(u, binary=True, timeout=30)
        except Exception:
            continue
        if len(data) > 1000:
            p = os.path.join(outdir, f"img_{i:02d}.jpg"); open(p, "wb").write(data); img_paths.append(p)
    if img_paths:
        saved["images"] = img_paths
    # 视频（总是下载到临时文件供转写；--save-video 时保留，否则转写后由调用方删除）
    vurl = info.get("video_url") or info.get("play_url") or info.get("download_url")
    if isinstance(vurl, dict):
        vurl = (vurl.get("url_list") or [None])[0]
    if not vurl:
        for q in info.get("qualities") or []:
            vurl = q.get("url") or q.get("play_url")
            if vurl:
                break
    if vurl:
        data = curl(vurl, binary=True)
        if len(data) > 10000:
            p = os.path.join(outdir, "video.mp4"); open(p, "wb").write(data)
            saved["video"] = p; saved["video_bytes"] = len(data)
    info["saved"] = saved
    info["save_video"] = a.save_video
    with open(os.path.join(outdir, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    sys.exit(main())

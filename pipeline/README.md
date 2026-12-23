# 管线代码（原版，照抄可用）

这是 Stash 抓取管线的原始代码，与作者机器上运行的版本一致。配合仓库根目录的复刻指南使用。

## 文件

- `scrape.py` — 抓取抖音链接/分享文案：解析分享页 SSR 数据，输出 JSON 元数据（aweme_id/type/title/desc/cover/duration/author/stats/video_urls/images），`--save-video` 下载无水印原视频与封面到 `downloads/<aweme_id>/`。网络走 curl。依赖 GitHub 项目 gdSHAY/douyin-wm-downloader 的 `douyin_parser` 模块（克隆后放在同目录或 PYTHONPATH 里）。
- `transcribe.py` — ffmpeg 抽音频 + faster-whisper small 中文转写（CPU int8，模型放 `models/`）。音频以 numpy 数组喂入，绕开 av 新版兼容问题。
- `douyin-favorites-watch.sh` — 收藏轮询 hook 脚本（30 秒）：调官方 CLI `user favorites --count 20`，与 `seen.json` 比对，检测到新收藏先写入 seen 防重复唤醒，再 wake worker 走完整入库流程；授权失效只提醒一次。路径按指南第 4 节的目录约定（`~/workspace/douyin-cli/`）。

## 注意

- 代码里没有任何凭证；抖音 CLI 授权由每个使用者自己扫码完成。
- 空间（Space）本身的代码在 Muse 托管系统内，无法以源码形式分享——空间部分按根目录指南的规格复刻。

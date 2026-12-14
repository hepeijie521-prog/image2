# -*- coding: utf-8 -*-
"""gen_image.py - 通过 OpenAI 兼容中转站生图 / 图生图

支持两类路由（--route auto 时按模型名自动判断）：
  images: POST /v1/images/generations  —— grok-imagine / dall-e / imagen 类模型
  chat  : POST /v1/chat/completions    —— gemini-*-image / nano-banana 类模型（支持图生图）

用法:
    python gen_image.py "提示词" [--model M] [--size 1024x1024] [--n 1]
                                 [--image 源图路径] [--route auto|images|chat]
                                 [--out 目录] [--config 路径]

实测结论（2026-12-14，new-api 中转站）：
  - /v1/images/edits 不可用，勿用
  - grok-imagine-image 会静默忽略图片输入，仅文生图
  - gemini/nano-banana 系走 chat 路由可文生图 + 图生图

配置: 默认读取脚本上级目录 config.json
  {"base_url": "...", "api_key": "...", "default_model": "..."}
注意: config.json 含明文 key，勿提交公共仓库、勿外传。
"""
import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "config.json"))
TIMEOUT = 280


def detect_route(model):
    name = (model or "").lower()
    if "gemini" in name or "banana" in name:
        return "chat"
    return "images"


def http_post(url, payload, key):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 method="POST", headers={
                                     "Authorization": "Bearer " + key,
                                     "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


def save_bytes(data, out_dir, idx, ext="png"):
    path = os.path.join(out_dir, "img-%s-%d.%s" % (time.strftime("%Y%m%d-%H%M%S"), idx, ext))
    with open(path, "wb") as f:
        f.write(data)
    return path


def save_data_uri(uri, out_dir, idx):
    m = re.match(r"data:image/(\w+);base64,(.*)", uri, re.S)
    ext = "jpg" if m.group(1).lower() == "jpeg" else m.group(1).lower()
    return save_bytes(base64.b64decode(m.group(2)), out_dir, idx, ext)


def download(url, out_dir, idx):
    with urllib.request.urlopen(url, timeout=120) as r:
        return save_bytes(r.read(), out_dir, idx)


def run_images_route(base_url, key, model, prompt, size, n, image, out_dir):
    payload = {"model": model, "prompt": prompt, "n": n, "size": size}
    if image:
        with open(image, "rb") as f:
            payload["image"] = {"b64_json": base64.b64encode(f.read()).decode()}
    d = http_post(base_url + "/images/generations", payload, key)
    saved = []
    for i, item in enumerate(d.get("data", [])):
        if item.get("b64_json"):
            saved.append(save_bytes(base64.b64decode(item["b64_json"]), out_dir, i))
        elif item.get("url"):
            saved.append(download(item["url"], out_dir, i))
    return saved


def extract_from_content(content, out_dir, start_idx=0):
    """从 chat 响应 content（str 或 list）提取全部图片并落盘"""
    saved = []
    idx = start_idx
    if isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                continue
            iu = part.get("image_url") or {}
            url = iu.get("url") or part.get("url") or ""
            if url.startswith("data:image/"):
                saved.append(save_data_uri(url, out_dir, idx)); idx += 1
            elif url.startswith("http"):
                saved.append(download(url, out_dir, idx)); idx += 1
        return saved
    text = content or ""
    for m in re.finditer(r"data:image/(\w+);base64,([A-Za-z0-9+/=\s]+)", text):
        ext = "jpg" if m.group(1).lower() == "jpeg" else m.group(1).lower()
        saved.append(save_bytes(base64.b64decode(m.group(2)), out_dir, idx, ext)); idx += 1
    if not saved:
        for m in re.finditer(r"https?://[^\s)\]\"']+\.(?:png|jpg|jpeg|webp)(?:\?[^\s)\]\"']*)?", text):
            saved.append(download(m.group(0), out_dir, idx)); idx += 1
    return saved


def image_to_data_uri(path):
    ext = os.path.splitext(path)[1].lower()
    mime = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"
    with open(path, "rb") as f:
        return "data:%s;base64,%s" % (mime, base64.b64encode(f.read()).decode())


def run_chat_route(base_url, key, model, prompt, n, image, out_dir):
    saved = []
    for _ in range(max(1, n)):
        parts = [{"type": "text", "text": prompt}]
        if image:
            parts.append({"type": "image_url", "image_url": {"url": image_to_data_uri(image)}})
        payload = {"model": model, "messages": [{"role": "user", "content": parts}]}
        d = http_post(base_url + "/chat/completions", payload, key)
        message = d.get("choices", [{}])[0].get("message", {})
        saved += extract_from_content(message.get("content"), out_dir, len(saved))
    return saved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt", help="生图/改图描述")
    ap.add_argument("--model", default=None, help="覆盖默认模型名")
    ap.add_argument("--size", default="1024x1024", help="仅 images 路由生效")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--image", default=None, help="图生图：源图片本地路径")
    ap.add_argument("--route", default="auto", choices=["auto", "images", "chat"])
    ap.add_argument("--out", default=os.path.join(os.getcwd(), "generated-images"))
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    args = ap.parse_args()

    if not os.path.exists(args.config):
        print(json.dumps({"error": "config_missing",
                          "detail": "未找到配置文件: %s，请先完成首次配置" % args.config},
                         ensure_ascii=False))
        sys.exit(1)
    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    if not cfg.get("base_url") or not cfg.get("api_key"):
        print(json.dumps({"error": "config_incomplete",
                          "detail": "config.json 中 base_url 或 api_key 为空，请先完成首次配置"},
                         ensure_ascii=False))
        sys.exit(1)

    model = args.model or cfg.get("default_model", "grok-imagine-image")
    base_url = cfg["base_url"].rstrip("/")
    route = detect_route(model) if args.route == "auto" else args.route
    if args.image:
        if not os.path.exists(args.image):
            print(json.dumps({"error": "image_missing",
                              "detail": "源图片不存在: %s" % args.image}, ensure_ascii=False))
            sys.exit(1)
        args.image = os.path.abspath(args.image)

    os.makedirs(args.out, exist_ok=True)
    try:
        if route == "chat":
            saved = run_chat_route(base_url, cfg["api_key"], model, args.prompt,
                                   args.n, args.image, args.out)
        else:
            saved = run_images_route(base_url, cfg["api_key"], model, args.prompt,
                                     args.size, args.n, args.image, args.out)
    except urllib.error.HTTPError as e:
        print(json.dumps({"error": "HTTP %s" % e.code,
                          "detail": e.read().decode("utf-8", "replace")[:800]},
                         ensure_ascii=False))
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"error": type(e).__name__, "detail": str(e)[:800]},
                         ensure_ascii=False))
        sys.exit(1)

    print(json.dumps({"model": model, "route": route,
                      "mode": "edit" if args.image else "generate",
                      "saved": saved}, ensure_ascii=False))
    if not saved:
        sys.exit(1)


if __name__ == "__main__":
    main()

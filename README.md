# image：Bright_生成图片

通过 workbuddy 的 skill，配合 OpenAI 兼容的中转站，生成和修改图片。

## 目录

```
SKILL.md                  skill 说明（workbuddy 加载）
scripts/gen_image.py      生图脚本，只用标准库
references/user-guide.md  面向用户的说明书
tests/                    离线测试
tools/deploy.ps1          部署到 workbuddy 的 skill 目录
docs/总纲.md              规则的唯一事实源
docs/history/             历史证据
config.example.json       配置模板
```

## 快速开始

1. 复制 `config.example.json` 为 `config.json`，填入自己的中转站地址和 key。`config.json` 不会被提交。
2. 跑离线测试：`python -m unittest discover -s tests`（需要 Python 3.8 以上，不需要联网）。
3. 部署到 workbuddy：`.\tools\deploy.ps1`（不会覆盖 workbuddy 里的 `config.json`）。

## 规则

接手前先读 `AGENTS.md` 和 `docs/总纲.md`。

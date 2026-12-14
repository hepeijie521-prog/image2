# 历史材料

本目录存放一次性的历史证据，入库保留，不再修改。规则以 `../总纲.md` 为准。

## 2026-12-14 建库来源

- 仓库初始内容来自 `D:\AI项目全\inmage项目\bright-image-gen(1)\bright-image-gen`（文件时间 22:21 前后的副本）。
- 导入的三个文件 `SKILL.md`、`references/user-guide.md`、`scripts/gen_image.py`，SHA256 与 workbuddy 部署目录里的对应文件一致，导入后又逐个核对过。
- `config.json` 含中转站明文 key，没有导入，仓库里只有 `config.example.json`。
- v1 旧版已归档在 `D:\AI项目全\90-过程残留归档\bright-image-gen-v1-20261214-222352`，其中 `gen_image.py` 为 3593 字节，现行版为 7928 字节。v1 只作历史参考。

## 路由实测结论

2026-12-14 对 new-api 中转站的实测结论，已整理进 `../总纲.md` 第 3 节：`/v1/images/edits` 不可用；`grok-imagine-image` 会静默忽略源图；`gemini` 与 `nano-banana` 系走 chat 路由，可文生图和图生图。原始实测输出没有保留，如需复核，应重新实测并把记录放在本目录。

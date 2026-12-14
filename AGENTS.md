# 接手智能体必须遵守

## 一、先搞清楚目录

| 路径 | 是什么 | 怎么对待 |
|---|---|---|
| `SKILL.md` | workbuddy 加载的 skill 说明（工作流、路由结论） | 改参数或路由规则，先改总纲 |
| `scripts/gen_image.py` | 生图脚本，只用标准库 | 改它要先改测试 |
| `references/user-guide.md` | 面向用户的说明书 | 随 `SKILL.md` 同步更新 |
| `tests/` | 离线测试，用假中转站响应，不联网 | 改脚本后必须跑 |
| `tools/deploy.ps1` | 把正本部署到 workbuddy 的 skill 目录 | 部署时跳过 `config.json` |
| `docs/总纲.md` | **唯一事实源**：路由、配置、版本、部署规则 | 规则以它为准 |
| `docs/history/` | 一次性历史证据（实测记录、旧版说明） | 入库，不改 |
| `config.example.json` | 配置模板，只有占位符 | 可入库 |
| `config.json`、`generated-images/` | 本机私有配置、生成产物 | **不入库** |

## 二、硬边界（任何授权都不能解除）

- 源码正本只在本仓库。不在 workbuddy 的 skill 目录里直接改，也不在 `D:\AI项目全\inmage项目` 的下载副本里改。
- 中转站 key 只存在本机 `config.json`。不读取、不打印、不复制、不提交，也不写进聊天回复、日志、测试、文档或提交信息。
- 测试一律离线，不联网，不花中转站余额。真实生图验证必须得到用户本次明确授权。
- 部署不覆盖 workbuddy 里的 `config.json`。
- 推送到 GitHub 和合并进 `main`，都要用户本次确认。
- 不硬删文件。需要清理就移到 `E:\素材库\_已清出_<日期>\`。
- 不把部署、打包变更混进路由规则改动，一次提交只做一件事。

## 三、修改顺序

1. 改规则：**先改 `docs/总纲.md`**。
2. 再改 `tests/`，先让它失败（红）。
3. 再改 `scripts/gen_image.py`，让测试通过（绿）。
4. 运行 `python -m unittest discover -s tests`，全部通过才算完成。
5. 提交，信息用 `feat:` / `fix:` / `docs:` / `test:` / `chore:` 开头。
6. 经用户确认后，运行 `tools/deploy.ps1` 部署到 workbuddy。
7. 经用户授权后，在 workbuddy 里实际生一张图做实测。

## 四、汇报口径

- 只在所有检查都成功时报告通过。
- 离线测试通过，和真实中转站实测通过，要分开说明。

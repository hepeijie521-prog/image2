---
name: bright-image-gen
description: "Bright_生成图片：通过 OpenAI 兼容的中转站 API 生成图片（支持 grok-imagine-image、Nano Banana 等文生图模型）。当用户要求生成、绘制、画一张图片，或提到中转站生图、grok-imagine、Nano Banana 时使用。首次使用会以弹窗引导配置 base_url 与 API Key，每次生图前以弹窗确认提示词、模型、尺寸、张数，防止参数遗漏。"
agent_created: true
---

# Bright_生成图片（中转站生图）

## 概述

通过用户自备的中转站 API key 调用文生图模型生成图片，费用走中转站余额，不消耗 WorkBuddy 积分。本 skill 不使用任何写死的绝对路径：下文 `<SKILL_DIR>` 均指 skill 加载时系统给出的 "Base directory"。

## 工作流程

### 步骤 0：首次配置检查（每次触发必做）

读取 `<SKILL_DIR>/config.json`：

- 文件不存在，或 `base_url` / `api_key` 为空 → 进入首次配置流程：
  1. 用 AskUserQuestion 弹窗依次收集（每项均允许自由文本输入）：
     - 中转站 base_url（示例格式：`https://xxx.com/v1`）
     - API Key（形如 `sk-...`；提醒用户：key 只保存在本机 config.json，不要发给他人）
     - 默认模型（选项：grok-imagine-image / Nano Banana 在中转站模型列表里的准确名称 / 其他自定义名称）
  2. 用 Write 将结果写入 `<SKILL_DIR>/config.json`，格式：
     `{"base_url": "...", "api_key": "...", "default_model": "..."}`
- 配置完整 → 直接进入步骤 1。

### 步骤 1：生图参数收集（每次生图必做）

即使用户已在自然语言里给出部分信息，也必须用 AskUserQuestion 一轮弹窗（最多 4 问）确认全部参数，禁止直接凭语义猜测调用：

1. 提示词：展示根据用户语义整理好的完整提示词（改图模式下为修改指令），请用户确认或修改
2. 模型：选项含 config 默认模型、grok-imagine-image、gemini-3.1-flash-image / nano-banana 系（以中转站模型列表中的准确名称为准）
3. 尺寸：1024x1024（方图）/ 1536x1024（横图）/ 1024x1536（竖图）
4. 张数：1 / 2 / 3 / 4

**图生图模式**：用户提供了源图片（本地路径或已保存的生成图）并要求修改时：
- 先确认源图片路径真实存在
- 模型必须选 gemini / nano-banana 系；若用户坚持 grok-imagine，明确告知该模型会忽略源图、实际等于重新画一张
- 弹窗中把"修改指令"作为提示词确认

### 步骤 1.5：提示词预审与主动提醒（每次生图必做）

在弹窗确认前，先扫描用户需求是否命中以下高危场景。命中时**必须主动做两件事**：① 用一两句话告诉用户风险点及已采取的防护；② 把防护措施直接写进提示词，再交给弹窗确认。禁止原样转发用户的朴素描述。

| 高危场景 | 典型翻车 | 提示词对策 |
|---|---|---|
| 动物/人物手持物体 | 多长肢体（原肢体未被重新安排） | 明确"只有 N 只/条肢体"+ 描述重心姿态（如"身体后坐、重心在后腿和尾巴"） |
| 手部特写 | 手指数量/结构错误 | 避开手部特写；必须出现时写明"五根手指" |
| 图内文字 | 乱码、错字 | 文字用引号精确给出，字数越少越好 |
| 多人/多角色同框 | 串脸、人数错误 | 明确人数 + 每人一个特征锚点 |
| 图生图 | 改动溢出（无关区域被改） | 写明"其他保持不变"并逐项列举要保持的元素 |

**模型强度提醒**：命中手持物体、解剖复杂、多角色场景时，主动推荐 nano-banana-3 / nano-banana-pro / gemini-3-pro-image，并说明 flash 档模型在这类场景容易出肢体错误（实测案例：gemini-3.1-flash-image 改"猫端枪"多出两只前爪，换 nano-banana-3 + 强化提示词后修复）。

### 步骤 2：调用脚本

```bash
# 文生图
python "<SKILL_DIR>/scripts/gen_image.py" "<提示词>" --model <模型> --size <尺寸> --n <张数> --out "<当前工作区>/generated-images"
# 图生图（加 --image）
python "<SKILL_DIR>/scripts/gen_image.py" "<修改指令>" --model gemini-3.1-flash-image --image "<源图路径>" --out "<当前工作区>/generated-images"
```

- 脚本按模型名自动选路由（gemini/banana → chat/completions，其余 → images/generations），`--route` 可强制覆盖。
- 生图通常耗时 10–60 秒，命令超时设置 ≥ 300 秒。
- 脚本输出 JSON，含 route、mode、saved 文件路径列表；非零退出即失败，将 error 原文转告用户，最多重试 1 次。

## 路由与模型支持（实测结论 2026-12-14，new-api 中转站）

| 模型 | 路由 | 文生图 | 图生图 |
|---|---|---|---|
| grok-imagine-image / -2.0 | /v1/images/generations | ✅ | ❌ 静默忽略源图 |
| gemini-3.1-flash-image / nano-banana 系 | /v1/chat/completions | ✅ | ✅ |
| /v1/images/edits | — | 中转站不支持此端点 | — |

### 步骤 3：展示结果

用 present_files 展示全部生成图片，并一句话说明所用模型、尺寸、张数。

## 安全与费用

- API Key 仅存于 `<SKILL_DIR>/config.json`，属用户本机私密文件；打包、分享、截图前必须移除或遮罩。
- 每张图按中转站费率扣中转站余额；用户问费用时，引导其查看中转站后台。

## 详细说明

用户追问参数含义、模型区别、提示词写法等问题时，读取 `references/user-guide.md`（小白人话版说明书）并据此解释。

# JM Comic Download - 漫画下载技能

下载禁漫天堂(18comic)漫画，可按需导出为 PDF、ZIP 压缩包或合成长图，并将文件发送给用户。**默认导出 PDF。**

## 功能特性

| 格式 | 说明 | 命令示例 |
|------|------|----------|
| `pdf`（默认） | 导出为 PDF 文件 | `/jm 438696` |
| `zip` | 打包为 ZIP（存放所有页面图片） | `/jm 438696 zip` |
| `image` | 全部页面拼成一张合成长图 | `/jm 438696 长图` |

## 快速开始

### 1. 安装依赖

```bash
pip install jmcomic>=2.6.19 Pillow
```

### 2. 文件结构

```
jm-download/
├── skill.json       # 技能定义文件
├── SKILL.md         # AI Agent 执行指南
├── jm_download.py   # 下载与导出脚本
├── requirements.txt # 依赖清单
└── README.md        # 本文件
```

### 3. 使用方式

本技能设计为 **TRAE AI Agent 技能**，由 AI 自动调用执行。用户输入 `/jm <漫画ID> [格式]` 即可触发，格式不填时默认 PDF。

```
/jm 438696          # 导出 PDF
/jm 438696 zip      # 导出 ZIP
/jm 438696 长图     # 导出合成长图
```

也可以手动调用脚本：

```bash
# 导出 PDF（默认）
python jm_download.py 438696

# 导出 ZIP
python jm_download.py 438696 --format zip

# 导出一张合成长图
python jm_download.py 438696 --format image

# 指定域名重试（网络不佳时）
python jm_download.py 438696 --format image --domain 18comic.vip
```

脚本输出 JSON：成功时包含 `file_path`（文件完整路径）、`format`、`title`；失败时包含 `error`。

## 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| `comic_id` | 是 | 漫画ID，纯数字 |
| `--format` | 否 | `pdf`（默认）/ `zip` / `image` |
| `--download-dir` | 否 | 下载目录，默认系统临时目录 |
| `--domain` | 否 | 自定义禁漫域名，留空自动选择 |
| `--keep-files` | 否 | 保留下载文件（默认 60 秒后自动清理） |

## 注意事项

- 下载时长取决于漫画章节数量和网络，请耐心等待
- ZIP / 合成长图会处理全部页面；整本大漫画的生成长图会非常高，属正常现象
- 需要网络能访问禁漫天堂
- 默认 60 秒后自动清理文件，请提醒用户尽快打开
- 仅供个人学习使用

## 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| v2.0.0 | 2026-08-25 | 新增 ZIP 压缩包与合成长图两种导出格式（默认仍为 PDF） |
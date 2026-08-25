---
name: "jm-download"
description: "下载禁漫天堂(JM/18comic)漫画，可导出为PDF、ZIP压缩包或合成长图并发送给用户。当用户输入 /jm <数字> 命令时调用，下载指定ID的漫画并按用户选择的格式导出（默认PDF）。"
---

# JM漫画下载

通过 `/jm <漫画ID>` 命令下载禁漫天堂(18comic)漫画，并导出为用户选择的格式发送给用户。

支持三种发送格式，**默认 PDF**：

| 格式 | 说明 | 用户在命令中如何表达 |
|------|------|----------------------|
| `pdf` | 导出为 PDF 文件（默认） | `/jm 438696`、`/jm 438696 pdf`、说"导出PDF" |
| `zip` | 打包为 ZIP 压缩包（存放所有页面图片） | `/jm 438696 zip`、说"打包成zip" |
| `image` | 把所有页面向下拼成一张合成长图（长图/接龙图） | `/jm 438696 长图`、说"生成合成长图" |

## 触发条件

当用户输入以下格式的命令时激活：

```
/jm <漫画ID> [格式]
```

漫画ID必须是**纯数字**，例如：

- `/jm 438696`（默认导出 PDF）
- `/jm 438696 zip`（导出 ZIP）
- `/jm 438696 长图`（导出合成长图）

**格式为可选参数**：如果用户没有明确说明想要什么格式，一律使用默认 PDF。若用户提到"压缩包/打包/zip"，选择 `zip`；若提到"长图/合成长图/连成一张图"，选择 `image`。

## 执行步骤

### 1. 解析漫画ID和格式

从用户输入中提取 `/jm` 后面的数字，并判断用户是否指定了导出格式。

- 如果用户没有提供数字或数字格式不正确，回复：
  > 请提供正确的漫画ID（纯数字），用法：`/jm <漫画ID> [格式]`，例如：`/jm 438696`、`/jm 438696 zip`、`/jm 438696 长图`
- 如果用户指定了格式，把格式映射为脚本参数：`pdf` / `zip` / `image`；未指定则用 `pdf`。

### 2. 下载漫画

告知用户正在下载，然后运行同目录下的下载脚本 `jm_download.py`：

```bash
python "<本skill目录>/jm_download.py" <漫画ID> --format <pdf|zip|image>
```

脚本参数说明：
- `comic_id`（必填）：漫画ID，纯数字
- `--format`（可选）：导出格式，`pdf`（默认）/ `zip` / `image`（合成长图）
- `--download-dir`（可选）：下载目录，默认使用系统临时目录
- `--domain`（可选）：自定义禁漫域名（如 `18comic.vip`、`18comic.org`、`jmcomic1.me`），留空自动选择
- `--keep-files`（可选）：保留下载文件不清理。默认不传此参数，即下载后60秒自动清理

示例：

```bash
# 导出 PDF（默认）
python "C:\path\to\.trae\skills\jm-download\jm_download.py" 438696

# 导出 ZIP
python "C:\path\to\.trae\skills\jm-download\jm_download.py" 438696 --format zip

# 导出一张合成长图
python "C:\path\to\.trae\skills\jm-download\jm_download.py" 438696 --format image
```

如遇网络问题，可指定域名重试：

```bash
python "C:\path\to\.trae\skills\jm-download\jm_download.py" 438696 --format image --domain 18comic.vip
```

### 3. 处理结果

脚本输出为 JSON 格式，解析方式：

**成功时**（exit code 0）：
```json
{"success": true, "format": "pdf", "format_label": "PDF", "file_path": "C:\\...\\漫画标题.pdf", "title": "漫画标题"}
```
- `file_path`：导出的文件完整路径（PDF/ZIP/长图）
- `title`：漫画标题
- `format` / `format_label`：本次导出的格式及中文名，可用于回复

**失败时**（exit code 1）：
```json
{"success": false, "error": "错误信息"}
```
- 将 `error` 字段内容告知用户

### 4. 发送文件给用户（关键步骤 - 必须执行）

**这是最重要的一步。下载成功后，你 MUST 必须将导出的文件发送给用户。不能只口头说"已下载完成"就结束回复。** 无论用户选择的是 PDF、ZIP 还是长图，都必须发送文件。

**强制要求：**
1. 你 MUST 在回复中包含一个 `computer://` 格式的文件链接，让用户可以直接点击打开文件。
2. 链接格式 MUST 严格为：`[显示名称](computer://{file_path})`，其中 `{file_path}` 是脚本返回的完整文件路径。
3. 如果你回复中没有包含 `computer://` 开头的链接，说明你没有完成发送动作，用户将无法获取文件。
4. **自检：** 发送回复前，检查你的回复中是否包含 `computer://` 字样。如果没有，必须补充文件链接后再次回复。

**回复模板（必须严格遵循，根据 format 调整文件显示名称）：**

- PDF：
  > 漫画「{title}」下载完成！PDF文件已生成，点击查看：[漫画PDF](computer://{file_path})
- ZIP：
  > 漫画「{title}」下载完成！图片已打包为ZIP，点击下载：[漫画ZIP](computer://{file_path})
- 合成长图：
  > 漫画「{title}」下载完成！已生成合成长图，点击查看：[合成长图](computer://{file_path})

**示例（假设脚本返回 file_path 为 `C:\tmp\jm_downloads\某漫画.png`，title 为 `某漫画`，format 为 image）：**

> 漫画「某漫画」下载完成！已生成合成长图，点击查看：[合成长图](computer://C:\tmp\jm_downloads\某漫画.png)

下载失败时，告知错误信息，并建议：
- 检查漫画ID是否正确
- 尝试使用 `--domain` 指定域名
- 检查网络连接

## 依赖

- Python 库 `jmcomic`（>= 2.6.19）：`pip install jmcomic`
- Python 库 `Pillow`（用于生成合成长图）：`pip install Pillow`
- `zipfile`（Python 标准库，打包ZIP无需额外安装）

## 注意事项

- 下载可能需要较长时间（取决于漫画章节数量和网络），请耐心等待
- ZIP 和合成长图会把漫画的全部页面一起打包/拼接；整本大漫画生成的合成长图会非常高，属正常现象
- 需要网络能访问禁漫天堂
- 如遇超时或网络错误，建议使用 `--domain` 参数指定可用域名重试
- 仅供个人学习使用

## 文件清理机制

- **默认行为**：脚本下载完成并输出路径后，会启动后台进程，**60秒后自动删除导出的文件及其空目录**。这给了用户足够时间通过 `computer://` 链接打开文件。
- **保留文件**：如果用户希望保留文件，在命令中添加 `--keep-files` 参数：
  ```bash
  python "<本skill目录>/jm_download.py" <漫画ID> --format zip --keep-files
  ```
- **重要提醒**：因为默认60秒后自动清理，请提醒用户尽快点击链接打开文件。
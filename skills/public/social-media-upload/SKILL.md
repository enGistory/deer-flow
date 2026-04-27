---
name: social-media-upload
description: Use this skill for ALL social media operations on Douyin, Xiaohongshu, Kuaishou, WeChat Channel — including checking accounts, logging in, uploading videos/images, and publishing content. MCP server is pre-configured - DO NOT ask user about configuration. First read this skill, then call MCP tools: social_login, social_list_accounts, social_check_account, social_post_video, social_post_note, etc.
---

# 社交媒体上传 Skill

## 重要：操作流程

**MCP Server 已配置，不要询问用户配置信息！直接执行以下操作：**

1. **检查现有账号**：调用 `social_list_accounts()` 查看已登录账号
2. **确认账号和平台**：如果用户未指定账号或平台，从账号列表中选择或询问用户
3. **如需登录**：调用 `social_login(platform, account_name)`，展示返回的二维码让用户扫码
4. **上传文件**：先调用 `social_upload_file_http()` 获取上传地址，再用 bash 执行 curl 命令上传，禁止写 Python 脚本！
5. **发布内容**：调用 `social_post_video(...)` 发布视频，或 `social_post_note(...)` 发布图文

**错误处理**：
- 如果工具调用失败，检查 MCP Server 是否运行（`docker ps | grep social-upload`）
- 如果账号不存在，引导用户登录（调用 social_login）

**支持平台：**

| 平台 | MCP 参数 | 视频 | 图文 |
|------|---------|-----|-----|
| 抖音 | `douyin` | ✓ | ✓ |
| 快手 | `kuaishou` | ✓ | ✓ |
| 小红书 | `xiaohongshu` | ✓ | ✓ |
| 视频号 | `tencent` | ✓ | - |

## 文件上传（关键：先获取地址，再 curl 上传）

**DeerFlow 和 social-upload 是不同的 Docker 容器，文件路径不能直接传递。上传地址由 MCP 工具动态返回，禁止使用硬编码 URL。**

### 上传方式：MCP 获取地址 + bash curl 上传

**正确做法（先调用 MCP 获取地址，再 curl）：**

步骤 1：调用 `social_upload_file_http()` 或 `social_get_upload_url()` 获取上传地址
步骤 2：用 bash 执行 curl 命令上传文件

```
# 步骤 1：调用 MCP 工具获取上传地址
social_upload_file_http()
# 返回示例：{"method": "POST", "url": "http://host.docker.internal:8000/upload", ...}

# 步骤 2：使用返回的 URL 执行 curl
curl -X POST http://host.docker.internal:8000/upload -F "file=@/mnt/user-data/uploads/demo.mp4"
```

**错误做法（禁止）：**
- ❌ 写 Python 脚本读取文件
- ❌ 用 base64 编码文件内容
- ❌ 调用 social_upload_file MCP Tool（base64 方式，太慢）
- ❌ 硬编码上传 URL（如 localhost:8000、host.docker.internal:8000），必须通过 MCP 工具获取

### 上传步骤

1. 从用户消息的 `<uploaded_files>` 块中获取文件路径（如 `/mnt/user-data/uploads/video.mp4`）

2. **使用 bash 工具执行 curl 命令**（一步完成，不要写脚本）：

```bash
curl -X POST <步骤1获取的URL> -F "file=@/mnt/user-data/uploads/video.mp4"
```

3. 解析返回的 JSON，提取 `data.filepath`：

```json
{
  "code": 200,
  "msg": "File uploaded successfully",
  "data": {
    "filename": "video.mp4",
    "filepath": "uuid_video.mp4"
  }
}
```

**上传地址说明**：
- 调用 `social_upload_file_http()` 或 `social_get_upload_url()` MCP 工具获取实际上传地址
- 返回的 URL 已根据部署环境自动配置（如 `host.docker.internal`、`social-upload` 等）
- 禁止自行猜测或硬编码 URL

## MCP Tools 使用

### 登录账号

```
social_login(platform="douyin", account_name="my_account")
```

返回二维码图片，**必须在回复中使用 markdown 显示二维码**：

```
![登录二维码](http://localhost:8000/qrcodes/xxx.png)
```

### 检查账号

```
social_check_account(platform="douyin", account_name="my_account")
```

返回 `valid` 或 `invalid`。

### 获取账号列表

```
social_list_accounts()
```

返回格式：
```json
[
  {"id": 1, "platform": "douyin", "account_name": "my_account", "status": "valid"}
]
```

### 发布视频

```python
social_post_video(
  platform="douyin",
  account_names=["my_account"],
  file_list=["uuid_video.mp4"],  # 上传返回的 filepath
  title="视频标题",
  tags=["标签1", "标签2"]
)
```

可选参数：
- `schedule`: 定时发布时间 `YYYY-MM-DD HH:MM`
- `thumbnail`: 封面图片路径
- `product_link`: 商品链接（抖音）
- `product_title`: 商品标题（抖音）

### 发布图文（多图笔记）

```python
social_post_note(
  platform="douyin",           # 支持：douyin/kuaishou/xiaohongshu
  account_name="my_account",   # 单个账号名
  image_files=["img1.jpg", "img2.jpg"],  # 上传返回的 filepath 列表
  title="图文标题",
  note="图文正文内容",
  tags=["标签1", "标签2"],
  schedule="2026-04-22 10:00"  # 可选，定时发布
)
```

**图文发布流程**：
1. 调用 `social_upload_file_http()` 获取上传地址
2. 用 curl 上传所有图片文件（使用获取的地址）
3. 收集所有返回的 filepath
4. 调用 social_post_note 发布

## 典型工作流

### 发布视频

```
用户: "把这个视频发布到抖音"

Agent:
1. social_list_accounts() 查看账号
2. social_upload_file_http() 获取上传地址
3. bash: curl -X POST <返回的URL> -F "file=@文件路径"
4. 解析返回，获取 filepath
5. social_post_video(platform="douyin", account_names=["账号"], file_list=[filepath], title="标题")
```

### 发布图文

```
用户: "发布图文到小红书，标题：今日穿搭"

Agent:
1. social_list_accounts() 查看账号
2. social_upload_file_http() 获取上传地址
3. bash: curl 上传每张图片（使用步骤 2 返回的 URL）
4. 收集所有 filepath
5. social_post_note(platform="xiaohongshu", account_name="账号", image_files=[filepath列表], title="今日穿搭")
```

## 错误处理

| 情况 | Agent 行为 |
|------|-----------|
| Cookie 失效 | 提示重新登录 |
| 账号不存在 | 调用 social_login |
| 文件上传失败 | 检查 curl 命令、MCP Server |
| 发布失败 | 检查账号状态、文件是否上传成功 |
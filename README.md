# 飞书机器人服务器部署指南（使用 Coze SDK）

这个服务器让你可以在飞书群里直接 @ 机器人发送素材，然后自动生成文章。

**✨ 新版本使用 Coze SDK，无需手动配置 API Key！**

---

## 🚀 快速开始（使用 Render 部署）

### 第 1 步：准备代码

将 `feishu_bot_server` 目录上传到你的 GitHub 仓库。

**目录结构：**
```
your-repo/
└── feishu_bot_server/
    ├── app_sdk.py          # 主程序（使用 Coze SDK）
    ├── requirements.txt
    ├── render.yaml
    └── .env.example
```

---

### 第 2 步：注册 Render 账号

1. 访问：https://render.com/
2. 点击 "Sign Up"
3. 使用 GitHub 账号登录（推荐）

---

### 第 3 步：创建 Web Service

1. 登录 Render 后，点击 "New +"
2. 选择 "Web Service"
3. 连接你的 GitHub 仓库
4. 选择包含 `feishu_bot_server` 的分支

---

### 第 4 步：配置部署参数

**基础配置：**
```
Name: feishu-bot-server
Runtime: Python 3
Build Command: pip install -r requirements.txt
Start Command: gunicorn app_sdk:app
```

**环境变量：**
在 Render 的 "Environment" 标签页添加以下变量：

```bash
FEISHU_APP_ID=cli_a91c51eafeb8dcc7
FEISHU_APP_SECRET=KJ1T1Jinb3HzhsYvXDl78dPP3453Txsd
```

**✅ 只需要这两个变量！不需要 LLM API Key！**

---

### 第 5 步：部署

点击 "Create Web Service"，Render 会自动：
1. 克隆代码
2. 安装依赖（包括 Coze SDK）
3. 启动服务

等待几分钟，服务启动成功后，你会看到：
- 一个公网 URL（类似：`https://feishu-bot-server.onrender.com`）
- 日志输出

**复制这个 URL，下一步需要用到！**

---

### 第 6 步：配置飞书应用事件订阅

#### 6.1 获取 Render 服务 URL
假设你的 URL 是：`https://feishu-bot-server.onrender.com`

事件订阅 URL 就是：
```
https://feishu-bot-server.onrender.com/feishu/event
```

#### 6.2 配置飞书应用

1. 访问飞书开放平台：https://open.feishu.cn/
2. 进入你的应用管理
3. 左侧菜单点击 "事件订阅"
4. 在"请求 URL"中输入：
   ```
   https://feishu-bot-server.onrender.com/feishu/event
   ```
5. 订阅事件：`im.message.receive_v1`
6. 点击 "保存" 或 "验证"

**⚠️ 重要：**
- URL 必须是 HTTPS（Render 自动提供）
- 确保服务已经启动（先部署再配置）
- 如果提示验证失败，检查服务是否正常运行

---

### 第 7 步：测试

#### 7.1 健康检查
在浏览器访问：
```
https://feishu-bot-server.onrender.com/health
```

应该返回：
```json
{"status": "ok", "message": "飞书机器人服务正常运行"}
```

#### 7.2 在飞书群测试

1. 在飞书群中 @ 机器人
2. 发送素材：
   ```
   @生活方式博主助手 今天在图书馆看书...
   ```
3. 机器人应该回复：
   ```
   ✅ 已记录素材...
   ```
4. 继续发送素材（可选）
5. 发送"生成"：
   ```
   @生活方式博主助手 生成
   ```
6. 机器人应该生成完整文章

---

## 🔧 本地开发

### 安装依赖
```bash
cd feishu_bot_server
pip install -r requirements.txt
```

### 配置环境变量
```bash
cp .env.example .env
# .env 文件只需要飞书应用配置
```

### 启动服务
```bash
python app_sdk.py
```

服务会运行在 `http://localhost:5000`

---

## 📝 环境变量说明

| 变量名 | 说明 | 示例 | 必填 |
|--------|------|------|------|
| `FEISHU_APP_ID` | 飞书应用 ID | `cli_a91c51eafeb8dcc7` | ✅ 是 |
| `FEISHU_APP_SECRET` | 飞书应用密钥 | `KJ1T1Jinb3HzhsYvXDl78dPP3453Txsd` | ✅ 是 |
| `PORT` | 服务端口 | `5000`（默认） | ❌ 否 |

**✅ 不需要配置 LLM API 信息！Coze SDK 会自动处理。**

---

## 🎯 使用示例

### 场景 1：分次发送素材
```
你：@机器人 今天在图书馆看书...
机器人：✅ 已记录素材...

你：@机器人 昨天在咖啡馆...
机器人：✅ 已记录素材...

你：@机器人 生成
机器人：[生成完整文章]
```

### 场景 2：一次发送所有素材
```
你：@机器人 今天遇到两件事...（包含所有素材）
机器人：[生成完整文章]
```

---

## ⚠️ 常见问题

### Q1: 部署后访问 404
A:
- 检查 Render 服务是否启动成功
- 查看 Render 日志
- 确认路由路径是否正确（`/health`, `/feishu/event`）

### Q2: 飞书事件订阅验证失败
A:
- 确保服务已经启动
- 检查 URL 是否正确（必须是 HTTPS）
- 查看 Render 日志是否有错误

### Q3: 机器人不响应 @ 消息
A:
- 检查飞书应用权限是否已通过
- 检查事件是否已订阅
- 查看 Render 日志，看是否收到事件
- 确认机器人已添加到群

### Q4: 生成文章时报错 "SDK not configured"
A:
- 确保使用的是 `app_sdk.py`（不是 `app.py`）
- 检查 `requirements.txt` 是否包含 Coze SDK
- 重新部署服务

---

## 💰 费用说明

**Render 免费额度：**
- ✅ 750 小时/月
- ✅ 0.1 CPU
- ✅ 512MB 内存
- ✅ 足够个人使用

**注意事项：**
- 服务闲置 15 分钟后会休眠
- 下次访问需要 30-60 秒启动
- 如果需要 24/7 在线，需要付费（$7/月起）

---

## 🔄 版本对比

### app_sdk.py（当前版本，推荐）
- ✅ 使用 Coze SDK
- ✅ 无需 API Key
- ✅ 自动认证
- ✅ 更稳定

### app.py（旧版本）
- ⚠️ 需要手动配置 API Key
- ⚠️ 需要查找 LLM 配置
- ⚠️ 更复杂

---

## 📞 获取帮助

如果遇到问题：
1. 查看 Render 日志
2. 检查飞书应用配置
3. 确保使用 `app_sdk.py` 而不是 `app.py`
4. 查看飞书开放平台文档：https://open.feishu.cn/document/

---

**现在开始部署吧！只需要配置 2 个环境变量，超简单！** 🚀

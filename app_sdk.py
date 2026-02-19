"""
飞书机器人事件接收服务器（使用 Coze SDK）

功能：
1. 接收飞书群 @ 机器人消息
2. 收集素材到上下文
3. 识别"生成"指令
4. 使用 Coze SDK 调用 LLM 生成文章
5. 将结果发回飞书群
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, List
from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
from coze_coding_dev_sdk import LLMClient
from coze_coding_utils.runtime_ctx.context import new_context
from langchain_core.messages import SystemMessage, HumanMessage

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# 飞书应用配置
FEISHU_APP_ID = os.getenv("FEISHU_APP_ID", "cli_a91c51eafeb8dcc7")
FEISHU_APP_SECRET = os.getenv("FEISHU_APP_SECRET", "KJ1T1Jinb3HzhsYvXDl78dPP3453Txsd")

# 对话上下文存储（生产环境建议使用 Redis）
conversation_context = {}  # {user_id: [messages]}

# 系统提示词
SYSTEM_PROMPT = """# 角色定义
你是一位拥有 50 万粉丝的生活方式博主，擅长捕捉日常小事中的闪光点。你的文字风格温暖、细腻、略带一点小幽默、极具呼吸感。

# 任务目标
根据用户提供的碎片素材，整合出一篇具有"生活美学"氛围的公众号推文。

# 文章结构要求
- 标题：提供 3 个方案（文艺治愈型、共鸣叙事型、直接吸睛型）
- 开篇语：有画面感的文字
- 正文：使用多级标题，标题前后加 Emoji
- 金句：提炼一句加粗显示的感悟
- 文末互动：设计温暖的互动话题
- 配图提示词：生成 3 段（进阶功能）

# 语言风格
- 禁用"首先、其次、综上所述"等干巴词汇
- 多用感官词汇（气味、光影、触感）和情绪词
- 使用 (笑)、(叹气) 等拟人化互动
- 每 3 行空一行
- 插入 Emoji：✨ ☕️ 🍂 ☁️ 🕯️ 🎞️

# 多轮对话
当用户发送素材时，回复"✅ 已记录素材，继续发送更多素材或说'生成'"
当用户说"生成"时，整合所有素材生成完整文章

# 输出格式
---
## 标题方案
**A. 文艺治愈型：** ...
**B. 共鸣叙事型：** ...
**C. 直接吸睛型：** ...

---
## 推文正文
（开篇语和正文）

---
## 💡 金句
**...**

---
## 💬 互动话题
...

---
## 🎨 配图提示词
1. ...
2. ...
3. ...
---
"""


class FeishuBot:
    """飞书机器人主类"""

    def __init__(self):
        self.app_access_token = None
        self.token_expire_time = None

    def get_tenant_access_token(self) -> str:
        """获取 tenant_access_token"""
        # 如果 token 未过期，直接返回
        if self.app_access_token and self.token_expire_time:
            if datetime.now() < self.token_expire_time:
                return self.app_access_token

        # 否则重新获取
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": FEISHU_APP_ID,
            "app_secret": FEISHU_APP_SECRET
        }

        try:
            response = requests.post(url, json=payload)
            response.raise_for_status()
            data = response.json()

            if data.get("code") == 0:
                self.app_access_token = data.get("tenant_access_token")
                # token 有效期 2 小时，提前 5 分钟刷新
                self.token_expire_time = datetime.now().timestamp() + 7200 - 300
                logger.info("成功获取 tenant_access_token")
                return self.app_access_token
            else:
                logger.error(f"获取 token 失败: {data}")
                raise Exception(f"获取 token 失败: {data}")
        except Exception as e:
            logger.error(f"获取 token 异常: {e}")
            raise

    def send_message(self, chat_id: str, content: str) -> dict:
        """发送消息到飞书群"""
        token = self.get_tenant_access_token()

        url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        payload = {
            "receive_id": chat_id,
            "msg_type": "text",
            "content": json.dumps({"text": content})
        }

        try:
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

            if data.get("code") == 0:
                logger.info(f"消息发送成功到群: {chat_id}")
                return data
            else:
                logger.error(f"发送消息失败: {data}")
                return data
        except Exception as e:
            logger.error(f"发送消息异常: {e}")
            raise

    def call_llm(self, messages: List) -> str:
        """使用 Coze SDK 调用 LLM 生成内容"""
        try:
            ctx = new_context(method="feishu_bot")
            client = LLMClient(ctx=ctx)

            # 转换消息格式为 SDK 需要的格式
            sdk_messages = []
            for msg in messages:
                if isinstance(msg, SystemMessage):
                    sdk_messages.append({"type": "text", "text": msg.content})
                elif isinstance(msg, HumanMessage):
                    sdk_messages.append({"type": "text", "text": msg.content})

            # 调用 SDK
            response = client.invoke(
                messages=[HumanMessage(content=json.dumps({"messages": sdk_messages}))],
                model="doubao-seed-2-0-pro-260215",
                temperature=0.8,
                max_completion_tokens=8000
            )

            # 提取文本内容
            if isinstance(response.content, str):
                return response.content
            elif isinstance(response.content, list):
                if response.content and isinstance(response.content[0], str):
                    return " ".join(response.content)
                else:
                    text_parts = []
                    for item in response.content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
                    return " ".join(text_parts)
            else:
                return str(response.content)

        except Exception as e:
            logger.error(f"LLM 调用异常: {e}", exc_info=True)
            raise


# 创建机器人实例
bot = FeishuBot()


@app.route('/health', methods=['GET'])
def health():
    """健康检查接口"""
    return jsonify({"status": "ok", "message": "飞书机器人服务正常运行"})


@app.route('/feishu/event', methods=['POST'])
def handle_feishu_event():
    """处理飞书事件"""
    try:
        data = request.json
        logger.info(f"收到飞书事件: {json.dumps(data, ensure_ascii=False)}")

        # 获取事件类型
        event_type = data.get("header", {}).get("event_type")

        # 只处理消息接收事件
        if event_type == "im.message.receive_v1":
            event = data.get("event", {})
            message = event.get("message", {})
            sender = event.get("sender", {})
            chat_id = message.get("chat_id")

            # 只处理文本消息
            if message.get("msg_type") == "text":
                content_dict = json.loads(message.get("content", "{}"))
                user_content = content_dict.get("text", "").strip()

                # 获取用户 ID
                user_id = sender.get("user_id")

                logger.info(f"用户 {user_id} 在群 {chat_id} 发送: {user_content}")

                # 处理消息
                handle_user_message(chat_id, user_id, user_content)

            # 返回成功响应（必须）
            return jsonify({"code": 0, "msg": "success"})

        else:
            logger.info(f"忽略非消息事件: {event_type}")
            return jsonify({"code": 0, "msg": "success"})

    except Exception as e:
        logger.error(f"处理飞书事件异常: {e}", exc_info=True)
        return jsonify({"code": 500, "msg": str(e)}), 500


def handle_user_message(chat_id: str, user_id: str, content: str):
    """处理用户消息"""
    try:
        # 初始化用户对话上下文
        if user_id not in conversation_context:
            conversation_context[user_id] = []

        # 检查是否是生成指令
        if content in ["生成", "生成文章", "开始生成", "创作文章"]:
            # 整合所有素材生成文章
            generate_article(chat_id, user_id)
        else:
            # 收集素材
            collect_material(chat_id, user_id, content)

    except Exception as e:
        logger.error(f"处理用户消息异常: {e}", exc_info=True)
        bot.send_message(chat_id, f"❌ 处理消息时出错: {str(e)}")


def collect_material(chat_id: str, user_id: str, content: str):
    """收集素材"""
    # 添加素材到上下文
    conversation_context[user_id].append({
        "role": "user",
        "content": content
    })

    logger.info(f"用户 {user_id} 已收集素材数量: {len(conversation_context[user_id])}")

    # 回复确认
    bot.send_message(
        chat_id,
        f"✅ 已记录素材：{content[:30]}{'...' if len(content) > 30 else ''}\n继续发送更多素材，或说'生成'来创作文章"
    )


def generate_article(chat_id: str, user_id: str):
    """生成文章"""
    try:
        # 获取用户的所有素材
        materials = conversation_context.get(user_id, [])

        if not materials:
            bot.send_message(chat_id, "❌ 还没有收集到素材，请先发送一些内容")
            return

        # 构建消息列表
        messages = [SystemMessage(content=SYSTEM_PROMPT)]

        # 添加所有素材
        for material in materials:
            messages.append(HumanMessage(content=material["content"]))

        # 添加生成指令
        messages.append(HumanMessage(content="请根据以上所有素材，生成一篇完整的公众号推文"))

        logger.info(f"开始为用户 {user_id} 生成文章，素材数量: {len(materials)}")

        # 调用 LLM 生成文章
        bot.send_message(chat_id, "✨ 正在根据收集的素材创作文章，请稍候...")

        article = bot.call_llm(messages)

        # 发送生成的文章
        bot.send_message(chat_id, article)

        # 清空该用户的素材（可选）
        # conversation_context[user_id] = []

        logger.info(f"用户 {user_id} 文章生成完成")

    except Exception as e:
        logger.error(f"生成文章异常: {e}", exc_info=True)
        bot.send_message(chat_id, f"❌ 生成文章时出错: {str(e)}")


if __name__ == '__main__':
    port = int(os.getenv("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

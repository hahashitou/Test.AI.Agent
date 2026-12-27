# AI.Agent.Course

这是一个从 `LPE.Starfleet.AI.Agents` 提炼出来的教学型多 Agent 项目。它保留了主链路，
删除了企业认证、Cosmos DB、Celery、语音、评测和部署等外围依赖，因此可以独立构建和运行。

完整的架构、接口、实现步骤、测试矩阵和复建规范见
[完整解决方案](docs/SOLUTION.md)。

## 保留的核心功能

- Agent 注册：统一声明 Agent 名称、版本、职责和系统提示词。
- Agent 编排：支持指定 Agent，也支持按用户意图自动路由。
- 四个核心 Agent：
  - `coach`：学习答疑与下一步建议。
  - `planner`：生成结构化课程计划。
  - `summarizer`：总结课程资料。
  - `video_tutor`：依据当前播放时间附近的字幕答疑并引用时间范围。
- 对话记忆：内存存储会话与消息，并校验会话所有者。
- 双响应模式：普通 JSON、SSE 和 NDJSON 流式响应。
- Provider 解耦：默认本地 Provider 可离线演示；配置后可调用 OpenAI 兼容接口。
- FastAPI 接口、类型模型、异常边界和自动化测试。

## 架构

```text
HTTP API
   |
Orchestrator ---- AgentRegistry
   |                   |
ConversationStore   AgentDefinition
   |
ModelProvider ---- LocalProvider / OpenAICompatibleProvider
```

`Orchestrator` 只负责一次请求的主流程：解析 Agent、读取历史、执行模型、保存消息。
存储和模型均通过协议抽象，可以在不改编排逻辑的情况下替换为数据库或其他模型服务。

## 安装与运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m uvicorn ai_agent_course.api:app --reload
```

打开 `http://127.0.0.1:8000/docs` 查看交互式 API 文档。

## 快速体验

```powershell
$body = @{
  message = "请为我设计一个三周的 Python AI Agent 学习计划"
  agent = "auto"
  profile = @{
    id = "student-1"
    displayName = "小明"
    locale = "zh-CN"
  }
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/v1/chat" `
  -ContentType "application/json" `
  -Body $body
```

继续对话时，把响应中的 `conversationId` 放回下一次请求。

### 流式响应

请求头使用以下任意一种媒体类型：

- `Accept: text/event-stream`
- `Accept: application/x-ndjson`

### 接入 OpenAI 兼容服务

默认 `local` Provider 不需要密钥。要使用真实模型，请设置：

```powershell
$env:AI_AGENT_PROVIDER = "openai"
$env:OPENAI_API_KEY = "<your-key>"
$env:OPENAI_MODEL = "gpt-4o-mini"
# 可选，默认为 https://api.openai.com/v1
$env:OPENAI_BASE_URL = "https://api.openai.com/v1"
```

OpenAI 兼容服务需要提供 `POST /chat/completions` 接口。

## API 一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| GET | `/v1/agents` | 获取已注册 Agent |
| POST | `/v1/chat` | 对话、自动路由、流式输出 |
| POST | `/v1/summaries` | 无会话内容总结 |
| GET | `/v1/conversations/{id}` | 获取会话历史 |
| DELETE | `/v1/conversations/{id}` | 删除会话 |

## 视频辅导

在聊天请求中传入 `videoContext` 后，自动路由会优先选择 `video_tutor`：

```json
{
  "message": "这里为什么使用依赖注入？",
  "agent": "auto",
  "profile": {
    "id": "student-1",
    "displayName": "小明",
    "locale": "zh-CN"
  },
  "videoContext": {
    "title": "FastAPI 架构入门",
    "currentTimeSeconds": 75,
    "transcript": [
      {
        "startSeconds": 65,
        "endSeconds": 85,
        "text": "依赖注入把资源创建与业务处理分离，便于测试和替换。"
      }
    ]
  }
}
```

本地 Provider 会选择当前播放时间前后 60 秒内最接近的字幕，最多引用五段。
真实模型 Provider 也只把这些相关字幕发送给模型，减少无关上下文并约束回答依据。

## 验证

```powershell
python -m pytest
python -m compileall -q src
python -m pip wheel . --no-deps --no-build-isolation
```


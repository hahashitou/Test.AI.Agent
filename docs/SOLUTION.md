# AI.Agent.Course 完整解决方案

> 文档版本：1.0  
> 对应项目版本：0.1.0  
> 目标运行时：Python 3.11 及以上  
> 适用范围：从零搭建一个与 AI.Agent.Course 功能、分层和行为一致的教学型多 Agent 服务

## 1. 文档目标

本文档描述 AI.Agent.Course 的完整解决方案。按照本文档可以重新搭建一个具备以下能力的项目：

- 四个核心 Agent：学习教练、课程规划、内容总结和视频辅导。
- 自动意图路由和显式 Agent 选择。
- 多轮对话记忆和会话所有者校验。
- 普通 JSON、SSE 和 NDJSON 三种响应方式。
- 无密钥可运行的本地 Provider。
- 可切换的 OpenAI 兼容 Provider。
- 基于当前播放位置和时间戳字幕的视频问答。
- FastAPI 接口、Pydantic 类型模型和自动化测试。
- 可编译、可打包为 wheel、可独立部署。

本文档既是架构说明，也是复建规范。文中的接口名称、字段名称、路由顺序、错误语义和测试验收条件均应保持一致。

---

## 2. 设计背景

原始项目 LPE.Starfleet.AI.Agents 包含大量企业基础设施和专项能力，例如身份认证、Cosmos DB、后台任务、语音、评测、遥测及部署配置。AI.Agent.Course 保留其核心 Agent 主链路：

1. HTTP 接收请求。
2. Registry 解析 Agent。
3. Store 提供历史消息。
4. Orchestrator 组织一次执行。
5. Provider 产生回答。
6. Store 保存用户与助手消息。
7. API 返回普通或流式结果。

精简项目不直接依赖企业资源，因此本地安装后即可运行和测试。

### 2.1 设计原则

- **主链路清晰**：一次请求的执行顺序可以从 Orchestrator 直接读懂。
- **依赖可替换**：模型和存储均通过 Protocol 抽象。
- **默认可运行**：没有云账号和模型密钥时使用 LocalProvider。
- **错误显式**：未知 Agent、会话越权、缺少视频上下文和模型错误均有明确语义。
- **输入强校验**：空文本、非法时间范围和空字幕在 API 边界被拒绝。
- **视频回答有依据**：只把相关字幕交给视频 Agent，不使用整份无关字幕。
- **实现规模受控**：不引入消息队列、数据库或复杂 Agent SDK。

### 2.2 非目标

基础版本不实现：

- 企业单点登录或服务间认证。
- Cosmos DB、Redis 或其他持久化数据库。
- Celery、消息队列和后台作业。
- 视频下载、解码和转码。
- 自动语音识别和语音合成。
- 模型评测平台和复杂遥测。
- 多进程间共享的内存会话。

这些能力应在保持现有 Protocol 不变的前提下增量接入。

---

## 3. 功能范围

### 3.1 Agent 清单

| Agent | 名称 | 核心职责 | 输入特点 |
|---|---|---|---|
| 学习教练 | `coach` | 概念解释、答疑、实践建议 | 普通问题 |
| 课程规划 | `planner` | 目标拆解、阶段计划、完成标准 | 计划、课程、路线图 |
| 内容总结 | `summarizer` | 提炼关键点和行动建议 | 总结、摘要请求 |
| 视频辅导 | `video_tutor` | 基于时间戳字幕回答并引用时间范围 | `videoContext` |

每个 Agent 都包含：

- `name`：稳定的程序标识。
- `version`：当前为 `1.0`。
- `description`：展示给调用方的职责描述。
- `instructions`：真实模型使用的系统指令。

### 3.2 自动路由优先级

自动路由必须按照以下顺序执行：

1. `agent != "auto"`：直接查找显式指定的 Agent。
2. 请求包含 `videoContext`：选择 `video_tutor`。
3. 文本含视频、字幕、播放、`video`、`transcript` 或 `timestamp`：选择 `video_tutor`。
4. 文本含总结、摘要、概括、`summarize`、`summary` 或 `key points`：选择 `summarizer`。
5. 文本含计划、规划、课程、学习路径、`plan`、`roadmap` 或 `curriculum`：选择 `planner`。
6. 其他请求：选择 `coach`。

视频上下文优先于总结和规划关键词。例如，带有 `videoContext` 的“总结当前片段”仍由 `video_tutor` 处理，因为它需要遵守字幕依据和时间引用规则。

---

## 4. 技术选型

| 类别 | 技术 | 约束 |
|---|---|---|
| 语言 | Python | `>=3.11` |
| Web 框架 | FastAPI | `>=0.115,<1` |
| 数据模型 | Pydantic | `>=2.9,<3` |
| HTTP 客户端 | HTTPX | `>=0.27,<1` |
| ASGI Server | Uvicorn | `>=0.30,<1` |
| 测试 | Pytest | `>=8,<10` |
| 异步测试 | pytest-asyncio | `>=0.24,<2` |
| 构建 | setuptools + wheel | PEP 517 |
| 静态检查 | Ruff | 使用开发环境提供的版本 |

选择 FastAPI 和 Pydantic 的原因：

- API 契约直接由类型模型生成。
- 输入验证、别名和错误响应行为稳定。
- 原生支持异步接口和 StreamingResponse。
- 自动生成 OpenAPI 和 Swagger UI。

---

## 5. 项目目录

从空目录创建以下结构：

```text
AI.Agent.Course/
├─ pyproject.toml
├─ README.md
├─ docs/
│  └─ SOLUTION.md
├─ src/
│  └─ ai_agent_course/
│     ├─ __init__.py
│     ├─ agents.py
│     ├─ api.py
│     ├─ config.py
│     ├─ models.py
│     ├─ orchestration.py
│     ├─ providers.py
│     ├─ store.py
│     └─ streaming.py
└─ tests/
   ├─ test_api.py
   └─ test_orchestration.py
```

模块职责：

| 文件 | 职责 |
|---|---|
| `config.py` | 从环境变量构建不可变配置 |
| `models.py` | 所有公开请求、响应、会话和视频模型 |
| `agents.py` | Agent 定义、注册、查询和路由 |
| `store.py` | 会话存储协议和内存实现 |
| `providers.py` | 模型 Provider 协议、本地实现和 OpenAI 兼容实现 |
| `orchestration.py` | 一次 Agent 请求的完整业务流程 |
| `streaming.py` | StreamEvent 到 SSE/NDJSON 的序列化 |
| `api.py` | FastAPI 应用、路由和 HTTP 错误映射 |
| `test_api.py` | HTTP 契约与端到端主链路测试 |
| `test_orchestration.py` | 路由、Provider 配置和多轮会话测试 |

---

## 6. 总体架构

```mermaid
flowchart TD
    Client[Web / App / CLI] --> API[FastAPI API]
    API --> ORCH[Orchestrator]
    ORCH --> REG[AgentRegistry]
    ORCH --> STORE[ConversationStore]
    ORCH --> PROVIDER[ModelProvider]
    REG --> C[coach]
    REG --> P[planner]
    REG --> S[summarizer]
    REG --> V[video_tutor]
    STORE --> MEMORY[InMemoryConversationStore]
    PROVIDER --> LOCAL[LocalProvider]
    PROVIDER --> OPENAI[OpenAICompatibleProvider]
    API --> JSON[JSON Response]
    API --> SSE[SSE Stream]
    API --> NDJSON[NDJSON Stream]
```

### 6.1 依赖方向

依赖只能指向内层抽象：

```text
API -> Orchestrator -> Registry / Store Protocol / Provider Protocol
```

禁止：

- Provider 直接调用 API。
- Store 决定选择哪个 Agent。
- AgentRegistry 访问会话。
- LocalProvider 写入会话。
- API 重复实现编排流程。

### 6.2 普通请求时序

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Orchestrator
    participant Registry
    participant Store
    participant Provider

    Client->>API: POST /v1/chat
    API->>Orchestrator: chat(request)
    Orchestrator->>Registry: route(agent, message, hasVideo)
    Registry-->>Orchestrator: AgentDefinition
    Orchestrator->>Store: get_or_create(...)
    Store-->>Orchestrator: Conversation
    Orchestrator->>Store: append(user message)
    Orchestrator->>Provider: stream(agent, input, history, profile, video)
    Provider-->>Orchestrator: text chunks
    Orchestrator->>Store: append(assistant message)
    Orchestrator-->>API: ChatResponse
    API-->>Client: 200 JSON
```

历史消息必须在当前用户消息写入前复制。这样 Provider 收到的是“前一轮结束时”的历史，而当前输入通过独立的 `user_input` 参数传入，不会重复。

### 6.3 流式请求时序

流式请求使用同一套 `_prepare` 和 Provider，不得创建第二条业务路径：

1. 产生 `processing`。
2. 每个文本块产生 `content_text_delta`。
3. 完整回答写入会话。
4. 最后产生 `response_completed`。
5. 任意异常转为 `response_failed`。

---

## 7. 配置设计

在 `config.py` 中定义不可变、带 slots 的 dataclass：

```python
@dataclass(frozen=True, slots=True)
class Settings:
    provider: Literal["local", "openai"] = "local"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    request_timeout_seconds: float = 30.0
```

### 7.1 环境变量

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `AI_AGENT_PROVIDER` | `local` | `local` 或 `openai` |
| `OPENAI_API_KEY` | 无 | OpenAI Provider 必填 |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | OpenAI 兼容根地址 |
| `OPENAI_MODEL` | `gpt-4o-mini` | 模型部署名称 |
| `AI_AGENT_TIMEOUT_SECONDS` | `30` | HTTP 请求超时，必须大于 0 |

`Settings.from_env()` 必须：

- 去除 Provider 首尾空格并转为小写。
- 拒绝 `local`、`openai` 之外的值。
- 将超时解析为浮点数。
- 拒绝非数字和小于等于零的超时。
- 去除 `OPENAI_BASE_URL` 尾部 `/`。

不得在代码中写入密钥。

---

## 8. 数据模型

所有客户端字段使用 camelCase，Python 属性使用 snake_case，并通过 Pydantic alias 连接。

### 8.1 UserProfile

```text
id: string，必填，非空
displayName: string，默认 "Learner"
locale: string，默认 "zh-CN"
goals: string[]，默认 []
```

### 8.2 ChatRequest

```text
message: string，1..20000，去除首尾空白后不得为空
profile: UserProfile，必填
conversationId: string | null
agent: string，默认 "auto"
videoContext: VideoContext | null
```

### 8.3 视频模型

`TranscriptCue`：

```text
startSeconds: number，>= 0
endSeconds: number，> 0 且必须大于 startSeconds
text: string，1..5000，去除首尾空白后不得为空
```

`VideoContext`：

```text
title: string，1..500，去除首尾空白后不得为空
currentTimeSeconds: number，>= 0
transcript: TranscriptCue[]，1..10000
```

### 8.4 会话模型

`Message`：

```text
role: "user" | "assistant"
content: string
agent: string | null
createdAt: UTC datetime
```

`Conversation`：

```text
id: string
ownerId: string
title: string
messages: Message[]
createdAt: UTC datetime
updatedAt: UTC datetime
```

### 8.5 输出模型

`ChatResponse`：

```json
{
  "content": "回答内容",
  "conversationId": "会话 ID",
  "agent": "coach"
}
```

`SummaryResponse`：

```json
{
  "summary": "总结内容",
  "agent": "summarizer"
}
```

`StreamEvent` 的 `type` 只能为：

- `processing`
- `content_text_delta`
- `response_completed`
- `response_failed`

---

## 9. Agent Registry

### 9.1 AgentDefinition

在 `agents.py` 中使用：

```python
@dataclass(frozen=True, slots=True)
class AgentDefinition:
    name: str
    version: str
    description: str
    instructions: str
```

四个实例均使用版本 `1.0`。

### 9.2 Registry 行为

`AgentRegistry` 内部结构：

```python
self._agents = {agent.name: agent for agent in agents}
```

必须提供：

```python
get(name: str) -> AgentDefinition
list() -> list[AgentDefinition]
route(
    requested_agent: str,
    message: str,
    *,
    has_video_context: bool = False,
) -> AgentDefinition
```

行为约束：

- `get` 对名称去空格并转小写。
- 未注册名称抛出 `UnknownAgentError`。
- `list` 按 Agent 名称升序返回。
- `create_default_registry()` 注册四个核心 Agent。

---

## 10. 会话存储

### 10.1 ConversationStore Protocol

```python
class ConversationStore(Protocol):
    async def get_or_create(
        self,
        conversation_id: str | None,
        owner_id: str,
        title: str,
    ) -> Conversation: ...

    async def get(
        self,
        conversation_id: str,
        owner_id: str,
    ) -> Conversation: ...

    async def append(
        self,
        conversation_id: str,
        owner_id: str,
        message: Message,
    ) -> Conversation: ...

    async def delete(
        self,
        conversation_id: str,
        owner_id: str,
    ) -> None: ...
```

### 10.2 InMemoryConversationStore

内部成员：

```python
self._conversations: dict[str, Conversation] = {}
self._lock = asyncio.Lock()
```

实现规则：

- 新会话 ID 使用 `uuid4().hex`。
- 标题取第一条用户消息前 80 个字符。
- 所有读写操作放在同一个异步锁内。
- 返回会话时使用 `model_copy(deep=True)`，防止调用方修改内部状态。
- 每次 append 更新 `updated_at`。
- `get`、`append`、`delete` 均校验 `owner_id`。
- 不存在时抛出 `ConversationNotFoundError`。
- 所有者不匹配时抛出 `ConversationOwnershipError`。

### 10.3 生产替换

生产环境可实现 `SqlConversationStore`、`CosmosConversationStore` 或 `RedisConversationStore`。替换时必须保持：

- 同样的所有权校验。
- 同样的消息顺序。
- `get_or_create` 的并发原子性。
- `append` 不丢失并发消息。
- 返回模型仍为 `Conversation`。

---

## 11. Model Provider

### 11.1 Protocol

```python
class ModelProvider(Protocol):
    async def stream(
        self,
        agent: AgentDefinition,
        user_input: str,
        history: Sequence[Message],
        profile: UserProfile,
        video_context: VideoContext | None = None,
    ) -> AsyncIterator[str]: ...

    async def close(self) -> None: ...
```

即使 Provider 一次性取得完整模型回答，也必须按字符串块产出，以便普通和流式编排共享同一接口。

### 11.2 LocalProvider

LocalProvider 是确定性的离线实现，用于：

- 本地演示。
- 自动化测试。
- 无密钥构建验证。
- 验证路由和业务结构。

它不用于评估真实模型质量。

Agent 行为：

- `coach`：根据历史中的用户消息数显示当前学习轮次，给出学习方法和下一步。
- `planner`：输出目标、三个阶段和完成标准。
- `summarizer`：清理空白，按中英文句末标记切句，选前三句作为要点。
- `video_tutor`：选择相关字幕，输出视频标题、时间范围、字幕依据和边界说明。

输出按每 48 个字符切块：

```python
[text[index:index + 48] for index in range(0, len(text), 48)]
```

每个块之前执行 `await asyncio.sleep(0)`，让出事件循环。

### 11.3 OpenAICompatibleProvider

初始化时：

- `OPENAI_API_KEY` 缺失立即抛出 `ValueError`。
- 建立一个共享 `httpx.AsyncClient`。
- `base_url` 为配置值。
- 请求头为 `Authorization: Bearer <key>`。
- 超时来自配置。

调用：

```http
POST /chat/completions
Content-Type: application/json
Authorization: Bearer <key>
```

请求体：

```json
{
  "model": "gpt-4o-mini",
  "messages": [
    {
      "role": "system",
      "content": "Agent instructions + learner context"
    },
    {
      "role": "user",
      "content": "..."
    }
  ]
}
```

历史只发送最近 20 条消息。

响应从以下位置读取：

```text
choices[0].message.content
```

HTTP 错误、JSON 结构错误或空回答统一转为 `ProviderError`，不得伪造成功结果。

应用关闭时调用 `await client.aclose()`。

---

## 12. 视频辅导设计

### 12.1 选择算法

输入：

- 当前播放时间 `currentTimeSeconds`。
- 一个或多个带起止时间的字幕片段。

算法：

1. 计算每条字幕的中点：

   ```text
   midpoint = (startSeconds + endSeconds) / 2
   ```

2. 选择中点与当前时间距离不超过 60 秒的字幕。
3. 如果没有符合窗口的字幕，则使用全部字幕作为候选集。
4. 按中点与当前时间的绝对距离升序排序。
5. 取最接近的 5 条。
6. 将结果按 `startSeconds` 升序恢复播放顺序。

伪代码：

```python
nearby = [
    cue
    for cue in transcript
    if abs(midpoint(cue) - current_time) <= 60
]
candidates = nearby or transcript
closest = sorted(candidates, key=distance_to_current)[:5]
selected = sorted(closest, key=lambda cue: cue.start_seconds)
```

这个算法保证：

- 优先关注当前播放上下文。
- 不会因为一条很长字幕的尾部刚好进入窗口而选择过远内容。
- 当前时间超出字幕范围时仍能退化到最近片段。
- 模型上下文规模有确定上限。

### 12.2 时间格式

- 小于 1 小时：`MM:SS`
- 大于等于 1 小时：`HH:MM:SS`
- 计算时丢弃小数秒。

示例：

| 秒数 | 输出 |
|---:|---|
| 5 | `00:05` |
| 75 | `01:15` |
| 3665 | `01:01:05` |

### 12.3 本地回答格式

中文：

```markdown
## 基于视频的回答
视频：**FastAPI 架构入门**

相关片段：**[01:05-01:50]**

字幕内容表明：...

针对“...”，应以这个片段表达的内容为依据；如果问题需要片段之外的信息，当前字幕不足以确认。
```

英文使用相同结构的英文文案。

### 12.4 真实模型上下文

当存在 `videoContext` 时，OpenAI Provider 追加以下用户内容：

```text
Video: <title>
Current playback time: <timestamp>
Relevant transcript:
[start-end] cue text

Learner question: <question>
```

只发送选择算法返回的字幕，不发送全部字幕。

### 12.5 缺失上下文

如果最终选择的 Agent 是 `video_tutor`，但请求没有 `videoContext`，Orchestrator 必须在创建会话和写入消息之前抛出：

```text
VideoContextRequiredError
```

普通 HTTP 请求映射为状态码 `422`。这样无效请求不会留下空会话或只有用户消息的半成品会话。

---

## 13. Orchestrator

构造函数接收：

```python
Orchestrator(
    registry: AgentRegistry,
    store: ConversationStore,
    provider: ModelProvider,
)
```

### 13.1 `chat`

执行步骤：

1. `_prepare(request)`。
2. 调用 Provider 并收集所有文本块。
3. 拼接并去除首尾空白。
4. 空回答抛出 `ProviderError`。
5. 保存 assistant 消息。
6. 返回 `ChatResponse`。

### 13.2 `_prepare`

执行顺序不可改变：

1. Registry 路由。
2. 校验 `video_tutor` 是否有视频上下文。
3. Store 获取或创建会话。
4. 复制现有历史。
5. 保存当前 user 消息。
6. 返回会话 ID、Agent 和旧历史。

### 13.3 `stream`

`stream` 是异步生成器。正常事件顺序：

```text
processing
content_text_delta × N
response_completed
```

`response_completed.data`：

```json
{
  "conversationId": "...",
  "agent": "video_tutor"
}
```

异常事件：

```json
{
  "type": "response_failed",
  "data": {
    "code": "ExceptionClassName",
    "message": "明确错误信息"
  }
}
```

### 13.4 `summarize`

无会话总结接口：

- 固定使用 `summarizer`。
- 构造内部用户 `id="summary"`。
- 不读写 ConversationStore。
- Provider 空结果仍抛出 `ProviderError`。

---

## 14. Streaming 序列化

### 14.1 是否流式

仅当 `Accept` 包含以下任一值时启用：

- `text/event-stream`
- `application/x-ndjson`

其他情况返回普通 JSON。

### 14.2 SSE

每条事件格式：

```text
data: {"type":"content_text_delta","data":"文本"}

```

响应头：

```text
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no
```

### 14.3 NDJSON

每行一个完整 JSON 对象并以 `\n` 结尾：

```text
{"type":"processing","data":"..."}
{"type":"content_text_delta","data":"..."}
{"type":"response_completed","data":{"conversationId":"...","agent":"coach"}}
```

---

## 15. HTTP API

### 15.1 健康检查

```http
GET /health
```

响应：

```json
{
  "status": "healthy",
  "provider": "local"
}
```

### 15.2 Agent 清单

```http
GET /v1/agents
```

按名称升序返回：

```json
[
  {
    "name": "coach",
    "version": "1.0",
    "description": "..."
  },
  {
    "name": "planner",
    "version": "1.0",
    "description": "..."
  },
  {
    "name": "summarizer",
    "version": "1.0",
    "description": "..."
  },
  {
    "name": "video_tutor",
    "version": "1.0",
    "description": "..."
  }
]
```

### 15.3 普通聊天

```http
POST /v1/chat
Content-Type: application/json
```

请求：

```json
{
  "message": "请设计一个三周的 Agent 学习计划",
  "agent": "auto",
  "profile": {
    "id": "student-1",
    "displayName": "小明",
    "locale": "zh-CN",
    "goals": ["掌握 Agent 编排"]
  }
}
```

响应：

```json
{
  "content": "## 学习目标...",
  "conversationId": "生成的会话 ID",
  "agent": "planner"
}
```

继续对话时传回 `conversationId`。

### 15.4 视频聊天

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
      },
      {
        "startSeconds": 90,
        "endSeconds": 110,
        "text": "下一节将介绍异常处理。"
      }
    ]
  }
}
```

应返回：

- `agent` 为 `video_tutor`。
- 内容包含引用时间范围。
- 内容包含相关字幕。

### 15.5 内容总结

```http
POST /v1/summaries
Content-Type: application/json
```

```json
{
  "content": "需要总结的课程材料",
  "locale": "zh-CN"
}
```

### 15.6 获取会话

```http
GET /v1/conversations/{conversation_id}?userId=student-1
```

只有 ownerId 匹配时返回会话。

### 15.7 删除会话

```http
DELETE /v1/conversations/{conversation_id}?userId=student-1
```

成功返回 `204 No Content`。

---

## 16. HTTP 错误映射

| 异常 | HTTP 状态 | 说明 |
|---|---:|---|
| Pydantic 请求校验失败 | 422 | 字段缺失、空文本、非法字幕范围 |
| `UnknownAgentError` | 404 | 显式 Agent 不存在 |
| `ConversationNotFoundError` | 404 | 会话不存在 |
| `ConversationOwnershipError` | 403 | 用户不是会话所有者 |
| `VideoContextRequiredError` | 422 | 视频 Agent 缺少视频上下文 |
| `ProviderError` | 502 | 模型请求或模型输出失败 |

流式请求已经开始发送响应后不能再改变 HTTP 状态，因此异常通过 `response_failed` 事件返回。

---

## 17. FastAPI 应用装配

`create_app(settings: Settings | None = None) -> FastAPI` 必须在函数内部创建：

```python
registry = create_default_registry()
store = InMemoryConversationStore()
provider = create_provider(settings)
orchestrator = Orchestrator(registry, store, provider)
```

这样每次测试调用 `create_app` 都得到隔离的内存 Store。

使用 lifespan：

```python
@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await provider.close()
```

模块底部导出：

```python
app = create_app()
```

Uvicorn 使用 `ai_agent_course.api:app` 启动。

---

## 18. 从零搭建步骤

### 18.1 创建目录

```powershell
New-Item -ItemType Directory -Path "AI.Agent.Course"
Set-Location "AI.Agent.Course"
New-Item -ItemType Directory -Path "src\ai_agent_course"
New-Item -ItemType Directory -Path "tests"
New-Item -ItemType Directory -Path "docs"
```

### 18.2 创建 `pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "ai-agent-course"
version = "0.1.0"
description = "A compact, runnable multi-agent learning service"
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115,<1",
    "httpx>=0.27,<1",
    "pydantic>=2.9,<3",
    "uvicorn>=0.30,<1",
]

[project.optional-dependencies]
dev = [
    "pytest>=8,<10",
    "pytest-asyncio>=0.24,<2",
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
addopts = "-q"
asyncio_mode = "auto"
testpaths = ["tests"]
```

### 18.3 按依赖顺序实现

建议严格按以下顺序：

1. `models.py`
2. `config.py`
3. `agents.py`
4. `store.py`
5. `providers.py`
6. `orchestration.py`
7. `streaming.py`
8. `api.py`
9. `__init__.py`
10. 测试
11. README

这个顺序可以避免循环依赖。

### 18.4 创建虚拟环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

### 18.5 启动

```powershell
python -m uvicorn ai_agent_course.api:app --reload
```

访问：

- Swagger UI：`http://127.0.0.1:8000/docs`
- OpenAPI：`http://127.0.0.1:8000/openapi.json`
- 健康检查：`http://127.0.0.1:8000/health`

---

## 19. 测试方案

### 19.1 测试客户端

测试不启动真实端口，使用：

```python
transport = httpx.ASGITransport(app=app)
async with httpx.AsyncClient(
    transport=transport,
    base_url="http://test",
) as client:
    ...
```

每个测试应用使用 `Settings(provider="local")`，确保测试不依赖外部模型。

### 19.2 必需测试矩阵

| 测试 | 验收条件 |
|---|---|
| 健康检查 | 返回 `healthy` 和 `local` |
| Agent 清单 | 按顺序返回四个 Agent |
| Planner 自动路由 | “学习计划”选择 `planner` |
| Summarizer 自动路由 | “总结”选择 `summarizer` |
| Coach 默认路由 | 普通问题选择 `coach` |
| Video 自动路由 | 有 `videoContext` 选择 `video_tutor` |
| 视频时间引用 | 回答包含选择后的起止时间 |
| 视频字幕依据 | 回答包含相关字幕文本 |
| 缺失视频上下文 | 显式 `video_tutor` 返回 422 |
| 非法字幕范围 | `endSeconds <= startSeconds` 返回 422 |
| 会话持久到进程内存 | 一轮后可查询 user 和 assistant 两条消息 |
| 会话所有权 | 其他 userId 查询返回 403 |
| 多轮会话 | 两轮后共有四条消息 |
| NDJSON | 首事件 processing，末事件 completed |
| 无会话总结 | 返回核心要点且不创建会话 |
| 未知 Agent | 返回 404 |
| OpenAI 无密钥 | Provider 构造明确失败 |

### 19.3 视频基准用例

输入：

```text
currentTimeSeconds = 75

[0, 20]     本节介绍 API 的基本结构。
[65, 85]    依赖注入把资源创建与业务处理分离，便于测试和替换。
[90, 110]   下一节将介绍异常处理。
```

中点距离：

```text
10  -> 距离 65，排除
75  -> 距离 0，选择
100 -> 距离 25，选择
```

预期引用：

```text
[01:05-01:50]
```

### 19.4 验证命令

```powershell
python -m pytest
python -m compileall -q src
python -m ruff check src tests
python -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
```

全部成功才视为交付完成。

---

## 20. 构建与发布

### 20.1 wheel

```powershell
python -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
```

预期文件名：

```text
ai_agent_course-0.1.0-py3-none-any.whl
```

### 20.2 安装 wheel

```powershell
python -m pip install .\dist\ai_agent_course-0.1.0-py3-none-any.whl
python -m uvicorn ai_agent_course.api:app
```

### 20.3 容器化建议

基础 Dockerfile 可使用：

```dockerfile
FROM python:3.13-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install --no-cache-dir .

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "ai_agent_course.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

生产环境应：

- 固定依赖版本或使用锁文件。
- 以非 root 用户运行。
- 在反向代理配置流式响应不缓冲。
- 从 Secret Store 注入模型密钥。
- 增加请求大小和并发限制。

---

## 21. 安全与隐私

基础实现应遵守：

- 不记录 `OPENAI_API_KEY`。
- 不把异常转换成伪造的正常回答。
- 会话读取和删除始终校验 ownerId。
- 视频字幕可能包含个人信息，生产日志不得打印完整字幕。
- OpenAI Provider 只发送完成任务所需的最近历史和相关字幕。
- `profile.id` 只用于会话所有权，不应直接视为已认证身份。

生产化时必须将 `profile.id` 替换为认证中间件产生的可信用户 ID，不能信任客户端自行声明的值。

---

## 22. 可扩展点

### 22.1 新增 Agent

步骤：

1. 创建新的 `AgentDefinition`。
2. 加入 `create_default_registry()`。
3. 在 `route` 中增加明确且有顺序的判断。
4. 在 LocalProvider 增加确定性行为。
5. 为 OpenAI Provider 编写合适 instructions。
6. 更新 `/v1/agents` 测试。
7. 增加自动路由和显式调用测试。

### 22.2 持久化数据库

只替换 `ConversationStore` 实现，Orchestrator 和 API 不变。

### 22.3 真流式模型

当前 OpenAI Provider 获取完整回答后切块。升级为模型原生流式时：

- 保持 `AsyncIterator[str]` 不变。
- 将上游增量文本直接 yield。
- 上游失败抛出 `ProviderError`。
- 不在 Provider 内写会话。

### 22.4 字幕来源

可以新增独立的 TranscriptService：

```python
class TranscriptService(Protocol):
    async def get_transcript(self, video_id: str) -> list[TranscriptCue]: ...
```

但 API 内部最终仍应转换为 `VideoContext`，避免视频 Agent 依赖具体平台。

### 22.5 Quiz Agent

如需进一步接近原项目，可增加 `quiz`：

- 输入课程文本或视频字幕。
- 输出题目、选项、正确答案和解释。
- 不与 `video_tutor` 混合，保持单一职责。

---

## 23. 验收清单

复建项目必须满足：

### 结构

- [ ] 使用 `src` 布局。
- [ ] 包名为 `ai_agent_course`。
- [ ] API、编排、Provider、Store 和模型分层独立。

### Agent

- [ ] 注册 `coach`。
- [ ] 注册 `planner`。
- [ ] 注册 `summarizer`。
- [ ] 注册 `video_tutor`。
- [ ] `/v1/agents` 按名称排序。

### 会话

- [ ] 首次聊天自动创建会话。
- [ ] 后续请求可复用 `conversationId`。
- [ ] 每轮保存一条 user 和一条 assistant 消息。
- [ ] 非所有者无法读取或删除。

### 视频

- [ ] 支持时间戳字幕。
- [ ] 校验结束时间大于开始时间。
- [ ] 根据字幕中点选择 60 秒窗口。
- [ ] 最多使用五条字幕。
- [ ] 回答包含时间引用。
- [ ] 缺少上下文时明确失败。

### Provider

- [ ] LocalProvider 无密钥可运行。
- [ ] OpenAI Provider 缺少密钥时启动失败。
- [ ] Provider 错误不伪装成成功结果。
- [ ] 应用关闭时释放 HTTP 客户端。

### API

- [ ] JSON 聊天可用。
- [ ] SSE 可用。
- [ ] NDJSON 可用。
- [ ] 无会话总结可用。
- [ ] Swagger UI 可用。

### 质量

- [ ] 全部测试通过。
- [ ] Ruff 通过。
- [ ] `compileall` 通过。
- [ ] wheel 构建通过。

---

## 24. 源码对应关系

本文档对应的参考实现：

- [配置](../src/ai_agent_course/config.py)
- [数据模型](../src/ai_agent_course/models.py)
- [Agent Registry](../src/ai_agent_course/agents.py)
- [会话存储](../src/ai_agent_course/store.py)
- [模型 Provider](../src/ai_agent_course/providers.py)
- [编排器](../src/ai_agent_course/orchestration.py)
- [流式序列化](../src/ai_agent_course/streaming.py)
- [FastAPI 应用](../src/ai_agent_course/api.py)
- [API 测试](../tests/test_api.py)
- [编排测试](../tests/test_orchestration.py)
- [项目使用说明](../README.md)

如文档与实现出现差异，应先通过测试确认当前可观察行为，再同步修正文档和实现，避免只修改其中一方。


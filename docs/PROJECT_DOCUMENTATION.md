# AgentMusic 项目文档

## 概述

AgentMusic 是一个基于 AI Agent 的智能音乐助手，通过自然语言交互控制 Spotify 音乐播放、管理歌单、生成推荐、切换场景，同时提供情绪陪伴与音乐人格分析功能。

- **前端**: React 19 + TypeScript + Zustand + Vite
- **后端**: FastAPI (Python) + SQLAlchemy + SQLite
- **AI**: 智谱 GLM (z.ai SDK) 或基于规则的确定性规划器
- **实时通信**: WebSocket
- **音乐数据源**: Spotify Web API

---

## 功能清单

### 1. 智能 Agent 对话控制

| 功能 | 说明 |
|------|------|
| 自然语言指令 | 用户通过文字/语音输入，Agent 解析指令并执行音乐操作 |
| 智能规划 | 可选 GLM 大模型或规则引擎进行指令规划 |
| 对话上下文 | Agent 保留最近 10 条对话历史，理解多轮交互 |
| 对话历史持久化 | 每条消息自动保存至 SQLite，可查询历史会话 |
| 快捷预设 | 预设问题"你能为我做什么"、"介绍一下你自己"、"我想听周杰伦的《夜曲》" |
| 语音输入 | 支持 Web Speech API 语音听写 (中文) |

### 2. 音乐播放控制

| 功能 | API 端点 | 说明 |
|------|----------|------|
| 播放/暂停 | `POST /api/v1/playback/control` | 控制播放状态 |
| 上下曲 | `POST /api/v1/playback/control` | 切歌 |
| 进度跳转 | `POST /api/v1/playback/control` | 指定位置（毫秒） |
| 音量控制 | `POST /api/v1/playback/control` | 0-100% |
| 循环模式 | `POST /api/v1/playback/control` | off / track / context |
| 随机播放 | `POST /api/v1/playback/control` | 开关 |
| 播放状态 | `GET /api/v1/playback/state` | 当前播放信息 |
| 幂等性保护 | IdempotencyStore | 防止重复操作 |

### 3. 歌单管理

| 功能 | API 端点 | 说明 |
|------|----------|------|
| 获取歌单列表 | `GET /api/v1/playlists` | 分页获取用户歌单 |
| 获取歌单曲目 | `GET /api/v1/playlists/{id}/tracks` | 支持分页、虚拟滚动 |
| AI 生成歌单 | `POST /api/v1/playlist/generate` | 输入提示词自动生成歌单到 Spotify |

### 4. 推荐系统

| 功能 | API 端点 | 说明 |
|------|----------|------|
| 生成推荐 | `POST /api/v1/recommendations/generate` | 基于用户输入生成音乐推荐 |
| 推荐历史 | `GET /api/v1/recommendations/history` | 查看历史推荐记录 |
| 推荐详情 | `GET /api/v1/recommendations/history/{id}` | 单条推荐详情 |
| 手动创建推荐 | `POST /api/v1/recommendations/history` | 手动保存推荐记录 |

### 5. 场景模式

| 场景 | ID | 说明 |
|------|-----|------|
| 专注 | focus | Lo-fi、古典、氛围音乐，低能量 |
| 运动 | workout | 电子、嘻哈、摇滚，高能量 |
| 睡前 | sleep | 原声、钢琴、自然，极低能量 |
| 通勤 | commute | 流行、独立、R&B，中能量 |
| 雨天 | rainy | 后摇、钢琴、爵士，氛围感 |
| 疗愈 | healing | 温暖人声、民谣，治愈系 |

场景激活时会自动获取对应风格的音乐推荐并播放。

### 6. 音乐人格分析

| 功能 | API 端点 | 说明 |
|------|----------|------|
| 语种偏好 | `GET /api/v1/user/persona` | 中文/英文/其他比例 |
| 能量偏好 | `GET /api/v1/user/persona` | 轻柔/律动/激昂比例 |
| 7 天情绪曲线 | `GET /api/v1/user/persona` | 每日主导情绪与能量均值 |
| 不喜欢的类型 | `GET/PUT /api/v1/user/negative-preferences` | 管理负面偏好列表 |
| 探索率 | `GET /api/v1/user/persona` | 听歌多样性指标 |

### 7. 歌词语句显示

| 功能 | API 端点 | 说明 |
|------|----------|------|
| 同步歌词 | `GET /api/v1/lyrics/current` | 从 LRCLib 获取当前歌曲歌词 |
| 实时高亮 | WebSocket `lyrics.line_changed` | 实时推送当前歌词行 |

### 8. 每日/每周回顾

| 功能 | API 端点 | 说明 |
|------|----------|------|
| 每日回顾 | `GET /api/v1/review/daily` | 当日情绪时间线、主导情绪 |
| 每周回顾 | `GET /api/v1/review/weekly` | 周情绪曲线、最常听曲目、AI 摘要 |

### 9. 情绪陪伴模式

| 功能 | 说明 |
|------|------|
| 情感共情 | Agent 根据用户输入提供情感回应 (empathy) |
| 行为推荐 | 提供可点击的操作按钮 (如"立即播放"、"再轻一点") |
| 音乐推荐 | 结合情绪状态推荐合适的音乐 |

### 10. 对话历史 (新增)

| 功能 | API 端点 | 说明 |
|------|----------|------|
| 会话列表 | `GET /api/v1/agent/conversations` | 列出用户所有历史会话 |
| 会话消息 | `GET /api/v1/agent/conversations/{id}/messages` | 获取某次会话的全部消息 |
| 切换对话 | 前端侧 | 点击历史条目加载对应消息 |
| 新对话 | 前端侧 | 清空当前消息开始全新对话 |

### 11. 实时通信 (WebSocket)

| 事件类型 | 方向 | 说明 |
|----------|------|------|
| `agent.step` | 服务端→客户端 | Agent 执行工具的步骤信息 |
| `agent.final` | 服务端→客户端 | Agent 最终回复文本 |
| `playback.updated` | 服务端→客户端 | 播放状态变更推送 |
| `lyrics.line_changed` | 服务端→客户端 | 当前歌词行变更 |
| `subscribe` | 客户端→服务端 | 订阅频道 (playback, agent, lyrics) |
| `ping/pong` | 双向 | 心跳保活 |

---

## 系统架构

```
┌─────────────────────────────────────────────┐
│                Browser (React)               │
│  ┌─────────┐ ┌──────────┐ ┌──────────────┐  │
│  │ Chat UI  │ │ Sidebar  │ │ Bottom Player │  │
│  │ (Agent)  │ │ Tabs     │ │ (Playback)   │  │
│  └────┬─────┘ └────┬─────┘ └──────┬───────┘  │
│       │            │              │           │
│  ┌────┴────────────┴──────────────┴───────┐   │
│  │           Zustand Stores               │   │
│  └────────────────┬──────────────────────-─┘   │
│                   │ HTTP / WebSocket           │
└───────────────────┼───────────────────────────┘
                    │
┌───────────────────┼───────────────────────────┐
│     FastAPI Backend (uvicorn)                  │
│  ┌────────────────┴──────────────────────┐    │
│  │           API Router v1               │    │
│  │  /agent  /playback  /playlists        │    │
│  │  /scene  /user     /lyrics            │    │
│  │  /recommendations  /review            │    │
│  │  /auth   /debug    /ws                │    │
│  └────────────────┬──────────────────────┘    │
│                   │                            │
│  ┌────────────────┴──────────────────────┐    │
│  │         Service Layer                 │    │
│  │  Agent / Music / Scene / Persona      │    │
│  │  Recommendation / Review / Companion   │    │
│  └────────────────┬──────────────────────┘    │
│                   │                            │
│  ┌────────────────┴──────────────────────┐    │
│  │  Repositories (SQLAlchemy + SQLite)   │    │
│  └───────────────────────────────────────┘    │
│                   │                            │
│  ┌────────────────┴──────────────────────┐    │
│  │  External: Spotify API / GLM API      │    │
│  │  LRCLib / WebSocket Broadcast         │    │
│  └───────────────────────────────────────┘    │
└───────────────────────────────────────────────┘
```

### 目录结构

```
AgentMusic/
├── backend/
│   ├── app/
│   │   ├── api/v1/           # API 路由
│   │   ├── core/             # 配置、错误处理、日志
│   │   ├── db/               # 数据库模型、session、依赖
│   │   ├── modules/          # 业务逻辑
│   │   │   ├── agent/        # Agent 规划器 (GLM/规则)
│   │   │   ├── auth/         # Spotify OAuth
│   │   │   ├── companion/    # 情绪陪伴
│   │   │   ├── music/        # Spotify 音乐服务
│   │   │   └── ...           # 其他服务
│   │   └── repositories/     # 数据访问层
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── api/client.ts     # API 客户端
│   │   ├── stores/           # Zustand 状态管理
│   │   ├── realtime/         # WebSocket 客户端
│   │   ├── utils/            # 工具函数
│   │   └── App.tsx           # 主应用组件
│   └── tests/
└── docs/                     # 文档
```

---

## 数据库模型

| 表名 | 说明 | 关键字段 |
|------|------|----------|
| `sessions` | 用户会话 | id, user_id, started_at, ended_at |
| `chat_history` | 聊天记录 | id, session_id, role, content, created_at |
| `spotify_tokens` | Spotify OAuth Token | user_id, access_token, refresh_token, expires_at |
| `mood_logs` | 情绪日志 | user_id, session_id, mood_label, energy_level, scene_id |
| `recommendation_sets` | 推荐集 | user_id, session_id, recommendations_json |
| `user_preferences` | 用户偏好 | user_id, seed_artists_json, seed_genres_json, negative_preferences_json |

---

## API 参考

### 认证与会话

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/v1/auth/login` | 获取 Spotify 授权 URL |
| GET | `/api/v1/auth/callback` | OAuth 回调，设置 Cookie |
| GET | `/api/v1/me` | 获取当前用户信息 |

### Agent

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/v1/agent/command` | 发送 Agent 指令 |
| GET | `/api/v1/agent/conversations` | 历史会话列表 |
| GET | `/api/v1/agent/conversations/{id}/messages` | 会话消息详情 |

**`POST /api/v1/agent/command`** 请求体:
```json
{ "text": "播放周杰伦的夜曲", "mode": "default" }
```

**响应**:
```json
{
  "requestId": "uuid",
  "conversationId": "session-id",
  "status": "accepted",
  "finalText": "正在为您播放周杰伦的《夜曲》",
  "recommendations": [...]
}
```

### 播放控制

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/v1/playback/state` | 播放状态 |
| POST | `/api/v1/playback/control` | 控制播放 |
| GET | `/api/v1/queue` | 播放队列 |
| POST | `/api/v1/queue/items` | 添加到队列 |

### 歌单

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/v1/playlists` | 歌单列表 (支持 limit/offset) |
| GET | `/api/v1/playlists/{id}/tracks` | 歌单曲目 (支持 limit/offset) |
| POST | `/api/v1/playlist/generate` | AI 生成歌单 |

### 场景

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/v1/scene/activate` | 激活场景 (mode: replace/queue) |

### 推荐

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/v1/recommendations/generate` | 生成推荐 |
| GET | `/api/v1/recommendations/history` | 推荐历史 |
| GET | `/api/v1/recommendations/history/{id}` | 推荐详情 |

### 用户

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/v1/user/persona` | 音乐人格 |
| PUT | `/api/v1/user/negative-preferences` | 更新不喜欢列表 |

### 歌词

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/v1/lyrics/current` | 当前歌曲同步歌词 |

### 回顾

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/v1/review/daily` | 每日回顾 |
| GET | `/api/v1/review/weekly` | 每周回顾 |

### 调试

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/v1/debug/spotify-scopes` | 检查 Spotify 授权 scope |

### WebSocket

| 端点 | 说明 |
|------|------|
| `ws://host/ws` | 实时事件推送 |

---

## 前端组件架构

### 主布局

```
App.tsx
├── TopBar (Header)
│   ├── Brand Stack (Logo + Title)
│   ├── Account Button (Profile menu with recommendation history)
│   └── Spotify Connect Button
├── Workspace Grid
│   ├── Sidebar Panel
│   │   ├── TabRow (Playlists / Lyrics / History)
│   │   ├── Playlists Tab (Playlist list + Track drawer)
│   │   ├── Lyrics Tab (Live synced lyrics)
│   │   ├── History Tab (Conversation history list)
│   │   ├── Persona Panel (Music persona analysis)
│   │   └── Weekly Review Card
│   └── Chat Panel
│       ├── Scene Button Bar (6 mood scenes)
│       ├── Daily Review Banner
│       ├── Chat Log (Message list)
│       ├── Chat Input Row (Input + Mic + Send)
│       └── Chat Presets (Quick prompts + Generate playlist)
└── Bottom Player
    ├── Track Info (Cover + Name + Artist)
    └── Controls (Previous + Play/Pause + Next)
```

### 状态管理 (Zustand Store)

| Store | 状态 | 功能 |
|-------|------|------|
| `useAuthStore` | userId, token, status | 认证状态管理 |
| `useChatStore` | messages, conversations | 聊天消息、对话历史 |
| `usePlaybackStore` | currentTrack, isPlaying | 播放控制与状态 |
| `usePlaylistStore` | items, tracks | 歌单与曲目管理 |
| `useRecommendationStore` | items, historyItems | 推荐与历史 |
| `useSceneStore` | activeSceneId | 场景切换 |
| `usePersonaStore` | data, isPanelOpen | 音乐人格 |
| `useReviewStore` | daily, weekly | 每日/每周回顾 |
| `useLyricsStore` | lines, currentLineIndex | 歌词显示与高亮 |

---

## 环境变量

### 后端 (`backend/.env`)

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DATABASE_URL` | `sqlite:///./agentmusic.db` | 数据库连接 |
| `PORT` | `8000` | 服务端口 |
| `MUSIC_PROVIDER` | `spotify` | 音乐提供商 (spotify/mock) |
| `AGENT_PROVIDER` | `glm` | Agent 规划器 (glm/rule) |
| `SPOTIFY_CLIENT_ID` | - | Spotify 应用 ID |
| `SPOTIFY_CLIENT_SECRET` | - | Spotify 应用密钥 |
| `ZAI_API_KEY` | - | 智谱 AI API 密钥 |
| `LRCLIB_BASE_URL` | `https://lrclib.net` | 歌词来源 |

### 前端 (`frontend/.env`)

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `VITE_API_BASE_URL` | (空) | 后端 API 地址，留空使用 Vite 代理 |

---

## 开发指南

### 启动后端

```bash
cd backend
cp .env.example .env   # 编辑填入 SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET / ZAI_API_KEY
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

### 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端默认运行在 `http://localhost:5173`，自动代理 API 请求到后端 `localhost:8000`。

### 运行测试

```bash
# 后端
cd backend && source .venv/bin/activate && pytest

# 前端
cd frontend && npm test
```

---

## Agent 规划流程

```
用户输入 ──→ AgentCommandService.plan()
              │
              ├── 是否是元问题(help/介绍)? ──→ 直接返回回答，不执行 tool
              │
              ├── AGENT_PROVIDER=rule? ──→ DeterministicPlanner.plan()
              │                             正则匹配触发对应工具
              │
              └── AGENT_PROVIDER=glm? ──→ GLMPlanner.plan()
                                           调用 GLM 模型 → JSON 解析
                                           ├── 成功 → 返回工具列表
                                           ├── 429限流 → 重试(指数退避)
                                           └── 多次失败 → 回退到规则引擎
```

### 可用工具列表

| 工具名 | 功能 |
|--------|------|
| `next_track` | 下一曲 |
| `previous_track` | 上一曲 |
| `pause_playback` | 暂停 |
| `start_playback` | 开始播放 |
| `search_and_play_track` | 搜索并播放指定歌曲 |
| `get_user_playlists` | 获取用户歌单 |
| `generate_recommendations` | 生成推荐 |
| `save_recommendation_set` | 保存推荐集 |

---

## 授权与安全

- **会话管理**: 服务端通过 HTTP-Only Cookie (`agentmusic_session`) 标识用户会话
- **Spotify OAuth**: 标准 Authorization Code Flow，Token 加密存储在 SQLite
- **CORS**: 限制允许的来源（默认 localhost:5173）
- **幂等性**: 播放控制操作支持幂等性 Key，防止重复请求

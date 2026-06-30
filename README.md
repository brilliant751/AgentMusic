# AgentMusic 🎵

> 基于 AI Agent 的智能音乐助手 — 用自然语言控制你的 Spotify 音乐体验。

---

## 功能一览

- **🎤 AI Agent 对话控制** — 说"播放周杰伦的夜曲"或"来点轻松的音乐"，Agent 自动执行
- **🎮 6 种场景模式** — 专注、运动、睡前、通勤、雨天、疗愈，一键切换氛围音乐
- **📋 AI 生成歌单** — 输入提示词，自动在 Spotify 创建歌单
- **💡 智能推荐** — 基于你的输入和历史，生成个性化音乐推荐
- **📜 对话历史** — 所有对话持久化保存，随时回溯切换历史会话
- **🎭 音乐人格分析** — 语种偏好、能量偏好、情绪曲线、听歌探索率
- **📊 每日/每周回顾** — 情绪时间线、最常听曲目、AI 摘要
- **🎶 实时同步歌词** — 来自 LRCLib 的逐行歌词高亮
- **💬 情绪陪伴模式** — 情感共情 + 音乐行为推荐
- **🗣️ 语音输入** — 支持中文语音听写 (Web Speech API)
- **⚡ 实时推送** — WebSocket 实时同步播放状态和 Agent 输出

---

## 快速开始

### 前置条件

- Python >= 3.9
- Node.js >= 20
- Spotify Developer 应用 ([创建](https://developer.spotify.com/dashboard))
- 智谱 AI API Key (可选，可使用规则引擎替代)

### 1. 克隆并安装

```bash
git clone <repo-url> && cd AgentMusic

# 后端
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env

# 前端
cd ../frontend
npm install
cp .env.example .env
```

### 2. 配置环境变量

编辑 `backend/.env`，填入以下必填项:

```ini
SPOTIFY_CLIENT_ID=your_spotify_client_id
SPOTIFY_CLIENT_SECRET=your_spotify_client_secret
ZAI_API_KEY=your_zai_api_key          # 可选，不填则使用规则引擎
```

### 3. 启动

```bash
# 终端 1: 后端
cd backend && source .venv/bin/activate
uvicorn app.main:app --reload --port 8989

# 终端 2: 前端
cd frontend
npm run dev
```

打开浏览器访问 **http://localhost:5173**，点击 "Connect Spotify" 完成授权后即可使用。

---

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | React 19, TypeScript, Zustand, Vite |
| 后端 | FastAPI, SQLAlchemy, SQLite, uvicorn |
| AI | 智谱 GLM (z.ai SDK) / 规则引擎 |
| 实时 | WebSocket |
| 音乐 | Spotify Web API / LRCLib |
| 语音 | Web Speech API |

---

## 项目结构

```
AgentMusic/
├── backend/                # FastAPI 后端服务
│   ├── app/
│   │   ├── api/v1/         # REST API 路由 (18 个端点)
│   │   ├── core/           # 配置、日志、错误处理
│   │   ├── db/             # SQLite 数据库 (6 张表)
│   │   ├── modules/        # 业务逻辑 (Agent/Music/Scene/...)
│   │   └── repositories/   # 数据访问层
│   └── tests/              # Pytest 测试
├── frontend/               # React 前端应用
│   ├── src/
│   │   ├── api/            # HTTP 客户端
│   │   ├── stores/         # Zustand 状态管理 (9 stores)
│   │   ├── realtime/       # WebSocket 客户端
│   │   ├── utils/          # 语音听写工具
│   │   └── App.tsx         # 主应用组件
│   └── tests/              # Vitest + Playwright 测试
├── docs/                   # 项目文档
│   ├── PROJECT_DOCUMENTATION.md  # 完整文档
│   └── superpowers/        # 设计文档
└── README.md               # 本文件
```

---

## API 端点

| 路径 | 说明 |
|------|------|
| `POST /api/v1/agent/command` | 发送 Agent 指令 |
| `GET /api/v1/agent/conversations` | 历史会话列表 |
| `GET /api/v1/agent/conversations/{id}/messages` | 会话消息 |
| `GET/POST /api/v1/playback/control` | 播放控制 |
| `GET /api/v1/playlists` | 歌单列表 |
| `GET /api/v1/playlists/{id}/tracks` | 歌单曲目 |
| `POST /api/v1/playlist/generate` | AI 生成歌单 |
| `POST /api/v1/scene/activate` | 激活场景 |
| `POST /api/v1/recommendations/generate` | 生成推荐 |
| `GET /api/v1/user/persona` | 音乐人格 |
| `GET /api/v1/lyrics/current` | 同步歌词 |
| `GET /api/v1/review/daily` | 每日回顾 |
| `GET /ws` | WebSocket 实时推送 |

详细 API 文档见 [docs/PROJECT_DOCUMENTATION.md](docs/PROJECT_DOCUMENTATION.md)。

---

## 使用示例

### 对话式控制

```
你: 播放周杰伦的夜曲
Agent: 正在搜索并播放周杰伦的《夜曲》...

你: 来点适合运动的音乐
Agent: 已切换到运动场景，为你推荐高能量曲目...

你: 帮我生成一个周末放松的歌单
Agent: ✅ 歌单已创建：周末放松精选 (打开 Spotify 查看)
```

### 场景切换

点击顶部场景按钮可快速切换音乐氛围，每个场景预设了不同的能量、BPM 和风格参数。

---

## 运行测试

```bash
# 后端测试
cd backend && source .venv/bin/activate && pytest

# 前端单元测试
cd frontend && npm test

# E2E 测试
cd frontend && npm run test:e2e
```

---

## 许可证

MIT

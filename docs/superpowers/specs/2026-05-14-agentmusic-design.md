# AgentMusic Design Spec

**Date:** 2026-05-14  
**Status:** Approved in-session (pending final file review)  
**Scope:** MVP 完整技术路线与开发规格

## 1. 已确认决策
1. 后端：FastAPI + Python + Semantic Kernel
2. 前端状态管理：Zustand
3. Spotify 授权：后端统一持有与刷新 token
4. 存储：SQLite（MVP）
5. 实时通道：WebSocket
6. 语音：MVP 支持 Web Speech API 基础听写
7. 歌词：MVP 仅可滚动歌词 + 当前行高亮
8. 模型服务：默认 GLM 标准 SDK
9. 会话鉴权：HttpOnly Cookie + 后端 Session
10. 部署：单机（前后端 + SQLite 同机）
11. 前端基线：复用 spotify-web-player 二开
12. 总体路线：路线 A（单体 FastAPI + WebSocket + SQLite + GLM）

## 2. 系统架构与模块边界
### 2.1 总体架构
采用单体后端：React(spotify-web-player 二开) + FastAPI + WebSocket + SQLite + GLM SDK。

### 2.2 后端模块
1. `auth` 模块
- Spotify OAuth(PKCE)回调
- token 落库与刷新
- HttpOnly Cookie + Session 维护

2. `agent` 模块
- 自然语言理解与工具编排（Semantic Kernel + GLM）
- 只允许白名单工具调用
- 输出结构化 actions

3. `music` 模块
- Spotify API 封装（搜索、控播、队列、状态）
- 重试、限流、错误映射

4. `realtime` 模块
- WebSocket 推送：agent 状态、播放状态、歌词行更新

### 2.3 数据存储（SQLite）
- `sessions`
- `spotify_tokens`
- `chat_history`
- `recommendation_sets`
- `user_preferences`

## 3. API 与事件契约
### 3.1 REST（/api/v1）
1. `POST /auth/login` -> 返回 `authorizeUrl`
2. `GET /auth/callback` -> 建立会话并重定向
3. `GET /me` -> 当前用户与授权状态
4. `POST /agent/command` -> 聊天命令执行
5. `GET /playback/state` -> 当前播放状态
6. `POST /playback/control` -> 统一控播入口
7. `GET /queue`
8. `POST /queue/items`
9. `DELETE /queue/items/{queueItemId}`
10. `DELETE /queue/items`
11. `GET /recommendations/history`
12. `POST /recommendations/history`
13. `GET /recommendations/history/{id}`
14. `GET /lyrics/current`

### 3.2 统一错误结构
```json
{
  "error": {
    "code": "SPOTIFY_SCOPE_MISSING",
    "message": "Missing required scope: user-modify-playback-state",
    "requestId": "req_abc"
  }
}
```

### 3.3 WebSocket（/ws）
客户端订阅：
```json
{ "type":"subscribe", "channels":["playback","agent","lyrics"] }
```

服务端事件：
- `playback.updated`
- `agent.step`
- `agent.final`
- `lyrics.line_changed`
- `system.error`

## 4. Agent 工具规范
### 4.1 白名单工具
- `search_tracks`
- `start_playback`
- `pause_playback`
- `next_track`
- `previous_track`
- `seek_position`
- `set_volume`
- `set_repeat_mode`
- `set_shuffle`
- `get_queue`
- `add_to_queue`
- `remove_queue_item`
- `clear_queue`
- `generate_recommendations`
- `save_recommendation_set`
- `load_recommendation_history`

### 4.2 执行规则
1. 工具调用前参数校验
2. 写操作幂等与防抖
3. scope 缺失直接返回可执行引导
4. 搜索失败返回替代建议
5. 全链路可观测日志（toolName/latency/result/errorCode/requestId）

## 5. 前端开发规格
### 5.1 页面结构
1. `RecommendationHistoryPanel`（左栏）
2. `ChatAndPlaylistPanel`（中区）
3. `NowPlayingDetailPanel`（右栏）
4. `PlaybackControlBar`（底栏）

### 5.2 Zustand Store
- `useAuthStore`
- `usePlaybackStore`
- `useChatStore`
- `useRecommendationStore`
- `useLyricsStore`

### 5.3 关键交互
1. 聊天发送 -> REST + WS 状态流
2. 控播动作 -> 统一 `sendControl`
3. 进度拖动 -> 结束时提交 seek，失败回滚
4. 歌词高亮 -> `lyrics.line_changed` 驱动
5. 错误提示 -> 统一 toast

### 5.4 语音（MVP）
- 仅听写输入
- 不做播报、唤醒、打断
- 浏览器不支持时隐藏麦克风并降级文本输入

## 6. 测试规格与发布验收
### 6.1 测试分层
1. 后端单测：参数校验、错误映射、鉴权刷新
2. 后端集成：agent 闭环、控播闭环、历史存储闭环
3. 前端单测：store actions、关键组件交互
4. E2E：登录播放、聊天下一首、推荐历史回看

### 6.2 DoD
1. P1 功能全部可演示
2. 语音听写可用或有降级
3. 连续 30 次控播无崩溃
4. WebSocket 30 分钟稳定
5. 指标达标：
- 命令到首个 `agent.step` < 1.5s (P95)
- 控播到 UI 更新 < 500ms (P95)
- 首屏可交互 < 3s
6. 后端关键 API 覆盖率 >= 70%
7. 至少 3 条 E2E 全通过

## 7. 第三方文档校验记录（Context7）
1. `libraryId=/websites/developer_spotify_web-api`
- 关键词：PKCE、playback scopes、queue/play/pause
- 结论：控播需 `user-modify-playback-state`；Web Playback 关联 `streaming`（Premium）

2. `libraryId=/microsoft/semantic-kernel`
- 关键词：function calling、planner migration、plugins/memory
- 结论：优先 function-calling 自动编排，旧 stepwise/sequential 作为历史方案

3. `libraryId=/fastapi/fastapi/0.128.0`
- 关键词：uvicorn、CORS、APIRouter
- 结论：采用官方推荐运行和模块化方式

## 8. 非目标（MVP 不做）
1. 逐词级歌词高亮
2. 完整语音对话（播报/唤醒/打断）
3. 分布式部署与微服务拆分

## 9. 后续迁移边界约定
虽然 MVP 采用单体，以下边界保持稳定，便于后续拆分：
1. `agent` 与 `music` 之间通过明确 service 接口通信
2. WebSocket 事件 schema 向后兼容
3. 数据层通过 repository 抽象，后续可从 SQLite 平滑迁移

# AgentMusic 第二轮功能设计规格（技术债 + 场景闭环 + 人格编辑 + 播放列表共创）

**日期：** 2026-06-13  
**阶段：** Brainstorming 产出 Spec（已确认范围）  
**范围：** 4 项独立工作

---

## 1. 🏗️ 技术债清理（DB session 复用 + SQLite 并发）

### 1.1 背景

当前每个路由处理器都调用 `create_session_factory()` 创建一个新的 Engine + Sessionmaker，导致：
- 每次请求创建新的 SQLite 连接，浪费资源
- 无法配置连接参数
- 代码重复严重

### 1.2 改动方案

#### 1.2.1 `backend/app/db/session.py`

在 `create_engine` 中增加 SQLite 并发参数：

```python
def create_sqlite_engine(database_url: str = "sqlite:///./agentmusic.db") -> Engine:
    return create_engine(
        database_url,
        future=True,
        connect_args={"check_same_thread": False, "timeout": 30},
    )
```

#### 1.2.2 新增 `backend/app/db/dependencies.py`

创建 FastAPI 依赖注入，全局共享一个 Session 工厂：

```python
from __future__ import annotations

from fastapi import Request
from sqlalchemy.orm import Session

from app.db.session import create_session_factory

# 在 app/main.py 启动时设置
_session_factory = None

def init_session_factory(database_url: str) -> None:
    global _session_factory
    _session_factory = create_session_factory(database_url)

def get_db(request: Request) -> Session:
    if _session_factory is None:
        raise RuntimeError("Session factory not initialized")
    with _session_factory() as session:
        yield session
```

#### 1.2.3 `backend/app/main.py`

启动时初始化 Session 工厂：

```python
from app.db.dependencies import init_session_factory
# ...
settings = get_settings()
init_session_factory(settings.database_url)
engine = create_sqlite_engine(settings.database_url)
# ...
```

#### 1.2.4 各路由文件替换

涉及 7 个文件，将：

```python
# 旧的
session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
with session_factory() as db:
    repo = XXXRepository(db)
```

替换为：

```python
db: Session = Depends(get_db)
repo = XXXRepository(db)
```

涉及文件：
- `api/v1/scene.py` — `activate()` 中的 mood_log 写入
- `api/v1/persona.py` — `get_persona()` 和 `update_negative_preferences()`
- `api/v1/review.py` — `get_daily()` 和 `get_weekly()`
- `api/v1/agent.py` — `command()` 中的 DB 操作  
- `api/v1/auth.py` — `callback()`
- `api/v1/recommendations.py` — generate/list/create/history
- `api/v1/debug.py` — `scopes()`

---

## 2. 🔄 场景按钮播放闭环

### 2.1 当前状态

`POST /api/v1/scene/activate` 返回 tracks 列表，前端只点亮按钮，不播放。

### 2.2 改动方案

修改 `frontend/src/stores/useSceneStore.ts` 中的 `activateScene` 方法，在场景激活成功后自动调用播放控制 API。

新增 play mode 支持：

| mode | 行为 |
|------|------|
| `replace` | 替换当前播放 → 立即播放第一首 |
| `queue` | 将全部 track 加入队列末尾 |

前端在点击场景按钮时可选 mode（默认 replace）。

```typescript
activateScene: async (sceneId: string, mode: 'replace' | 'queue' = 'replace') => {
    set({ isLoading: true, error: null })
    try {
      const result = await apiClient.activateScene(sceneId, mode)
      if (mode === 'replace' && result.tracks.length > 0) {
        await apiClient.sendPlaybackControl('play', {
          uris: result.tracks.map(t => t.uri ?? `spotify:track:${t.id}`),
        })
      }
      if (mode === 'queue' && result.tracks.length > 0) {
        for (const track of result.tracks) {
          await apiClient.sendPlaybackControl('play', {
            uris: [track.uri ?? `spotify:track:${track.id}`],
            // Note: use add_to_queue equivalent
          })
        }
      }
      set({ activeSceneId: sceneId, isLoading: false, error: null })
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to activate scene',
      })
    }
  },
```

前端 UI 在点击场景按钮后，按 mode 串联场景激活→播放动作，显示统一的 loading 状态。

---

## 3. ✏️ 音乐人格可编辑（负向偏好）

### 3.1 当前状态

侧边栏"我的音乐人格"面板的"⛔ 不喜欢"区域只读展示，已有后端 API `PUT /api/v1/user/negative-preferences`。

### 3.2 前端 UI 变更

在 `App.tsx` 的 persona 面板中，为负向偏好区域增加：

1. 每个标签右侧保持 ✕ 删除按钮（已有）
2. 底部增加输入框 + 添加按钮
3. 输入文字后点"添加"→ 调 `personaUpdateNeg([...existing, newItem])`

```tsx
{/* 负向偏好编辑 */}
{personaData.negative_preferences.length > 0 && (
  <div className="persona-section">
    <div className="persona-section-title">⛔ 不喜欢</div>
    {personaData.negative_preferences.map((item, i) => (
      <div key={i} className="persona-negative-item">
        <span>{item}</span>
        <button onClick={async () => {
          const updated = personaData.negative_preferences.filter((_, idx) => idx !== i)
          await personaUpdateNeg(updated)
        }}>✕</button>
      </div>
    ))}
  </div>
)}
<div className="persona-section">
  <div className="persona-add-negative" style={{ display: 'flex', gap: 6 }}>
    <input
      type="text"
      placeholder="输入不喜欢的类型..."
      value={newNegativePref}
      onChange={(e) => setNewNegativePref(e.target.value)}
      style={{ flex: 1, fontSize: 12, padding: '4px 8px' }}
    />
    <button
      style={{ padding: '4px 10px', fontSize: 12, background: '#7c5cfc' }}
      disabled={!newNegativePref.trim()}
      onClick={async () => {
        const updated = [...(personaData?.negative_preferences ?? []), newNegativePref.trim()]
        await personaUpdateNeg(updated)
        setNewNegativePref('')
      }}
    >
      添加
    </button>
  </div>
</div>
```

新增一个 `useState` 管理输入框文本。

### 3.3 CSS 新增

```css
.persona-add-negative input {
  border-radius: 6px;
  border: 1px solid #3a3a3a;
  background: #1a1a1a;
  color: #eaeaea;
}
```

---

## 4. 🎵 播放列表共创

### 4.1 功能描述

用户输入主题/场景描述，AI 自动搜索曲目、生成列表名、调用 Spotify API 创建播放列表，返回链接。

### 4.2 新增 API

**`POST /api/v1/playlist/generate`**

请求：
```json
{
  "prompt": "周末早晨的爵士",
  "count": 12
}
```

响应：
```json
{
  "playlist_id": "4kQxH8TfeH...",
  "name": "慵懒周末爵士早晨",
  "description": "AI 根据你的要求生成的周末早晨爵士精选",
  "uri": "spotify:playlist:4kQxH8TfeH...",
  "external_url": "https://open.spotify.com/playlist/4kQxH8TfeH...",
  "tracks_count": 12
}
```

### 4.3 后端实现

**新增文件：** `backend/app/modules/playlist_service.py`

```python
class PlaylistService:
    def generate(self, user_id: str, prompt: str, count: int = 12) -> dict:
        # 1. 获取有效的 Spotify access token
        access_token = get_valid_access_token(user_id)
        
        # 2. 用 prompt 搜索曲目
        tracks = self._search_tracks(access_token, prompt, count)
        
        # 3. LLM 生成列表名 + 描述 (调用 GLM)
        name, description = self._generate_name_and_description(prompt)
        
        # 4. 调用 Spotify API 创建播放列表
        playlist = self._create_spotify_playlist(access_token, name, description)
        
        # 5. 将曲目添加到播放列表
        track_uris = [t["uri"] for t in tracks]
        self._add_tracks_to_playlist(access_token, playlist["id"], track_uris)
        
        return {
            "playlist_id": playlist["id"],
            "name": name,
            "description": description,
            "uri": playlist["uri"],
            "external_url": playlist["external_urls"]["spotify"],
            "tracks_count": len(tracks),
        }
```

**新增文件：** `backend/app/api/v1/playlist_generator.py`

```python
router = APIRouter(prefix="/playlist", tags=["playlist"])

class PlaylistGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=500)
    count: int = Field(default=12, ge=1, le=50)

@router.post("/generate")
def generate(payload: PlaylistGenerateRequest, request: Request) -> dict:
    session = require_session(request)
    return playlist_service.generate(
        user_id=session.user_id,
        prompt=payload.prompt,
        count=payload.count,
    )
```

**Spotify API 调用：**
- 搜索曲目：`GET /search?q={prompt}&type=track&limit={count}`
- 创建播放列表：`POST /users/{user_id}/playlists` (需 scope: `playlist-modify-public` 或 `playlist-modify-private`)
- 添加曲目：`POST /playlists/{playlist_id}/tracks`

### 4.4 LLM 名称生成

调用 GLM 的简化 prompt：

```
你是一个音乐播放列表命名专家。根据用户描述的主题，生成：
1. 一个中文列表名（4-10字，有品味）
2. 一句中文描述（10-20字）

用户主题：{prompt}

输出格式：JSON
{ "name": "...", "description": "..." }
```

### 4.5 前端 UI

**新增：** 聊天输入框旁增加"生成歌单"按钮：

```
[Ask for playback control, playlists, or recommendations...] [Mic] [Send] [生成歌单]
```

点击"生成歌单"→ 弹出输入 prompt 的轻量对话框 → 调 API → 成功后显示歌单链接+跳转按钮。

---

## 5. 实现顺序

| 顺序 | 项 | 涉及文件数 | 估时 |
|------|-----|-----------|------|
| 1 | 技术债清理 | 9 files | 1 天 |
| 2 | 场景按钮闭环 | 1 file | 0.5 天 |
| 3 | 人格可编辑 | 1 file | 0.5 天 |
| 4 | 播放列表共创 | 4-5 files | 2 天 |

---

## 6. 不包含在本轮的范围

- 语音对话升级（TTS）
- 多 LLM 提供商切换
- 回访"延续上次状态"
- Spotify Connect 设备切换
- AI DJ 解说模式
- 多平台适配

# AgentMusic 一期功能设计规格（场景按钮 + 人格画像 + 情绪回顾）

**日期：** 2026-05-24
**阶段：** Brainstorming 产出 Spec（已确认方案）
**范围：** 一期 3 个功能（场景按钮 / 人格画像 / 情绪回顾）
**二期规划范围：** 语音对话升级 + 多 LLM 提供商切换（另行 Spec）

---

## 1. 功能总览

| # | 功能 | 投入 | 核心价值 |
|---|------|------|---------|
| 1 | 🌙 "此刻氛围"场景按钮 | 小 | 降低输入摩擦，一键触发场景化推荐 |
| 2 | 🎭 音乐人格画像可视化 | 中 | 提升信任感与掌控感，让记忆透明 |
| 3 | 📊 音乐情绪回顾（日报+周报） | 中 | 回访 hook，促进留存与分享 |

### 1.1 功能间数据流

```
场景按钮 → 产生 mood_logs → 人格画像消费 mood_logs
                        ↘ 周报消费 mood_logs + 推荐历史 + chat_history
```

三个功能共享新建的 `mood_logs` 表作为核心数据纽带。

---

## 2. "此刻氛围"场景按钮

### 2.1 API 设计

**新增端点：** `POST /api/v1/scene/activate`

请求：
```json
{
  "scene_id": "focus",
  "mode": "replace"    // "replace" 替换当前播放 | "queue" 加入队列
}
```

响应：
```json
{
  "scene": "focus",
  "label": "专注",
  "tracks": [
    { "id": "...", "name": "...", "artist": "...", "uri": "..." }
  ],
  "ambient": true,
  "started_at": "2026-05-24T10:00:00Z"
}
```

### 2.2 场景定义表

| scene_id | 中文名 | 能量值 | BPM 范围 | 风格标签 | 白噪音 |
|----------|--------|--------|----------|---------|--------|
| `focus` | 专注 | 2-4 | 60-80 | lofi, classical, ambient, instrumental | ✅ 雨声/白噪音 |
| `workout` | 运动 | 8-10 | 120-160 | electronic, hip-hop, rock, high-energy | ❌ |
| `sleep` | 睡前 | 1-2 | 50-70 | acoustic, piano, ambient, nature | ✅ 篝火/海浪 |
| `commute` | 通勤 | 5-7 | 90-120 | pop, indie, R&B, mid-energy | ❌ |
| `rainy` | 雨天 | 2-4 | 60-90 | post-rock, piano, jazz, atmospheric | ✅ 雨声 |
| `healing` | 疗愈 | 3-5 | 65-85 | vocal, warm-acoustic, folk,治愈向 | ❌ |

### 2.3 后端逻辑

1. 接收 `scene_id`
2. 根据场景参数 + 用户偏好（从 user_preferences 读取）构造推荐种子
3. 调用 Spotify 推荐 API 或搜索回退
4. 如果是 `focus`/`sleep`/`rainy` 等带 ambient 的场景，返回 `ambient: true`，前端混合播放白噪音音频
5. 记录一条 `mood_logs`（`source=scene`）
6. 通过 WS 推送播放更新

### 2.4 前端实现

- 在聊天输入框上方新增一行场景按钮（6 个，带 emoji + 文字）
- 点击后按钮显示加载态
- 响应返回后自动播放（`mode=replace`）或加入队列（`mode=queue`）
- 当前激活的场景按钮高亮

---

## 3. 音乐人格画像

### 3.1 展示维度

| 维度 | 数据源 | 展示形式 |
|------|--------|---------|
| 语种偏好 | 推荐历史 + chat_history 统计 | 标签云（如 华语 68%） |
| 能量倾向 | mood_logs 聚合 | 三条能量条（轻柔/律动/激昂） |
| 负向偏好 | user_preferences 负向字段 | 列表 + 删除按钮 |
| 近 7 天情绪时间线 | mood_logs 按天聚合 | 折线/柱状图 |
| 探索度 | 推荐历史中从未听过的曲目比例 | 百分比 + 描述 |
| 周对比 | 本周 vs 上周各维度变化 | 箭头 + 数值变化 |

### 3.2 新增/修改 API

**GET `/api/v1/user/persona`** — 获取完整画像数据
```json
{
  "language_breakdown": { "chinese": 0.68, "english": 0.25, "japanese": 0.07 },
  "energy_profile": { "gentle": 70, "rhythmic": 40, "intense": 25 },
  "negative_preferences": ["重金属", "死亡说唱"],
  "mood_timeline_7d": [
    { "date": "2026-05-18", "primary_mood": "relaxed", "energy_avg": 4 },
    { "date": "2026-05-19", "primary_mood": "focused", "energy_avg": 6 }
  ],
  "exploration_rate": 0.35,
  "weekly_delta": { "energy": "+5%", "exploration": "-2%", "mood_stability": "+8%" }
}
```

**PUT `/api/v1/user/negative-preferences`** — 更新负向偏好
```json
{ "items": ["重金属", "死亡说唱", "过于嘈杂的电音"] }
```

### 3.3 前端实现

- 在左栏（sidebar-panel）新增"我的音乐人格"面板，位于推荐历史下方
- 使用渐变色卡片风格，与当前设计语言一致
- 负向偏好旁显示编辑/删除按钮
- 能量条使用渐变填充条
- 情绪时间线使用柱状图（轻量 CSS 实现，无需引入图表库）

---

## 4. 音乐情绪回顾（日报 + 周报）

### 4.1 日报

- 每天第一次打开时，在聊天面板顶部或侧边展示"今日情绪简图"
- 内容：今日情绪能量曲线（来自 mood_logs）+ 最高频情绪标签
- 点击可展开查看详情

### 4.2 周报

- 每周一用户首次打开时自动触发生成，存入 `weekly_reports` 表（可选缓存）或每次查询时实时聚合
- 用户也可通过"我的音乐人格"面板中的入口手动触发刷新
- 内容结构：
  1. **情绪能量曲线** — 7 天柱状图，标注每日最高频情绪
  2. **本周 Top 3 歌曲** — 播放次数最多的 3 首歌
  3. **本周最佳推荐** — AI 精选一条"最懂你"的推荐记录，含上下文回放
  4. **AI 一句话总结** — LLM 根据 mood_logs + 播放历史生成的拟人化总结

### 4.3 新增 API

**GET `/api/v1/review/daily`** — 获取今日简图
```json
{
  "date": "2026-05-24",
  "mood_timeline": [
    { "hour": 9, "mood": "focused", "energy": 6 },
    { "hour": 14, "mood": "relaxed", "energy": 4 }
  ],
  "primary_mood": "focused"
}
```

**GET `/api/v1/review/weekly`** — 获取本周报（若周一自动生成则可直接返回）
```json
{
  "week_start": "2026-05-18",
  "week_end": "2026-05-24",
  "energy_curve": [ ... ],
  "top_tracks": [
    { "name": "...", "artist": "...", "play_count": 12 }
  ],
  "best_recommendation": {
    "date": "2026-05-19",
    "user_text": "压力大但不想太丧",
    "ai_reply": "...",
    "track": { "name": "...", "artist": "..." }
  },
  "ai_summary": "这周你的听歌像个小山丘——周二最嗨，周五收成温柔乡。"
}
```

---

## 5. 数据层变更

### 5.1 新建 `mood_logs` 表

```sql
CREATE TABLE mood_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    mood_label TEXT,
    energy_level INTEGER CHECK(energy_level BETWEEN 1 AND 10),
    scene_id TEXT,
    source TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX ix_mood_logs_user_id ON mood_logs(user_id);
CREATE INDEX ix_mood_logs_created_at ON mood_logs(created_at);
```

### 5.2 修改 `user_preferences` 表

新增字段：`negative_preferences_json TEXT DEFAULT '[]'`

存储用户不喜欢的内容标签列表。

### 5.3 写入时机

| 触发点 | source | 写入字段 |
|--------|--------|---------|
| 用户点场景按钮 | `scene` | scene_id, energy_level (根据场景预设) |
| Agent 执行推荐 | `agent` | energy_level, mood_label (从对话提取) |
| Companion 对话 | `companion` | mood_label, energy_level (从意图解析获取) |

---

## 6. 非功能需求

- 场景按钮响应时间 < 1.5s（P95 < 3s）
- 人格画像数据聚合查询 < 500ms（P95 < 1s）
- 周报实时聚合查询 < 2s，可接受首次加载延迟
- 所有新增 API 遵循现有统一错误包裹格式

## 7. 不包含在一期的范围

- 语音播报与 TTS 集成
- 多 LLM 提供商切换
- 语音打断
- Spotify Connect 设备切换
- 播放列表共创
- 多平台适配

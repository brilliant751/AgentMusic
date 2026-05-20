# Spotify API 验证脚本使用说明

## 概述
`verify_spotify_api.py` 是一个用于验证项目中 Spotify API 集成的脚本。它会从 `backend/.env` 文件加载环境变量，并执行多个测试来确保 Spotify API 连接正常。

## 功能

脚本包含以下验证步骤：

1. **验证 Spotify 配置** - 检查所有必需的环境变量是否已设置
2. **验证凭证编码** - 确保客户端凭证能够正确编码（Base64）
3. **测试令牌端点连接** - 验证可以连接到 Spotify 令牌端点
4. **测试 API 端点连接** - 验证可以连接到 Spotify Web API
5. **生成授权 URL** - 为 OAuth 流程生成授权 URL

## 前置要求

### 1. 安装依赖

脚本需要以下 Python 包：

```bash
pip install httpx python-dotenv
```

或者使用项目的依赖管理器：

```bash
# 从根目录运行
pip install httpx python-dotenv
```

### 2. 配置环境变量

在 `backend/.env` 文件中配置 Spotify 凭证：

```env
# Spotify OAuth + Web API
SPOTIFY_CLIENT_ID=your_client_id_here
SPOTIFY_CLIENT_SECRET=your_client_secret_here
SPOTIFY_REDIRECT_URI=http://127.0.0.1:8000/api/v1/auth/callback
SPOTIFY_SCOPE=user-read-playback-state user-modify-playback-state user-read-currently-playing user-read-private user-read-email streaming
SPOTIFY_AUTHORIZE_URL=https://accounts.spotify.com/authorize
SPOTIFY_TOKEN_URL=https://accounts.spotify.com/api/token
SPOTIFY_API_BASE_URL=https://api.spotify.com/v1
```

可以参考 `backend/.env.example` 获取完整的环境变量模板。

## 使用方法

### 在项目根目录运行脚本：

```bash
python verify_spotify_api.py
```

### 输出示例

```
══════════════════════════════════════════════════════════
SPOTIFY API VERIFICATION SCRIPT
══════════════════════════════════════════════════════════

✓ Loaded environment from: /path/to/backend/.env

============================================================
STEP 1: Verifying Spotify Configuration
============================================================
✓ SPOTIFY_CLIENT_ID: 1234567890...abcde
✓ SPOTIFY_CLIENT_SECRET: abcdefghij...12345
✓ SPOTIFY_TOKEN_URL: https://accounts.spotify.com/api/token
✓ SPOTIFY_API_BASE_URL: https://api.spotify.com/v1
✓ SPOTIFY_REDIRECT_URI: http://127.0.0.1:8000/api/v1/auth/callback
✓ SPOTIFY_AUTHORIZE_URL: https://accounts.spotify.com/authorize
✓ SPOTIFY_SCOPE: user-read-playback-state user-modify-playback-state...

============================================================
STEP 2: Verifying Credentials Encoding
============================================================
✓ Successfully encoded credentials (base64)
  Encoded form: YWJjZGVmZ2hpams...ghijklmnop

============================================================
STEP 3: Testing Token Endpoint Connectivity
============================================================
✓ Connected to Spotify Token endpoint
  Status Code: 400
  Response: invalid_grant
  ✓ This is expected (invalid_grant) - endpoint is working correctly

============================================================
STEP 4: Testing API Endpoint Connectivity
============================================================
✓ Connected to Spotify API endpoint
  Status Code: 401
  ✓ Endpoint returned 401 (Unauthorized) - this is expected without auth

============================================================
STEP 5: OAuth Authorization URL
============================================================
✓ Authorization URL generated:
  https://accounts.spotify.com/authorize?client_id=1234567890...
```

## 获取 Spotify 凭证

1. 访问 [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)
2. 登录或创建 Spotify 账户
3. 创建新应用获取 `Client ID` 和 `Client Secret`
4. 在应用设置中配置 `Redirect URI` 为 `http://127.0.0.1:8000/api/v1/auth/callback`
5. 复制凭证到 `backend/.env` 文件

## 故障排除

### 环境变量加载失败

- 确保 `backend/.env` 文件存在
- 检查文件权限和格式是否正确
- 尝试从 `backend/.env.example` 复制并填写凭证

### 连接失败

- 检查网络连接
- 验证 Spotify API 状态页面：https://developer.spotify.com/status
- 检查防火墙/代理设置是否允许到 Spotify 的连接

### 凭证错误

- 确保 `SPOTIFY_CLIENT_ID` 和 `SPOTIFY_CLIENT_SECRET` 正确无误
- 检查是否有多余的空格或特殊字符
- 重新从 Spotify Developer Dashboard 复制凭证

## 集成到 CI/CD

可以在 CI/CD 管道中使用此脚本来验证环境配置：

```yaml
# 例如在 GitHub Actions 中
- name: Verify Spotify API Configuration
  run: python verify_spotify_api.py
```

## 脚本详解

脚本使用 `httpx` 库进行 HTTP 请求，具体验证包括：

- **基础认证**：使用 Base64 编码的客户端凭证
- **令牌交换**：验证可以与 Spotify 令牌端点通信
- **API 访问**：验证可以到达 Spotify Web API 端点
- **权限范围**：验证配置了适当的 OAuth 作用域

## 返回值

- `0` ：所有关键测试通过
- `1` ：测试失败或检测到必需的配置缺失

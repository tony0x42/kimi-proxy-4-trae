# Kimi Proxy

Kimi Proxy 是一个本地代理服务器，允许您使用 OpenAI 的 API 格式来调用 Kimi 的 API。它提供了一个兼容 OpenAI API 的接口，使得任何支持 OpenAI API 的客户端都可以无缝地使用 Kimi 的服务。

## 功能特性

- **OpenAI 兼容接口**：完全兼容 OpenAI 的 API 格式，支持现有的 OpenAI SDK 和客户端
- **模型映射**：自动将 OpenAI 模型名称映射到 Kimi 模型
- **流式响应**：支持流式输出，提供实时的生成结果
- **双模式运行**：支持 HTTP 和 HTTPS 模式
- **GUI 界面**：提供直观的图形界面，方便非技术用户使用
- **一键设置**：GUI 版本提供一键配置功能，自动处理证书和 hosts 文件

## 支持的模型映射

| OpenAI 模型 | Kimi 模型 |
|------------|-----------|
| gpt-4o | kimi-for-coding |
| gpt-4o-mini | kimi-for-coding |
| gpt-4 | kimi-for-coding |
| gpt-4-turbo | kimi-for-coding |
| gpt-3.5-turbo | kimi-for-coding |
| o1 | kimi-for-coding |
| o1-mini | kimi-for-coding |
| o3-mini | kimi-for-coding |

## 安装

### 从源码安装

1. 克隆项目
   ```bash
   git clone https://github.com/yourusername/kimi-proxy.git
   cd kimi-proxy
   ```

2. 安装依赖
   ```bash
   pip install -e .
   ```

### 直接使用可执行文件

对于 Windows 用户，您可以直接使用项目提供的可执行文件：
- `KimiProxy.exe`：GUI 版本

## 使用方法

### 命令行版本

```bash
# 以 HTTP 模式运行（默认端口 8000）
kimi-proxy

# 以 HTTPS 模式运行（默认端口 443）
kimi-proxy --mode https

# 自定义端口
kimi-proxy --port 8080

# 设置 Kimi API Key
kimi-proxy --kimi-api-key YOUR_API_KEY
```

### GUI 版本

1. 运行 `KimiProxy.exe` 或 `python kimi_proxy_gui.py`
2. 在界面中输入您的 Kimi API Key
3. 点击 "一键设置" 按钮，自动配置证书和 hosts 文件
4. 点击 "启动代理" 按钮开始服务

## 配置

### 环境变量

| 环境变量 | 描述 | 默认值 |
|---------|------|--------|
| KIMI_API_KEY | Kimi API 密钥 | 无（必填） |
| KIMI_BASE_URL | Kimi API 基础 URL | https://api.kimi.com/coding/v1 |
| KIMI_MODEL | 默认 Kimi 模型 | kimi-for-coding |

### 命令行参数

| 参数 | 描述 | 默认值 |
|------|------|--------|
| --mode | 运行模式（http/https） | http |
| --host | 监听主机 | 0.0.0.0 |
| --port | 监听端口 | HTTP: 8000, HTTPS: 443 |
| --kimi-base-url | Kimi API 基础 URL | https://api.kimi.com/coding/v1 |
| --kimi-api-key | Kimi API 密钥 | 无 |
| --kimi-model | 默认 Kimi 模型 | kimi-for-coding |

## API 接口

Kimi Proxy 提供以下 API 接口：

- **POST /v1/chat/completions**：聊天完成接口，兼容 OpenAI 的聊天 API
- **GET /v1/models**：获取可用模型列表
- **GET /health**：健康检查接口

## 与 Trae 集成

在 Trae 中使用 Kimi Proxy：

1. 启动 Kimi Proxy 服务
2. 在 Trae 中选择 OpenAI 提供商
3. 模型选择 gpt-4o
4. 输入您的 Kimi API Key
5. 设置 OpenAI Base URL 为：
   - HTTP 模式：http://127.0.0.1:8000/v1
   - HTTPS 模式：https://api.openai.com/v1（需要配置 hosts 文件）

## HTTPS 模式设置

使用 HTTPS 模式时，需要进行以下设置：

1. 将 `127.0.0.1 api.openai.com` 添加到您的 hosts 文件中
   - Windows：`C:\Windows\System32\drivers\etc\hosts`
   - macOS/Linux：`/etc/hosts`

2. 安装自签名证书：
   - 双击 `cert/cert.pem` 文件
   - 选择 "安装证书"
   - 将证书安装到 "受信任的根证书颁发机构"

## 常见问题

### API Key 错误
- 确保您输入了正确的 Kimi API Key
- 检查 API Key 是否有足够的权限

### 证书错误
- 确保您已经安装了自签名证书
- 尝试重启浏览器或应用程序

### 连接错误
- 检查 Kimi API 是否可访问
- 确保防火墙没有阻止连接

## 调试

调试信息会保存在以下位置：
- `proxy.log`：代理服务器日志
- `debug/` 目录：包含请求和响应的详细信息

## 贡献

欢迎提交 Issue 和 Pull Request 来改进这个项目！

## 许可证

[MIT License](LICENSE)

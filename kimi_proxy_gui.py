from __future__ import annotations

import asyncio
import json
import os
import platform
import socket
import ssl
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from aiohttp import web

try:
    import tkinter as tk
except ImportError:
    print("tkinter is required.")
    sys.exit(1)

APP_DIR = Path(__file__).parent.resolve()
CERT_DIR = APP_DIR / "cert"
CERT_KEY = CERT_DIR / "key.pem"
CERT_CRT = CERT_DIR / "cert.pem"
LOG_FILE = APP_DIR / "proxy.log"
CONFIG_FILE = APP_DIR / "config.json"
DEBUG_DIR = APP_DIR / "debug"

KIMI_API_BASE = "https://api.kimi.com/coding/v1"
DEFAULT_MODEL = "kimi-for-coding"
KIMI_CLI_VERSION = "0.2.46"

MODEL_MAP = {
    "gpt-4o": "kimi-for-coding",
    "gpt-4o-mini": "kimi-for-coding",
    "gpt-4": "kimi-for-coding",
    "gpt-4-turbo": "kimi-for-coding",
    "gpt-3.5-turbo": "kimi-for-coding",
    "o1": "kimi-for-coding",
    "o1-mini": "kimi-for-coding",
    "o3-mini": "kimi-for-coding",
}

FAKE_OPENAI_MODELS = [
    {"id": "gpt-4o", "object": "model", "created": 1700000000, "owned_by": "openai"},
    {"id": "gpt-4o-mini", "object": "model", "created": 1700000000, "owned_by": "openai"},
    {"id": "gpt-4", "object": "model", "created": 1700000000, "owned_by": "openai"},
    {"id": "gpt-4-turbo", "object": "model", "created": 1700000000, "owned_by": "openai"},
    {"id": "gpt-3.5-turbo", "object": "model", "created": 1700000000, "owned_by": "openai"},
    {"id": "o1", "object": "model", "created": 1700000000, "owned_by": "openai"},
    {"id": "o1-mini", "object": "model", "created": 1700000000, "owned_by": "openai"},
    {"id": "o3-mini", "object": "model", "created": 1700000000, "owned_by": "openai"},
]

HOSTS_LINE = "127.0.0.1 api.openai.com"
HOSTS_PATH = r"C:\Windows\System32\drivers\etc\hosts"

BG = "#0a0e17"
BG2 = "#0f1923"
BG3 = "#162030"
CYAN = "#00d4ff"
CYAN_DIM = "#006680"
GREEN = "#00ff88"
RED = "#ff3366"
YELLOW = "#ffaa00"
WHITE = "#e0e8f0"
GRAY = "#4a5568"
BORDER = "#1a2a3a"

I18N: dict[str, dict[str, str]] = {
    "en": {
        "title": "KIMI PROXY",
        "subtitle": "NEURAL BRIDGE v1.0  //  OPENAI \u2194 KIMI",
        "section_status": "SYSTEM STATUS",
        "section_config": "CONFIGURATION",
        "section_control": "CONTROL PANEL",
        "section_log": "SYSTEM LOG",
        "proxy_server": "PROXY SERVER (PORT 443)",
        "hosts_redirect": "HOSTS REDIRECT",
        "ssl_cert": "SSL CERTIFICATE",
        "api_key_label": "KIMI API KEY:",
        "btn_start": "\u25b6  START PROXY",
        "btn_stop": "\u25a0  STOP PROXY",
        "btn_setup": "\u26a1 ONE-CLICK SETUP",
        "btn_hosts": "SET HOSTS",
        "btn_cert": "INSTALL CERT",
        "btn_save": "SAVE CONFIG",
        "btn_cleanup": "\u2715  CLEANUP ALL",
        "btn_lang": "\u4e2d\u6587",
        "active": "ACTIVE",
        "offline": "OFFLINE",
        "error": "ERROR",
        "log_proxy_start": "[SYS] Proxy starting on port {port}...",
        "log_proxy_stop": "[SYS] Proxy stopped",
        "log_setup_start": "[SYS] \u2550\u2550\u2550 ONE-CLICK SETUP STARTED \u2550\u2550\u2550",
        "log_setup_done": "[SYS] \u2550\u2550\u2550 SETUP COMPLETE \u2550\u2550\u2550",
        "log_cleanup_start": "[SYS] \u2550\u2550\u2550 CLEANUP STARTED \u2550\u2550\u2550",
        "log_cleanup_done": "[SYS] \u2550\u2550\u2550 CLEANUP COMPLETE \u2550\u2550\u2550",
        "log_cert_gen": "[SYS] \u2713 Certificate generated",
        "log_cert_ok": "[SYS] \u2713 Certificate installed",
        "log_cert_fail": "[SYS] \u2717 Failed to install certificate. Run as admin?",
        "log_hosts_setting": "[SYS] Setting hosts redirect (requires admin)...",
        "log_hosts_ok": "[SYS] \u2713 Hosts redirect configured",
        "log_hosts_fail": "[SYS] \u2717 Failed to set hosts. Run as admin?",
        "log_hosts_warn": "[SYS] \u26a0 Hosts may need manual setup (admin required)",
        "log_cert_installing": "[SYS] Installing SSL certificate (requires admin)...",
        "log_cert_install_warn": "[SYS] \u26a0 Certificate install may need manual setup",
        "log_remove_hosts": "[SYS] Removing hosts redirect...",
        "log_config_saved": "[SYS] \u2713 Configuration saved",
        "log_trae_hint": "[SYS] Trae: OpenAI provider \u2192 model gpt-4o \u2192 your API key",
    },
    "zh": {
        "title": "KIMI \u4ee3\u7406",
        "subtitle": "\u795e\u7ecf\u6865\u63a5 v1.0  //  OPENAI \u2194 KIMI",
        "section_status": "\u7cfb\u7edf\u72b6\u6001",
        "section_config": "\u914d\u7f6e",
        "section_control": "\u63a7\u5236\u9762\u677f",
        "section_log": "\u7cfb\u7edf\u65e5\u5fd7",
        "proxy_server": "\u4ee3\u7406\u670d\u52a1 (\u7aef\u53e3 443)",
        "hosts_redirect": "HOSTS \u91cd\u5b9a\u5411",
        "ssl_cert": "SSL \u8bc1\u4e66",
        "api_key_label": "KIMI API \u5bc6\u94a5:",
        "btn_start": "\u25b6  \u542f\u52a8\u4ee3\u7406",
        "btn_stop": "\u25a0  \u505c\u6b62\u4ee3\u7406",
        "btn_setup": "\u26a1 \u4e00\u952e\u914d\u7f6e",
        "btn_hosts": "\u8bbe\u7f6e HOSTS",
        "btn_cert": "\u5b89\u88c5\u8bc1\u4e66",
        "btn_save": "\u4fdd\u5b58\u914d\u7f6e",
        "btn_cleanup": "\u2715  \u6e05\u7406\u6240\u6709",
        "btn_lang": "EN",
        "active": "\u8fd0\u884c\u4e2d",
        "offline": "\u672a\u542f\u52a8",
        "error": "\u9519\u8bef",
        "log_proxy_start": "[\u7cfb\u7edf] \u4ee3\u7406\u670d\u52a1\u542f\u52a8\u4e2d\uff0c\u7aef\u53e3 {port}...",
        "log_proxy_stop": "[\u7cfb\u7edf] \u4ee3\u7406\u670d\u52a1\u5df2\u505c\u6b62",
        "log_setup_start": "[\u7cfb\u7edf] \u2550\u2550\u2550 \u4e00\u952e\u914d\u7f6e\u5f00\u59cb \u2550\u2550\u2550",
        "log_setup_done": "[\u7cfb\u7edf] \u2550\u2550\u2550 \u914d\u7f6e\u5b8c\u6210 \u2550\u2550\u2550",
        "log_cleanup_start": "[\u7cfb\u7edf] \u2550\u2550\u2550 \u6e05\u7406\u5f00\u59cb \u2550\u2550\u2550",
        "log_cleanup_done": "[\u7cfb\u7edf] \u2550\u2550\u2550 \u6e05\u7406\u5b8c\u6210 \u2550\u2550\u2550",
        "log_cert_gen": "[\u7cfb\u7edf] \u2713 \u8bc1\u4e66\u5df2\u751f\u6210",
        "log_cert_ok": "[\u7cfb\u7edf] \u2713 \u8bc1\u4e66\u5df2\u5b89\u88c5",
        "log_cert_fail": "[\u7cfb\u7edf] \u2717 \u8bc1\u4e66\u5b89\u88c5\u5931\u8d25\uff0c\u9700\u8981\u7ba1\u7406\u5458\u6743\u9650",
        "log_hosts_setting": "[\u7cfb\u7edf] \u8bbe\u7f6e HOSTS \u91cd\u5b9a\u5411\uff08\u9700\u8981\u7ba1\u7406\u5458\u6743\u9650\uff09...",
        "log_hosts_ok": "[\u7cfb\u7edf] \u2713 HOSTS \u91cd\u5b9a\u5411\u5df2\u914d\u7f6e",
        "log_hosts_fail": "[\u7cfb\u7edf] \u2717 HOSTS \u8bbe\u7f6e\u5931\u8d25\uff0c\u9700\u8981\u7ba1\u7406\u5458\u6743\u9650",
        "log_hosts_warn": "[\u7cfb\u7edf] \u26a0 HOSTS \u53ef\u80fd\u9700\u8981\u624b\u52a8\u8bbe\u7f6e\uff08\u9700\u7ba1\u7406\u5458\u6743\u9650\uff09",
        "log_cert_installing": "[\u7cfb\u7edf] \u5b89\u88c5 SSL \u8bc1\u4e66\uff08\u9700\u8981\u7ba1\u7406\u5458\u6743\u9650\uff09...",
        "log_cert_install_warn": "[\u7cfb\u7edf] \u26a0 \u8bc1\u4e66\u5b89\u88c5\u53ef\u80fd\u9700\u8981\u624b\u52a8\u64cd\u4f5c",
        "log_remove_hosts": "[\u7cfb\u7edf] \u79fb\u9664 HOSTS \u91cd\u5b9a\u5411...",
        "log_config_saved": "[\u7cfb\u7edf] \u2713 \u914d\u7f6e\u5df2\u4fdd\u5b58",
        "log_trae_hint": "[\u7cfb\u7edf] Trae: \u670d\u52a1\u5546\u9009 OpenAI \u2192 \u6a21\u578b gpt-4o \u2192 \u4f60\u7684 API Key",
    },
}


def t(key: str, lang: str = "en", **kwargs) -> str:
    val = I18N.get(lang, I18N["en"]).get(key, key)
    if kwargs:
        val = val.format(**kwargs)
    return val


def _log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _save_debug(name: str, data: Any) -> None:
    try:
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        path = DEBUG_DIR / name
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def load_config() -> dict[str, Any]:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"api_key": "", "port": 8443, "lang": "en"}


def save_config(cfg: dict[str, Any]) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def _ascii_header_value(value: str, fallback: str = "unknown") -> str:
    try:
        value.encode("ascii")
        return value.strip()
    except UnicodeEncodeError:
        sanitized = value.encode("ascii", errors="ignore").decode("ascii").strip()
        return sanitized or fallback


def _device_model() -> str:
    system = platform.system()
    arch = platform.machine() or ""
    if system == "Darwin":
        return f"macOS {platform.mac_ver()[0] or platform.release()} {arch}".strip()
    if system == "Windows":
        release = platform.release()
        if release == "10":
            try:
                build = sys.getwindowsversion().build
                if build >= 22000:
                    release = "11"
            except Exception:
                pass
        return f"Windows {release} {arch}".strip()
    return f"{system} {platform.release()} {arch}".strip()


def _get_or_create_device_id() -> str:
    id_path = os.path.join(os.path.expanduser("~"), ".kimi-code", "device_id")
    os.makedirs(os.path.dirname(id_path), exist_ok=True)
    if os.path.exists(id_path):
        return open(id_path).read().strip()
    device_id = uuid.uuid4().hex
    with open(id_path, "w") as f:
        f.write(device_id)
    return device_id


def _kimi_agent_headers() -> dict[str, str]:
    device_name = platform.node() or socket.gethostname()
    headers = {
        "User-Agent": f"KimiCLI/{KIMI_CLI_VERSION}",
        "X-Msh-Platform": "kimi_cli",
        "X-Msh-Version": KIMI_CLI_VERSION,
        "X-Msh-Device-Name": device_name,
        "X-Msh-Device-Model": _device_model(),
        "X-Msh-Os-Version": platform.version(),
        "X-Msh-Device-Id": _get_or_create_device_id(),
    }
    return {k: _ascii_header_value(v) for k, v in headers.items()}


def _ensure_self_signed_cert() -> tuple[Path, Path]:
    CERT_DIR.mkdir(parents=True, exist_ok=True)
    if CERT_CRT.exists() and CERT_KEY.exists():
        return CERT_CRT, CERT_KEY

    import datetime
    import ipaddress
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "api.openai.com"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Kimi Proxy"),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject).issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
        .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=3650))
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName("api.openai.com"), x509.DNSName("*.openai.com"),
            x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
        ]), critical=False)
        .sign(key, hashes.SHA256())
    )
    CERT_KEY.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    CERT_CRT.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return CERT_CRT, CERT_KEY


def _resolve_model(requested_model: str | None) -> str:
    if requested_model:
        return MODEL_MAP.get(requested_model, requested_model)
    return DEFAULT_MODEL


def _openai_messages_to_kimi(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "assistant" and not content:
            content = " "
        entry = dict(msg)
        entry["content"] = content
        converted.append(entry)
    return converted


def _openai_tools_to_kimi(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for tool in tools:
        func = tool.get("function", {})
        if func.get("name", "").startswith("$"):
            result.append({"type": "builtin_function", "function": {"name": func["name"]}})
        else:
            result.append(tool)
    return result


def _build_kimi_request(body: dict[str, Any]) -> dict[str, Any]:
    kimi_body: dict[str, Any] = {
        "model": _resolve_model(body.get("model")),
        "messages": _openai_messages_to_kimi(body.get("messages", [])),
    }
    if body.get("tools"):
        kimi_body["tools"] = _openai_tools_to_kimi(body["tools"])
    kimi_body["max_tokens"] = body.get("max_tokens", 32000)
    for key in ("temperature", "top_p", "n", "presence_penalty", "frequency_penalty", "stop", "stream_options"):
        if body.get(key) is not None:
            kimi_body[key] = body[key]
    if body.get("reasoning_effort"):
        kimi_body["reasoning_effort"] = body["reasoning_effort"]
    kimi_body["stream"] = body.get("stream", False)
    return kimi_body


def _convert_non_stream_response(kimi_resp: dict[str, Any], model: str) -> dict[str, Any]:
    choices = kimi_resp.get("choices", [])
    openai_choices = []
    for choice in choices:
        message = choice.get("message", {})
        content = message.get("content", "")
        reasoning = message.get("reasoning_content", "")
        if not content and reasoning:
            content = f"<think/>\n{reasoning}"
        openai_msg = {"role": message.get("role", "assistant"), "content": content}
        if message.get("tool_calls"):
            openai_msg["tool_calls"] = message["tool_calls"]
        openai_choices.append({"index": choice.get("index", 0), "message": openai_msg, "finish_reason": choice.get("finish_reason", "stop")})
    usage = kimi_resp.get("usage", {})
    return {
        "id": kimi_resp.get("id", f"chatcmpl-{uuid.uuid4().hex[:12]}"),
        "object": "chat.completion",
        "created": kimi_resp.get("created", int(time.time())),
        "model": model,
        "choices": openai_choices,
        "usage": {"prompt_tokens": usage.get("prompt_tokens", 0), "completion_tokens": usage.get("completion_tokens", 0), "total_tokens": usage.get("total_tokens", 0)},
    }


def _make_sse_chunk(completion_id: str, created: int, model: str, delta_content: str | None, finish_reason: str | None = None) -> dict[str, Any]:
    delta = {}
    if delta_content is not None:
        delta["content"] = delta_content
    return {"id": completion_id, "object": "chat.completion.chunk", "created": created, "model": model, "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}]}


async def _stream_kimi_response(resp: httpx.Response, response: web.StreamResponse, model: str) -> None:
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())
    total_content = 0
    total_reasoning = 0
    total_empty = 0

    async for line in resp.aiter_lines():
        line = line.strip()
        if not line or not line.startswith("data:"):
            continue
        data_str = line[5:].lstrip()
        if data_str.strip() == "[DONE]":
            chunk_done = _make_sse_chunk(completion_id, created, model, None, finish_reason="stop")
            await response.write(f"data: {json.dumps(chunk_done)}\n\n".encode())
            await response.write(b"data: [DONE]\n\n")
            _log(f"[STREAM DONE] content={total_content} reasoning={total_reasoning} empty={total_empty}")
            return
        try:
            parsed = json.loads(data_str)
        except json.JSONDecodeError:
            continue

        kimi_choices = parsed.get("choices", [])
        openai_choices = []
        for choice in kimi_choices:
            delta = choice.get("delta", {})
            openai_delta = {}
            if delta.get("role"):
                openai_delta["role"] = delta["role"]
            if delta.get("reasoning_content"):
                openai_delta["content"] = delta["reasoning_content"]
                total_reasoning += 1
            if delta.get("content"):
                openai_delta["content"] = delta["content"]
                total_content += 1
            if delta.get("tool_calls"):
                openai_delta["tool_calls"] = delta["tool_calls"]
            if not openai_delta:
                total_empty += 1
            finish_reason = choice.get("finish_reason")
            if finish_reason and total_content == 0 and total_reasoning > 0:
                finish_reason = None
            openai_choices.append({"index": choice.get("index", 0), "delta": openai_delta, "finish_reason": finish_reason})

        usage = parsed.get("usage")
        openai_chunk = {"id": parsed.get("id", completion_id), "object": "chat.completion.chunk", "created": parsed.get("created", created), "model": model, "choices": openai_choices}
        if usage:
            openai_chunk["usage"] = {"prompt_tokens": usage.get("prompt_tokens", 0), "completion_tokens": usage.get("completion_tokens", 0), "total_tokens": usage.get("total_tokens", 0)}
        await response.write(f"data: {json.dumps(openai_chunk)}\n\n".encode())

    await response.write(b"data: [DONE]\n\n")


async def handle_chat_completions(request: web.Request) -> web.Response:
    auth = request.headers.get("Authorization", "")
    api_key = auth[7:].strip() if auth.startswith("Bearer ") else os.getenv("KIMI_API_KEY", "")
    if not api_key:
        return web.json_response({"error": {"message": "API key required.", "type": "auth_error"}}, status=401)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": {"message": "Invalid JSON body", "type": "invalid_request_error"}}, status=400)

    requested_model = body.get("model") or DEFAULT_MODEL
    model = _resolve_model(requested_model)
    kimi_body = _build_kimi_request(body)
    url = f"{KIMI_API_BASE.rstrip('/')}/chat/completions"
    is_stream = kimi_body.get("stream", False)
    _log(f"[REQUEST] model={requested_model} -> kimi={model} stream={is_stream} messages={len(body.get('messages', []))}")
    _save_debug("last_request.json", body)

    headers = _kimi_agent_headers()
    headers["Authorization"] = f"Bearer {api_key}"
    headers["Content-Type"] = "application/json"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=30.0)) as client:
            if is_stream:
                async with client.stream("POST", url, json=kimi_body, headers=headers) as resp:
                    _log(f"[KIMI UPSTREAM] status={resp.status_code}")
                    if resp.status_code != 200:
                        error_text = (await resp.aread()).decode("utf-8", errors="replace")
                        _log(f"[KIMI ERROR] {error_text[:500]}")
                        try:
                            error_json = json.loads(error_text)
                        except json.JSONDecodeError:
                            error_json = {"error": {"message": error_text, "type": "api_error"}}
                        return web.json_response(error_json, status=resp.status_code)
                    response = web.StreamResponse(status=200, headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache", "Connection": "keep-alive"})
                    await response.prepare(request)
                    try:
                        await _stream_kimi_response(resp, response, requested_model)
                    except Exception as e:
                        _log(f"[STREAM ERROR] {type(e).__name__}: {e}")
                    await response.write_eof()
                    return response
            else:
                resp = await client.post(url, json=kimi_body, headers=headers)
                _log(f"[KIMI UPSTREAM] status={resp.status_code}")
                if resp.status_code != 200:
                    error_text = resp.text
                    _log(f"[KIMI ERROR] {error_text[:500]}")
                    try:
                        error_json = json.loads(error_text)
                    except json.JSONDecodeError:
                        error_json = {"error": {"message": error_text, "type": "api_error"}}
                    return web.json_response(error_json, status=resp.status_code)
                kimi_resp = resp.json()
                _save_debug("last_kimi_response.json", kimi_resp)
                openai_resp = _convert_non_stream_response(kimi_resp, requested_model)
                _save_debug("last_openai_response.json", openai_resp)
                return web.json_response(openai_resp)
    except httpx.HTTPError as e:
        _log(f"[HTTP ERROR] {type(e).__name__}: {e}")
        return web.json_response({"error": {"message": f"Kimi API connection error: {e}", "type": "connection_error"}}, status=502)


async def handle_models(request: web.Request) -> web.Response:
    return web.json_response({"object": "list", "data": FAKE_OPENAI_MODELS})


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_post("/v1/chat/completions", handle_chat_completions)
    app.router.add_post("/chat/completions", handle_chat_completions)
    app.router.add_get("/v1/models", handle_models)
    app.router.add_get("/models", handle_models)
    return app


class ProxyServer:
    def __init__(self):
        self._loop = None
        self._runner = None
        self._thread = None
        self._running = False

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._async_start())

    async def _async_start(self):
        _ensure_self_signed_cert()
        ssl_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ssl_ctx.load_cert_chain(str(CERT_CRT), str(CERT_KEY))
        app = create_app()
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "0.0.0.0", 443, ssl_context=ssl_ctx)
        await site.start()
        _log("Proxy listening on https://0.0.0.0:443")
        while self._running:
            await asyncio.sleep(0.5)

    def stop(self):
        self._running = False
        if self._loop and self._runner:
            asyncio.run_coroutine_threadsafe(self._runner.cleanup(), self._loop)
        _log("Proxy stopped")

    @property
    def is_running(self) -> bool:
        return self._running


def is_admin() -> bool:
    import ctypes
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def run_elevated(cmd: str) -> bool:
    import ctypes
    if is_admin():
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
            if r.returncode != 0:
                _log(f"[DEBUG] cmd failed: {cmd}")
                _log(f"[DEBUG] stderr: {r.stderr.strip()}")
            return r.returncode == 0
        except Exception as e:
            _log(f"[DEBUG] run_elevated exception: {e}")
            return False
    else:
        try:
            ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", f"/c {cmd}", None, 0)
            return ret > 32
        except Exception:
            return False


def check_hosts() -> bool:
    try:
        return HOSTS_LINE in Path(HOSTS_PATH).read_text(encoding="utf-8")
    except Exception:
        return False


def set_hosts() -> bool:
    if check_hosts():
        return True
    try:
        ok = run_elevated(f'echo {HOSTS_LINE} >> "{HOSTS_PATH}"')
        if not ok:
            time.sleep(3)
        return check_hosts()
    except Exception:
        return False


def remove_hosts() -> bool:
    if not check_hosts():
        return True
    try:
        content = Path(HOSTS_PATH).read_text(encoding="utf-8")
        lines = [l for l in content.splitlines() if l.strip() != HOSTS_LINE]
        tmp = os.environ.get("TEMP", "") + "\\hosts_tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        ok = run_elevated(f'copy /y "{tmp}" "{HOSTS_PATH}"')
        if not ok:
            time.sleep(3)
        return not check_hosts()
    except Exception:
        return False


def check_cert() -> bool:
    return CERT_CRT.exists() and CERT_KEY.exists()


def install_cert() -> bool:
    if not CERT_CRT.exists():
        _ensure_self_signed_cert()
    try:
        ok = run_elevated(f'certutil -addstore root "{CERT_CRT}"')
        if not ok:
            time.sleep(3)
        return True
    except Exception:
        return False


def make_button(parent, text, command, color=CYAN, width=20):
    btn = tk.Button(
        parent, text=text, command=command,
        font=("Consolas", 10), fg=color, bg=BG3,
        activeforeground=WHITE, activebackground=BG2,
        relief="flat", bd=1, highlightthickness=1,
        highlightbackground=BORDER, highlightcolor=color,
        width=width, cursor="hand2",
    )
    btn.bind("<Enter>", lambda e, b=btn, c=color: b.config(fg=WHITE, bg=BG2))
    btn.bind("<Leave>", lambda e, b=btn, c=color: b.config(fg=c, bg=BG3))
    return btn


class KimiProxyApp:
    def __init__(self):
        self.cfg = load_config()
        self.server = None
        self._log_tail_pos = 0
        self.lang = self.cfg.get("lang", "en")

        self.root = tk.Tk()
        self.root.title("KIMI PROXY // NEURAL BRIDGE")
        self.root.geometry("660x720")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        self._build_ui()
        self._check_all_status()
        self._start_log_poll()

    def _t(self, key: str, **kwargs) -> str:
        return t(key, self.lang, **kwargs)

    def _build_ui(self):
        main = tk.Frame(self.root, bg=BG, padx=20, pady=12)
        main.pack(fill="both", expand=True)

        header_canvas = tk.Canvas(main, width=620, height=55, bg=BG, highlightthickness=0)
        header_canvas.pack(fill="x", pady=(0, 8))
        self._header_title = header_canvas.create_text(310, 18, text=self._t("title"), fill=CYAN, font=("Consolas", 20, "bold"))
        self._header_sub = header_canvas.create_text(310, 42, text=self._t("subtitle"), fill=GRAY, font=("Consolas", 9))
        header_canvas.create_line(0, 53, 620, 53, fill=BORDER)
        self._header_canvas = header_canvas

        lang_frame = tk.Frame(main, bg=BG)
        lang_frame.pack(fill="x", pady=(0, 4))
        self.btn_lang = make_button(lang_frame, self._t("btn_lang"), self._toggle_lang, CYAN, 6)
        self.btn_lang.pack(side="right")

        status_section = tk.Frame(main, bg=BG2)
        status_section.pack(fill="x", pady=(0, 6))
        self._lbl_status = tk.Label(status_section, text=f"  \u258e {self._t('section_status')}", bg=BG2, fg=CYAN, font=("Consolas", 10, "bold"))
        self._lbl_status.pack(anchor="w", pady=(8, 4), padx=4)

        sf = tk.Frame(status_section, bg=BG2, padx=12)
        sf.pack(fill="x", pady=(0, 8))

        self.status_proxy = make_status(sf, self._t("proxy_server"), self.lang)
        self.status_proxy.grid(row=0, column=0, padx=8, pady=2, sticky="w")
        self.status_hosts = make_status(sf, self._t("hosts_redirect"), self.lang)
        self.status_hosts.grid(row=0, column=1, padx=8, pady=2, sticky="w")
        self.status_cert = make_status(sf, self._t("ssl_cert"), self.lang)
        self.status_cert.grid(row=1, column=0, padx=8, pady=2, sticky="w")

        config_section = tk.Frame(main, bg=BG2)
        config_section.pack(fill="x", pady=(0, 6))
        self._lbl_config = tk.Label(config_section, text=f"  \u258e {self._t('section_config')}", bg=BG2, fg=CYAN, font=("Consolas", 10, "bold"))
        self._lbl_config.pack(anchor="w", pady=(8, 4), padx=4)

        cf = tk.Frame(config_section, bg=BG2, padx=15, pady=4)
        cf.pack(fill="x")

        self._lbl_apikey = tk.Label(cf, text=self._t("api_key_label"), bg=BG2, fg=GRAY, font=("Consolas", 9))
        self._lbl_apikey.grid(row=0, column=0, sticky="w", pady=3)
        self.api_key_var = tk.StringVar(value=self.cfg.get("api_key", ""))
        tk.Entry(cf, textvariable=self.api_key_var, bg=BG3, fg=WHITE, insertbackground=CYAN, font=("Consolas", 10), bd=0, highlightthickness=1, highlightcolor=CYAN, highlightbackground=BORDER, width=40, show="\u25cf").grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=3)
        cf.columnconfigure(1, weight=1)

        action_section = tk.Frame(main, bg=BG2)
        action_section.pack(fill="x", pady=(0, 6))
        self._lbl_control = tk.Label(action_section, text=f"  \u258e {self._t('section_control')}", bg=BG2, fg=CYAN, font=("Consolas", 10, "bold"))
        self._lbl_control.pack(anchor="w", pady=(8, 4), padx=4)

        af = tk.Frame(action_section, bg=BG2, padx=12, pady=6)
        af.pack(fill="x")

        is_running = self.server and self.server.is_running
        self.btn_start = make_button(af, self._t("btn_stop" if is_running else "btn_start"), self._toggle_proxy, GREEN, 24)
        self.btn_start.grid(row=0, column=0, padx=3, pady=3, columnspan=2, sticky="ew")

        make_button(af, self._t("btn_setup"), self._one_click_setup, CYAN, 24).grid(row=1, column=0, padx=3, pady=3, columnspan=2, sticky="ew")

        make_button(af, self._t("btn_hosts"), self._set_hosts, YELLOW, 11).grid(row=2, column=0, padx=3, pady=3, sticky="ew")
        make_button(af, self._t("btn_cert"), self._install_cert, YELLOW, 11).grid(row=2, column=1, padx=3, pady=3, sticky="ew")

        make_button(af, self._t("btn_save"), self._save_config, CYAN, 11).grid(row=3, column=0, padx=3, pady=3, sticky="ew")
        make_button(af, self._t("btn_cleanup"), self._cleanup_all, RED, 11).grid(row=3, column=1, padx=3, pady=3, sticky="ew")
        af.columnconfigure(0, weight=1)
        af.columnconfigure(1, weight=1)

        log_section = tk.Frame(main, bg=BG2)
        log_section.pack(fill="both", expand=True)
        self._lbl_log = tk.Label(log_section, text=f"  \u258e {self._t('section_log')}", bg=BG2, fg=CYAN, font=("Consolas", 10, "bold"))
        self._lbl_log.pack(anchor="w", pady=(8, 4), padx=4)

        log_inner = tk.Frame(log_section, bg=BG, padx=8, pady=4)
        log_inner.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.log_text = tk.Text(log_inner, bg=BG, fg=GREEN, font=("Consolas", 9), bd=0, highlightthickness=0, wrap="word", state="disabled", insertbackground=GREEN, selectbackground=BG3)
        scrollbar = tk.Scrollbar(log_inner, command=self.log_text.yview, bg=BG2, troughcolor=BG, activebackground=CYAN_DIM, width=8)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.log_text.pack(fill="both", expand=True)

    def _toggle_lang(self):
        self.lang = "zh" if self.lang == "en" else "en"
        self._refresh_ui()

    def _refresh_ui(self):
        self._header_canvas.itemconfig(self._header_title, text=self._t("title"))
        self._header_canvas.itemconfig(self._header_sub, text=self._t("subtitle"))
        self.btn_lang.config(text=self._t("btn_lang"))
        self._lbl_status.config(text=f"  \u258e {self._t('section_status')}")
        self._lbl_config.config(text=f"  \u258e {self._t('section_config')}")
        self._lbl_control.config(text=f"  \u258e {self._t('section_control')}")
        self._lbl_log.config(text=f"  \u258e {self._t('section_log')}")
        self._lbl_apikey.config(text=self._t("api_key_label"))

        is_running = self.server and self.server.is_running
        self.btn_start.config(text=self._t("btn_stop" if is_running else "btn_start"))

        self.status_proxy.set_label(self._t("proxy_server"))
        self.status_hosts.set_label(self._t("hosts_redirect"))
        self.status_cert.set_label(self._t("ssl_cert"))
        self._check_all_status()

    def _check_all_status(self):
        self.status_proxy.set_status("online" if self.server and self.server.is_running else "offline")
        self.status_hosts.set_status("online" if check_hosts() else "offline")
        self.status_cert.set_status("online" if check_cert() else "offline")

    def _append_log(self, msg):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _toggle_proxy(self):
        if self.server and self.server.is_running:
            self.server.stop()
            self.server = None
            self.btn_start.config(text=self._t("btn_start"), fg=GREEN)
            self._append_log(self._t("log_proxy_stop"))
        else:
            self.server = ProxyServer()
            self.server.start()
            self.btn_start.config(text=self._t("btn_stop"), fg=RED)
            self._append_log(self._t("log_proxy_start", port=443))
        self._check_all_status()

    def _set_hosts(self):
        self._append_log(self._t("log_hosts_setting"))
        if set_hosts():
            self._append_log(self._t("log_hosts_ok"))
        else:
            self._append_log(self._t("log_hosts_fail"))
        self._check_all_status()

    def _install_cert(self):
        self._append_log(self._t("log_cert_installing"))
        _ensure_self_signed_cert()
        if install_cert():
            self._append_log(self._t("log_cert_ok"))
        else:
            self._append_log(self._t("log_cert_fail"))
        self._check_all_status()

    def _one_click_setup(self):
        self._append_log(self._t("log_setup_start"))
        _ensure_self_signed_cert()
        self._append_log(self._t("log_cert_gen"))

        self._append_log(self._t("log_hosts_setting"))
        if set_hosts():
            self._append_log(self._t("log_hosts_ok"))
        else:
            self._append_log(self._t("log_hosts_warn"))

        self._append_log(self._t("log_cert_installing"))
        if install_cert():
            self._append_log(self._t("log_cert_ok"))
        else:
            self._append_log(self._t("log_cert_install_warn"))

        if not self.server or not self.server.is_running:
            self.server = ProxyServer()
            self.server.start()
            self.btn_start.config(text=self._t("btn_stop"), fg=RED)
            self._append_log(self._t("log_proxy_start", port=443))

        self._append_log(self._t("log_setup_done"))
        self._append_log(self._t("log_trae_hint"))
        self._check_all_status()

    def _cleanup_all(self):
        self._append_log(self._t("log_cleanup_start"))
        if self.server and self.server.is_running:
            self.server.stop()
            self.server = None
            self.btn_start.config(text=self._t("btn_start"), fg=GREEN)
            self._append_log(self._t("log_proxy_stop"))
        self._append_log(self._t("log_remove_hosts"))
        remove_hosts()
        self._append_log(self._t("log_cleanup_done"))
        self._check_all_status()

    def _save_config(self):
        cfg = {"api_key": self.api_key_var.get(), "lang": self.lang}
        save_config(cfg)
        os.environ["KIMI_API_KEY"] = cfg["api_key"]
        self._append_log(self._t("log_config_saved"))

    def _start_log_poll(self):
        try:
            if LOG_FILE.exists():
                with open(LOG_FILE, "r", encoding="utf-8") as f:
                    f.seek(self._log_tail_pos)
                    new_lines = f.read()
                    if new_lines:
                        for line in new_lines.strip().split("\n"):
                            if line.strip():
                                self._append_log(line)
                    self._log_tail_pos = f.tell()
        except Exception:
            pass
        self.root.after(500, self._start_log_poll)

    def run(self):
        if self.cfg.get("api_key"):
            os.environ["KIMI_API_KEY"] = self.cfg["api_key"]
        self.root.mainloop()


def make_status(parent, label_text, lang="en"):
    frame = tk.Frame(parent, bg=BG2)
    canvas = tk.Canvas(frame, width=12, height=12, bg=BG2, highlightthickness=0)
    canvas.pack(side="left", padx=(0, 6))
    dot = canvas.create_oval(2, 2, 10, 10, fill=GRAY, outline=GRAY)
    lbl = tk.Label(frame, text=label_text, bg=BG2, fg=GRAY, font=("Consolas", 9))
    lbl.pack(side="left")
    status_lbl = tk.Label(frame, text=t("offline", lang), bg=BG2, fg=GRAY, font=("Consolas", 9, "bold"))
    status_lbl.pack(side="right", padx=(10, 0))
    _lang_ref = [lang]

    def set_status(status):
        lang = _lang_ref[0]
        color = GREEN if status == "online" else RED if status == "error" else GRAY
        canvas.itemconfig(dot, fill=color, outline=color)
        status_lbl.config(text=t(status if status in ("online", "error") else "offline", lang), fg=color)
        lbl.config(fg=color)

    def set_label(new_label):
        lbl.config(text=new_label)

    def set_lang(new_lang):
        _lang_ref[0] = new_lang

    frame.set_status = set_status
    frame.set_label = set_label
    frame.set_lang = set_lang
    return frame


def main():
    app = KimiProxyApp()
    app.run()


if __name__ == "__main__":
    main()

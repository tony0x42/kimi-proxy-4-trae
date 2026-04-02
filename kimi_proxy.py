from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import os
import platform
import socket
import ssl
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from aiohttp import web

KIMI_API_BASE = "https://api.kimi.com/coding/v1"
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 443
DEFAULT_HTTP_PORT = 8000
DEFAULT_MODEL = "kimi-for-coding"
KIMI_CLI_VERSION = "0.2.46"

MODEL_MAP: dict[str, str] = {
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

CERT_DIR = Path(__file__).parent / "cert"
CERT_KEY = CERT_DIR / "key.pem"
CERT_CRT = CERT_DIR / "cert.pem"
LOG_FILE = Path(__file__).parent / "proxy.log"
DEBUG_DIR = Path(__file__).parent / "debug"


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
        version = platform.mac_ver()[0] or platform.release()
        return f"macOS {version} {arch}".strip()
    if system == "Windows":
        release = platform.release()
        if release == "10":
            try:
                build = sys.getwindowsversion().build
            except Exception:
                build = None
            if build and build >= 22000:
                release = "11"
        return f"Windows {release} {arch}".strip()
    if system:
        version = platform.release()
        return f"{system} {version} {arch}".strip()
    return "Unknown"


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
    headers: dict[str, str] = {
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

    print("Generating self-signed certificate for api.openai.com ...")

    import datetime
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
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
        .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=3650))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("api.openai.com"),
                x509.DNSName("*.openai.com"),
                x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
            ]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )

    CERT_KEY.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption())
    )
    CERT_CRT.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    print(f"  Certificate: {CERT_CRT}")
    print(f"  Private key: {CERT_KEY}")
    return CERT_CRT, CERT_KEY


def _get_api_key(request: web.Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return None


def _resolve_api_key(request_api_key: str | None) -> str:
    if request_api_key:
        return request_api_key
    env_key = os.getenv("KIMI_API_KEY")
    if env_key:
        return env_key
    return ""


def _resolve_base_url() -> str:
    return os.getenv("KIMI_BASE_URL", KIMI_API_BASE)


def _resolve_model(requested_model: str | None) -> str:
    if requested_model:
        return MODEL_MAP.get(requested_model, requested_model)
    return os.getenv("KIMI_MODEL", DEFAULT_MODEL)


def _openai_messages_to_kimi(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")

        if role == "system":
            converted.append({"role": "system", "content": content})
        elif role == "user":
            converted.append({"role": "user", "content": content})
        elif role == "assistant":
            if not content:
                content = " "
            entry: dict[str, Any] = {"role": "assistant", "content": content}
            if msg.get("tool_calls"):
                entry["tool_calls"] = msg["tool_calls"]
            if msg.get("reasoning_content"):
                entry["reasoning_content"] = msg["reasoning_content"]
            converted.append(entry)
        elif role == "tool":
            converted.append({
                "role": "tool",
                "content": content,
                "tool_call_id": msg.get("tool_call_id", ""),
            })
        else:
            converted.append(msg)
    return converted


def _openai_tools_to_kimi(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for tool in tools:
        func = tool.get("function", {})
        if func.get("name", "").startswith("$"):
            converted.append({
                "type": "builtin_function",
                "function": {"name": func["name"]},
            })
        else:
            converted.append(tool)
    return converted


def _build_kimi_request(body: dict[str, Any]) -> dict[str, Any]:
    kimi_body: dict[str, Any] = {}

    kimi_body["model"] = _resolve_model(body.get("model"))
    kimi_body["messages"] = _openai_messages_to_kimi(body.get("messages", []))

    if body.get("tools"):
        kimi_body["tools"] = _openai_tools_to_kimi(body["tools"])

    if body.get("max_tokens") is not None:
        kimi_body["max_tokens"] = body["max_tokens"]
    else:
        kimi_body["max_tokens"] = 32000

    for key in ("temperature", "top_p", "n", "presence_penalty", "frequency_penalty", "stop"):
        if body.get(key) is not None:
            kimi_body[key] = body[key]

    if body.get("reasoning_effort"):
        kimi_body["reasoning_effort"] = body["reasoning_effort"]

    if body.get("stream") is not None:
        kimi_body["stream"] = body["stream"]
    else:
        kimi_body["stream"] = False

    for key in ("stream_options",):
        if body.get(key) is not None:
            kimi_body[key] = body[key]

    return kimi_body


def _convert_non_stream_response(kimi_resp: dict[str, Any], model: str) -> dict[str, Any]:
    choices = kimi_resp.get("choices", [])
    openai_choices: list[dict[str, Any]] = []

    for choice in choices:
        message = choice.get("message", {})
        content = message.get("content", "")
        reasoning = message.get("reasoning_content", "")

        if not content and reasoning:
            content = f"<think/>\n{reasoning}"

        openai_msg: dict[str, Any] = {
            "role": message.get("role", "assistant"),
            "content": content,
        }
        if message.get("tool_calls"):
            openai_msg["tool_calls"] = message["tool_calls"]

        openai_choices.append({
            "index": choice.get("index", 0),
            "message": openai_msg,
            "finish_reason": choice.get("finish_reason", "stop"),
        })

    usage = kimi_resp.get("usage", {})
    return {
        "id": kimi_resp.get("id", f"chatcmpl-{uuid.uuid4().hex[:12]}"),
        "object": "chat.completion",
        "created": kimi_resp.get("created", int(time.time())),
        "model": model,
        "choices": openai_choices,
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        },
    }


async def _stream_kimi_response(
    resp: httpx.Response,
    response: web.StreamResponse,
    model: str,
) -> None:
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())
    total_content_chunks = 0
    total_reasoning_chunks = 0
    total_empty_chunks = 0
    first_chunk = True
    openai_chunks_log: list[str] = []

    async for line in resp.aiter_lines():
        line = line.strip()
        if not line:
            continue
        if not line.startswith("data:"):
            continue

        data_str = line[5:].lstrip()

        if data_str.strip() == "[DONE]":
            chunk_done = _make_sse_chunk(
                completion_id, created, model, None, finish_reason="stop"
            )
            done_line = f"data: {json.dumps(chunk_done)}\n\n"
            await response.write(done_line.encode())
            await response.write(b"data: [DONE]\n\n")
            _log(f"[STREAM DONE] content={total_content_chunks} reasoning={total_reasoning_chunks} empty={total_empty_chunks}")
            if openai_chunks_log:
                _save_debug("last_stream_openai.txt", "\n".join(openai_chunks_log))
            return

        try:
            parsed = json.loads(data_str)
        except json.JSONDecodeError:
            continue

        kimi_choices = parsed.get("choices", [])
        openai_choices: list[dict[str, Any]] = []

        for choice in kimi_choices:
            delta = choice.get("delta", {})
            openai_delta: dict[str, Any] = {}

            if delta.get("role"):
                openai_delta["role"] = delta["role"]
            if delta.get("reasoning_content"):
                openai_delta["content"] = delta["reasoning_content"]
                total_reasoning_chunks += 1
            if delta.get("content"):
                openai_delta["content"] = delta["content"]
                total_content_chunks += 1
            if delta.get("tool_calls"):
                openai_delta["tool_calls"] = delta["tool_calls"]

            if not openai_delta:
                total_empty_chunks += 1

            finish_reason = choice.get("finish_reason")
            if finish_reason and total_content_chunks == 0 and total_reasoning_chunks > 0:
                finish_reason = None

            openai_choices.append({
                "index": choice.get("index", 0),
                "delta": openai_delta,
                "finish_reason": finish_reason,
            })

        usage = parsed.get("usage")
        openai_chunk: dict[str, Any] = {
            "id": parsed.get("id", completion_id),
            "object": "chat.completion.chunk",
            "created": parsed.get("created", created),
            "model": model,
            "choices": openai_choices,
        }
        if usage:
            openai_chunk["usage"] = {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
            }

        chunk_line = f"data: {json.dumps(openai_chunk)}"
        openai_chunks_log.append(chunk_line)
        await response.write(f"{chunk_line}\n\n".encode())

    await response.write(b"data: [DONE]\n\n")


def _make_sse_chunk(
    completion_id: str,
    created: int,
    model: str,
    delta_content: str | None,
    finish_reason: str | None = None,
) -> dict[str, Any]:
    delta: dict[str, Any] = {}
    if delta_content is not None:
        delta["content"] = delta_content
    return {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": delta,
                "finish_reason": finish_reason,
            }
        ],
    }


async def handle_chat_completions(request: web.Request) -> web.Response:
    api_key = _resolve_api_key(_get_api_key(request))
    if not api_key:
        return web.json_response(
            {"error": {"message": "API key required. Set KIMI_API_KEY or pass Bearer token.", "type": "auth_error"}},
            status=401,
        )

    try:
        body = await request.json()
    except Exception:
        return web.json_response(
            {"error": {"message": "Invalid JSON body", "type": "invalid_request_error"}},
            status=400,
        )

    requested_model = body.get("model") or os.getenv("KIMI_MODEL", DEFAULT_MODEL)
    model = _resolve_model(requested_model)
    kimi_body = _build_kimi_request(body)
    base_url = _resolve_base_url()
    url = f"{base_url.rstrip('/')}/chat/completions"
    is_stream = kimi_body.get("stream", False)

    msg_count = len(body.get("messages", []))
    _log(f"[REQUEST] model={requested_model} -> kimi={model} stream={is_stream} messages={msg_count}")
    _save_debug("last_request.json", body)
    _save_debug("last_kimi_request.json", kimi_body)

    headers = _kimi_agent_headers()
    headers["Authorization"] = f"Bearer {api_key}"
    headers["Content-Type"] = "application/json"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=30.0)) as client:
            if is_stream:
                async with client.stream("POST", url, json=kimi_body, headers=headers) as resp:
                    _log(f"[KIMI UPSTREAM] status={resp.status_code}")
                    if resp.status_code != 200:
                        error_text = await resp.aread()
                        error_text = error_text.decode("utf-8", errors="replace")
                        _log(f"[KIMI ERROR] {error_text[:500]}")
                        try:
                            error_json = json.loads(error_text)
                        except json.JSONDecodeError:
                            error_json = {"error": {"message": error_text, "type": "api_error"}}
                        return web.json_response(error_json, status=resp.status_code)

                    response = web.StreamResponse(
                        status=200,
                        headers={
                            "Content-Type": "text/event-stream",
                            "Cache-Control": "no-cache",
                            "Connection": "keep-alive",
                        },
                    )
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
                _log(f"[KIMI RESPONSE] choices={len(kimi_resp.get('choices', []))}")
                for i, ch in enumerate(kimi_resp.get("choices", [])):
                    msg = ch.get("message", {})
                    has_content = bool(msg.get("content"))
                    has_reasoning = bool(msg.get("reasoning_content"))
                    has_tool_calls = bool(msg.get("tool_calls"))
                    _log(f"  choice[{i}]: content={has_content} reasoning={has_reasoning} tool_calls={has_tool_calls}")
                openai_resp = _convert_non_stream_response(kimi_resp, requested_model)
                _save_debug("last_openai_response.json", openai_resp)
                _log(f"[OPENAI RESPONSE] content_len={len(str(openai_resp.get('choices', [{}])[0].get('message', {}).get('content', '')))}")
                return web.json_response(openai_resp)

    except httpx.HTTPError as e:
        _log(f"[HTTP ERROR] {type(e).__name__}: {e}")
        return web.json_response(
            {"error": {"message": f"Kimi API connection error: {e}", "type": "connection_error"}},
            status=502,
        )


async def handle_models(request: web.Request) -> web.Response:
    return web.json_response({
        "object": "list",
        "data": FAKE_OPENAI_MODELS,
    })


async def handle_health(request: web.Request) -> web.Response:
    return web.json_response({
        "status": "ok",
        "service": "kimi-proxy",
        "kimi_base_url": _resolve_base_url(),
        "default_model": _resolve_model(None),
    })


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_post("/v1/chat/completions", handle_chat_completions)
    app.router.add_post("/chat/completions", handle_chat_completions)
    app.router.add_get("/v1/models", handle_models)
    app.router.add_get("/models", handle_models)
    app.router.add_get("/health", handle_health)
    return app


def _run_http(host: str, port: int) -> None:
    app = create_app()
    print(f"Kimi Proxy (HTTP) starting on http://{host}:{port}")
    print(f"  Kimi API base URL: {_resolve_base_url()}")
    print(f"  Default model: {_resolve_model(None)}")
    print()
    print("Endpoints:")
    print(f"  POST http://{host}:{port}/v1/chat/completions")
    print(f"  GET  http://{host}:{port}/v1/models")
    print()
    print("For Trae: set OpenAI Base URL to http://127.0.0.1:{}/v1".format(port))
    web.run_app(app, host=host, port=port, print=None)


def _run_https(host: str, port: int) -> None:
    _ensure_self_signed_cert()

    ssl_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ssl_ctx.load_cert_chain(str(CERT_CRT), str(CERT_KEY))

    app = create_app()
    print(f"Kimi Proxy (HTTPS) starting on https://{host}:{port}")
    print(f"  Kimi API base URL: {_resolve_base_url()}")
    print(f"  Default model: {_resolve_model(None)}")
    print()
    print("IMPORTANT: You need to:")
    print(f"  1. Add '127.0.0.1 api.openai.com' to your hosts file")
    print(f"     Hosts file location: C:\\Windows\\System32\\drivers\\etc\\hosts")
    print(f"  2. Install the self-signed CA certificate:")
    print(f"     Double-click {CERT_CRT} -> Install Certificate -> Trusted Root CA")
    print(f"     (or run: certutil -addstore root {CERT_CRT})")
    print()

    async def start():
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host=host, port=port, ssl_context=ssl_ctx)
        await site.start()
        print(f"HTTPS server is running on https://{host}:{port}")
        _log("Proxy started")
        await asyncio.Event().wait()

    asyncio.run(start())


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenAI-to-Kimi proxy server")
    parser.add_argument("--mode", choices=["http", "https"], default="http",
                        help="Proxy mode: http (default) or https (requires hosts+cert)")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"Listen host (default: {DEFAULT_HOST})")
    parser.add_argument("--port", type=int, default=None, help="Listen port")
    parser.add_argument("--kimi-base-url", default=None, help="Kimi API base URL")
    parser.add_argument("--kimi-api-key", default=None, help="Kimi API key")
    parser.add_argument("--kimi-model", default=None, help="Default Kimi model name")
    args = parser.parse_args()

    if args.kimi_base_url:
        os.environ["KIMI_BASE_URL"] = args.kimi_base_url
    if args.kimi_api_key:
        os.environ["KIMI_API_KEY"] = args.kimi_api_key
    if args.kimi_model:
        os.environ["KIMI_MODEL"] = args.kimi_model

    port = args.port or (DEFAULT_HTTP_PORT if args.mode == "http" else DEFAULT_PORT)

    if args.mode == "https":
        _run_https(args.host, port)
    else:
        _run_http(args.host, port)


if __name__ == "__main__":
    main()

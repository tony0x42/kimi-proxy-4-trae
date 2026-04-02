import asyncio
import json
import ssl

import httpx


async def test_non_stream():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    async with httpx.AsyncClient(verify=ctx, timeout=120) as c:
        resp = await c.post(
            "https://127.0.0.1:8443/v1/chat/completions",
            json={
                "model": "gpt-4o",
                "messages": [{"role": "user", "content": "say hi"}],
                "stream": False,
            },
            headers={
                "Authorization": "Bearer sk-kimi-xxqTZZ5amMXcJRVW9PzLyyycbb1CbzzM1ZMXtACzecaWYsLGfSQC483j9mwxtArD"
            },
        )
        print("STATUS:", resp.status_code)
        data = resp.json()
        print(json.dumps(data, indent=2, ensure_ascii=False))


async def test_stream():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    full_content = ""
    async with httpx.AsyncClient(verify=ctx, timeout=120) as c:
        async with c.stream(
            "POST",
            "https://127.0.0.1:8443/v1/chat/completions",
            json={
                "model": "gpt-4o",
                "messages": [{"role": "user", "content": "say hi"}],
                "stream": True,
            },
            headers={
                "Authorization": "Bearer sk-kimi-xxqTZZ5amMXcJRVW9PzLyyycbb1CbzzM1ZMXtACzecaWYsLGfSQC483j9mwxtArD"
            },
        ) as r:
            print("STATUS:", r.status_code)
            async for line in r.aiter_lines():
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    parsed = json.loads(data_str)
                    delta = parsed.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        full_content += content
                except:
                    pass
            print(f"FULL CONTENT: '{full_content}'")
            print(f"CONTENT LENGTH: {len(full_content)}")


asyncio.run(test_non_stream())
print("\n=== STREAM TEST ===\n")
asyncio.run(test_stream())

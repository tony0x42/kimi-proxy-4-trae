import asyncio
import json
import ssl

import httpx
from openai import AsyncOpenAI


async def test_stream():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    http_client = httpx.AsyncClient(verify=ctx)
    client = AsyncOpenAI(
        api_key="sk-kimi-xxqTZZ5amMXcJRVW9PzLyyycbb1CbzzM1ZMXtACzecaWYsLGfSQC483j9mwxtArD",
        base_url="https://127.0.0.1:8443/v1",
        http_client=http_client,
    )

    print("=== STREAM TEST ===")
    full_content = ""
    try:
        stream = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": "say hi"}],
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                full_content += delta.content
                print(delta.content, end="", flush=True)
            print(f"  [delta: role={delta.role} content={repr(delta.content)} reason={getattr(delta, 'reasoning_content', 'N/A')} finish={chunk.choices[0].finish_reason}]")
        print(f"\n\nFULL CONTENT: '{full_content}'")
    except Exception as e:
        print(f"\nERROR: {type(e).__name__}: {e}")
    finally:
        await http_client.aclose()


async def test_non_stream():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    http_client = httpx.AsyncClient(verify=ctx)
    client = AsyncOpenAI(
        api_key="sk-kimi-xxqTZZ5amMXcJRVW9PzLyyycbb1CbzzM1ZMXtACzecaWYsLGfSQC483j9mwxtArD",
        base_url="https://127.0.0.1:8443/v1",
        http_client=http_client,
    )

    print("=== NON-STREAM TEST ===")
    try:
        resp = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": "say hi"}],
            stream=False,
        )
        print(f"Response: {resp}")
        print(f"Content: '{resp.choices[0].message.content}'")
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
    finally:
        await http_client.aclose()


asyncio.run(test_non_stream())
print()
asyncio.run(test_stream())

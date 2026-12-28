import aiohttp
from openai import AsyncOpenAI

BASE_URL = "https://api.deepseek.com"
WEB_TOOLS = [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}]


class DeepSeek:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = AsyncOpenAI(api_key=api_key or "missing", base_url=BASE_URL, timeout=60, max_retries=1)

    async def chat(self, messages, model="deepseek-flash", max_tokens=2000, temperature=0.8, web=False) -> str:
        kwargs = {}
        if web and model == "deepseek-flash":  # the web tools only exist for flash
            kwargs["tools"] = WEB_TOOLS
        response = await self.client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            extra_body={"thinking": {"type": "disabled"}},
            **kwargs,
        )
        return response.choices[0].message.content or ""

    async def find_images(self, query: str, count: int = 6) -> list[str]:
        """Search the web for pictures and return temporary image links."""
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
            async with session.post(
                f"{BASE_URL}/v1/tools/search",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"type": "text_to_image", "query": query, "count": count},
            ) as response:
                response.raise_for_status()
                results = (await response.json())["results"]
        return [r["image"]["url"] for r in results if (r.get("image") or {}).get("url")]

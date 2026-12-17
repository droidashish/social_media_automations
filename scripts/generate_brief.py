import asyncio
import json

from app.pipeline.briefing import generate_daily_brief


async def main() -> None:
    result = await generate_daily_brief()
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())

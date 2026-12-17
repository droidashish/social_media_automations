import asyncio
import json

from app.pipeline.briefing import build_and_send_daily_brief


async def main() -> None:
    try:
        result = await build_and_send_daily_brief()
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, indent=2))
        raise SystemExit(1) from exc
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())

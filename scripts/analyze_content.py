import asyncio
import json

from app.pipeline.analysis import analyze_pending


async def main() -> None:
    try:
        report = await analyze_pending()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2))
        raise SystemExit(1) from exc
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())

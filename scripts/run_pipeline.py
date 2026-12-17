import asyncio
import json

from app.pipeline.ingestion import collect_and_persist


async def main() -> None:
    report = await collect_and_persist()
    print(json.dumps(report, indent=2, default=str))
    if report["errors"] and report["persisted"] == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())

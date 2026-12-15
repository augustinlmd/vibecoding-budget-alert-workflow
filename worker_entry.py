import asyncio
import mistralai.workflows as workflows

async def main() -> None:
    wfs = workflows.discover_all_workflows_in_package("workflows")
    await workflows.run_worker(wfs)

if __name__ == "__main__":
    asyncio.run(main())

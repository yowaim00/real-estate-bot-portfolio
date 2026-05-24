from __future__ import annotations

import argparse
import asyncio
import sys

from config import AppConfig
from orchestrator.pipeline import MISPipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Real Estate MIS Automation")
    parser.add_argument("--run-tag", default="2hour", help="Run label e.g. 2hour or eod")
    return parser.parse_args()


async def _run() -> None:
    args = parse_args()
    config = AppConfig()
    config.run_tag = args.run_tag

    pipeline = MISPipeline(config)
    artifacts = await pipeline.run()
    print("\n=== MIS AUTOMATION COMPLETE ===")
    print(f"Excel: {artifacts.excel_file if artifacts.excel_file else 'Skipped'}")
    print(f"Dashboard HTML: {artifacts.dashboard_html}")
    print(f"Dashboard Screenshot: {artifacts.dashboard_png}")
    print(f"Metrics JSON: {artifacts.metrics_json}")
    for name, file in artifacts.cleaned_csvs.items():
        print(f"{name.title()} CSV: {file}")


def main() -> int:
    try:
        asyncio.run(_run())
        return 0
    except KeyboardInterrupt:
        print("Interrupted by user.")
        return 130
    except Exception as exc:  # noqa: BLE001
        print(f"Pipeline failed: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())


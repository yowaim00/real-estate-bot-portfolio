from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from playwright.async_api import async_playwright


@dataclass
class ScreenshotResult:
    image_path: Path


class DashboardScreenshotService:
    def __init__(self, logger):
        self.logger = logger

    async def run(self, html_file: Path, output_dir: Path) -> ScreenshotResult:
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / "mis_dashboard.png"

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
            await page.goto(html_file.resolve().as_uri(), wait_until="networkidle")
            await page.screenshot(path=str(target), full_page=True)
            await browser.close()

        self.logger.info("Dashboard screenshot captured: %s", target)
        return ScreenshotResult(image_path=target)


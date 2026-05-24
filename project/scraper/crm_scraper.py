from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import pandas as pd
from playwright.async_api import BrowserContext, Page, TimeoutError, async_playwright

from config import CRMConfig, DatasetConfig
from utils.retry import async_retry


@dataclass
class ScrapeResult:
    datasets: Dict[str, Path]


class CRMScraper:
    def __init__(self, config: CRMConfig, datasets: List[DatasetConfig], raw_dir: Path, logger):
        self.config = config
        self.datasets = datasets
        self.raw_dir = raw_dir
        self.logger = logger

    async def run(self) -> ScrapeResult:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.config.headless)
            context = await self._build_context(browser)
            page = await context.new_page()
            page.set_default_timeout(self.config.timeout_ms)
            await self._login_if_needed(page)

            output: Dict[str, Path] = {}
            for ds in self.datasets:
                self.logger.info("Scraping dataset: %s", ds.name)
                file_path = await self._scrape_dataset_with_retry(page, ds)
                output[ds.name] = file_path

            await context.storage_state(path=self.config.storage_state)
            await context.close()
            await browser.close()
            return ScrapeResult(datasets=output)

    async def _build_context(self, browser) -> BrowserContext:
        for state_path in self._candidate_storage_states():
            if state_path.exists():
                self.logger.info("Using CRM storage state: %s", state_path)
                return await browser.new_context(storage_state=str(state_path), accept_downloads=True)
        return await browser.new_context(accept_downloads=True)

    async def _login_if_needed(self, page: Page) -> None:
        async def _attempt() -> None:
            await page.goto(f"{self.config.base_url}/dashboard", wait_until="domcontentloaded")
            if await self._is_logged_in(page):
                self.logger.info("CRM session reused from storage state.")
                return

            if not self.config.username or not self.config.password:
                raise RuntimeError("CRM login required but CRM_USERNAME/CRM_PASSWORD is missing.")

            self.logger.info("CRM login required; performing credential login.")
            await page.goto(f"{self.config.base_url}{self.config.login_path}", wait_until="domcontentloaded")
            await self._fill_first_matching(
                page,
                selectors=[
                    "input[name='username']",
                    "input[name='email']",
                    "input[type='email']",
                    "input[placeholder*='User']",
                    "input[placeholder*='Email']",
                ],
                value=self.config.username,
                field_name="username/email",
            )
            await self._fill_first_matching(
                page,
                selectors=[
                    "input[name='password']",
                    "input[type='password']",
                    "input[placeholder*='Password']",
                ],
                value=self.config.password,
                field_name="password",
            )
            await self._click_first_matching(
                page,
                selectors=[
                    "button:has-text('Login')",
                    "button:has-text('Sign in')",
                    "button[type='submit']",
                    "input[type='submit']",
                ],
                field_name="login button",
            )
            try:
                await page.wait_for_url("**/dashboard", timeout=10_000)
            except TimeoutError:
                # Some SPAs do not change URL immediately after auth.
                pass
            await page.wait_for_timeout(2000)
            if not await self._is_logged_in(page):
                raise RuntimeError(
                    "Login attempt finished but session still appears unauthenticated. "
                    "This CRM may require OTP/manual verification. Refresh session state and rerun."
                )
            self.logger.info("CRM login successful.")

        await async_retry(_attempt, attempts=self.config.max_retries)

    async def _is_logged_in(self, page: Page) -> bool:
        if "login" in page.url.lower():
            return False
        positive_selectors = [
            "a:has-text('Dashboard')",
            "a:has-text('Lead')",
            "a:has-text('Deals')",
            "button:has-text('Advanced Filter')",
            "[data-icon='logout']",
        ]
        for selector in positive_selectors:
            loc = page.locator(selector)
            if await loc.count() > 0:
                return True
        return False

    async def _fill_first_matching(self, page: Page, selectors: list[str], value: str, field_name: str) -> None:
        for selector in selectors:
            loc = page.locator(selector).first
            if await loc.count() > 0:
                await loc.fill(value)
                return
        raise RuntimeError(f"Unable to find {field_name} input using configured selectors.")

    async def _click_first_matching(self, page: Page, selectors: list[str], field_name: str) -> None:
        for selector in selectors:
            loc = page.locator(selector).first
            if await loc.count() > 0:
                await loc.click()
                return
        raise RuntimeError(f"Unable to find {field_name} using configured selectors.")

    def _candidate_storage_states(self) -> list[Path]:
        primary = Path(self.config.storage_state)
        project_dir = Path(__file__).resolve().parents[1]
        legacy = project_dir.parent / "auth.json"
        candidates = [primary]
        if legacy != primary:
            candidates.append(legacy)
        return candidates

    async def _scrape_dataset_with_retry(self, page: Page, ds: DatasetConfig) -> Path:
        async def _attempt() -> Path:
            return await self._scrape_dataset(page, ds)

        return await async_retry(_attempt, attempts=self.config.max_retries)

    async def _scrape_dataset(self, page: Page, ds: DatasetConfig) -> Path:
        url = f"{self.config.base_url}{ds.url_path}"
        await page.goto(url, wait_until="domcontentloaded")
        await self._apply_common_filters(page, ds)

        if ds.mode == "export":
            return await self._export_csv(page, ds.name)
        return await self._table_to_csv(page, ds.name, ds)

    async def _apply_common_filters(self, page: Page, ds: DatasetConfig) -> None:
        try:
            if await page.locator(ds.page_size_selector).count() > 0:
                await page.locator(ds.page_size_selector).first.select_option(ds.page_size_value)
                await asyncio.sleep(1.2)
        except TimeoutError:
            self.logger.warning("Could not set page size for %s", ds.name)

    async def _export_csv(self, page: Page, dataset_name: str) -> Path:
        target_path = self.raw_dir / f"RAW_{dataset_name.title()}.csv"
        export_button = page.get_by_role("button", name="Export")
        if await export_button.count() == 0:
            raise RuntimeError(f"Export button not found for dataset: {dataset_name}")

        async with page.expect_download(timeout=self.config.timeout_ms) as dl:
            await export_button.first.click()
        await dl.value.save_as(str(target_path))
        self.logger.info("Downloaded export for %s -> %s", dataset_name, target_path)
        return target_path

    async def _table_to_csv(self, page: Page, dataset_name: str, ds: DatasetConfig) -> Path:
        rows_collected: list[list[str]] = []
        headers: list[str] = []

        for _ in range(1, 200):
            if not headers:
                th = page.locator(f"{ds.table_selector} thead th")
                headers = [t.strip() for t in await th.all_inner_texts()]

            rows = page.locator(f"{ds.table_selector} tbody tr")
            row_count = await rows.count()
            for idx in range(row_count):
                cells = rows.nth(idx).locator("td")
                values = [v.strip() for v in await cells.all_inner_texts()]
                if not any(values):
                    continue
                normalized = self._normalize_row(values, headers)
                if normalized is None:
                    continue
                rows_collected.append(normalized)

            next_button = page.locator(ds.next_page_selector)
            if await next_button.count() == 0:
                break
            disabled = await next_button.first.get_attribute("disabled")
            if disabled is not None:
                break
            await next_button.first.click()
            await asyncio.sleep(1.2)

        if not rows_collected:
            self.logger.warning("No rows found for %s.", dataset_name)

        if headers:
            safe_rows = [self._force_width(r, len(headers)) for r in rows_collected]
            df = pd.DataFrame(safe_rows, columns=headers)
        else:
            df = pd.DataFrame(rows_collected)
        df = df.loc[:, [c for c in df.columns if "select" not in str(c).lower() and "action" not in str(c).lower()]]
        out_path = self.raw_dir / f"RAW_{dataset_name.title()}.csv"
        df.to_csv(out_path, index=False, encoding="utf-8-sig")
        self.logger.info("Saved table scrape for %s -> %s (%s rows)", dataset_name, out_path, len(df))
        return out_path

    def _normalize_row(self, values: list[str], headers: list[str]) -> list[str] | None:
        # Skip obvious non-data rows like "No data", "Loading..." rendered in one cell.
        if len(values) == 1:
            text = values[0].strip().lower()
            if text in {"no data", "no records found", "loading...", "loading"}:
                return None
        if not headers:
            return values
        return self._force_width(values, len(headers))

    @staticmethod
    def _force_width(values: list[str], width: int) -> list[str]:
        if len(values) == width:
            return values
        if len(values) > width:
            return values[:width]
        return values + [""] * (width - len(values))


def today_range() -> tuple[datetime, datetime]:
    now = datetime.now()
    return now.replace(day=1), now


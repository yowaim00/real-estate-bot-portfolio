from __future__ import annotations

from pathlib import Path
from typing import Iterable

from playwright.async_api import async_playwright

from config import WhatsAppConfig


class WhatsAppSender:
    def __init__(self, config: WhatsAppConfig, logger):
        self.config = config
        self.logger = logger

    async def send(self, message: str, attachments: Iterable[Path]) -> None:
        if not self.config.enabled:
            self.logger.info("WhatsApp sending disabled. Skipping.")
            return
        if not self.config.group_name:
            raise RuntimeError("WHATSAPP_GROUP_NAME is required when WhatsApp is enabled.")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=False)
            state_path = Path(self.config.storage_state)
            context = (
                await browser.new_context(storage_state=str(state_path))
                if state_path.exists()
                else await browser.new_context()
            )
            page = await context.new_page()
            page.set_default_timeout(self.config.timeout_ms)

            await page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
            await self._open_chat(page, self.config.group_name)
            await self._send_text(page, f"{self.config.message_prefix}\n{message}")
            await self._send_attachments(page, attachments)

            await context.storage_state(path=str(state_path))
            await context.close()
            await browser.close()
            self.logger.info("WhatsApp message and attachments sent.")

    async def _open_chat(self, page, group_name: str) -> None:
        search = page.get_by_role("textbox", name="Search input textbox")
        await search.fill(group_name)
        await page.get_by_role("button", name=group_name).first.click()

    async def _send_text(self, page, message: str) -> None:
        composer = page.locator("div[contenteditable='true'][data-tab='10']").first
        await composer.click()
        await composer.fill(message)
        await page.keyboard.press("Enter")

    async def _send_attachments(self, page, attachments: Iterable[Path]) -> None:
        files = [str(p.resolve()) for p in attachments if p.exists()]
        if not files:
            self.logger.warning("No valid files found for WhatsApp attachment.")
            return

        attach_button = page.locator("span[data-icon='plus-rounded']").first
        await attach_button.click()
        chooser = page.locator("input[type='file']").first
        await chooser.set_input_files(files)
        await page.locator("span[data-icon='send']").last.click()


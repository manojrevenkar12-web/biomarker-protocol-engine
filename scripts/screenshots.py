"""Screenshots of the review console for the README: python scripts/screenshots.py [base_url] [out_dir]. Needs Playwright and a running `next start`."""
import asyncio
import os
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000"
OUT = sys.argv[2] if len(sys.argv) > 2 else "docs/screens"


async def main() -> None:
    async with async_playwright() as p:
        exe = os.environ.get("CHROME")
        b = await p.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])
        page = await b.new_page(viewport={"width": 1320, "height": 980}, reduced_motion="reduce")
        await page.goto(BASE, wait_until="networkidle")
        await page.get_by_text("Call today").wait_for()
        await page.get_by_role("button", name="Source:").first.click()
        await page.wait_for_timeout(300)
        await page.screenshot(path=f"{OUT}/urgent-case.png", full_page=True)
        await page.get_by_role("button", name="New lab, unfamiliar names").first.click()
        await page.wait_for_timeout(300)
        await page.screenshot(path=f"{OUT}/new-lab-case.png", full_page=True)
        await page.get_by_role("tab", name="Should it ship?").click()
        await page.wait_for_timeout(300)
        await page.screenshot(path=f"{OUT}/release.png", full_page=True)
        await b.close()


asyncio.run(main())

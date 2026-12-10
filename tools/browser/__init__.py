import asyncio
import os
import time
from typing import Any, Dict, List, Optional
from tools.vision.som_annotator import SetOfMarksAnnotator

class UniversalBrowserPrimitive:
    """General-purpose web perception and interaction via persistent ARIA + Set-of-Marks snapshots."""

    INTERACTIVE_ROLES = {
        "button", "link", "textbox", "searchbox", "combobox",
        "checkbox", "radio", "menuitem", "tab", "option",
    }

    _playwright = None
    _browser = None
    _page = None

    @classmethod
    def parse_interactive_nodes(cls, snapshot: Dict[str, Any]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []

        def _walk(node: Dict[str, Any]):
            if not isinstance(node, dict):
                return
            role = (node.get("role") or "").lower()
            name = (node.get("name") or "").strip()
            if role in cls.INTERACTIVE_ROLES and name:
                results.append({"role": role, "name": name})
            for child in node.get("children", []):
                _walk(child)

        _walk(snapshot)
        return results

    @classmethod
    async def _ensure_page(cls):
        if cls._page is not None and not cls._page.is_closed():
            return cls._page
        from playwright.async_api import async_playwright

        cls._playwright = await async_playwright().start()
        cls._browser = await cls._playwright.chromium.launch(headless=False)
        cls._page = await cls._browser.new_page()
        return cls._page

    @classmethod
    async def close_session(cls):
        if cls._browser:
            await cls._browser.close()
        if cls._playwright:
            await cls._playwright.stop()
        cls._page = None
        cls._browser = None
        cls._playwright = None

    async def execute_browser_action(
        self,
        url: Optional[str] = None,
        role: Optional[str] = None,
        name: Optional[str] = None,
        action: str = "inspect",
        text: Optional[str] = None,
        coords: Optional[Dict[str, int]] = None,
        capture_screenshot: bool = True,
    ) -> Dict[str, Any]:
        """Executes generic ARIA, scroll, wait, or coordinate actions on a persistent Playwright page."""
        try:
            page = await self._ensure_page()
            if url:
                await page.goto(url, wait_until="domcontentloaded", timeout=20000)

            if action == "scroll":
                delta_y = -600 if (text or "").lower() == "up" else 600
                await page.mouse.wheel(0, delta_y)
                await asyncio.sleep(0.4)
            elif action == "wait":
                await asyncio.sleep(1.0)
            elif action == "click_coords" and coords:
                await page.mouse.click(coords["x"], coords["y"])
            elif role and name and action == "click":
                await page.get_by_role(role, name=name).first.click(timeout=8000)
            elif role and name and action == "fill" and text is not None:
                await page.get_by_role(role, name=name).first.fill(text, timeout=8000)
                if text.endswith("\n"):
                    await page.keyboard.press("Enter")

            snapshot = await page.accessibility.snapshot() or {}
            interactive = self.parse_interactive_nodes(snapshot)

            screenshot_path = None
            marks: List[Dict[str, Any]] = []
            if capture_screenshot:
                os.makedirs("workspace/captures", exist_ok=True)
                raw_path = os.path.join("workspace/captures", f"web_{int(time.time() * 1000)}.png")
                await page.screenshot(path=raw_path)
                for idx, el in enumerate(interactive[:20], start=1):
                    try:
                        box = await page.get_by_role(el["role"], name=el["name"]).first.bounding_box(timeout=500)
                        if box:
                            marks.append({
                                "mark_id": idx,
                                "role": el["role"],
                                "name": el["name"],
                                "bbox": [box["x"], box["y"], box["width"], box["height"]],
                            })
                    except Exception:
                        continue
                screenshot_path = SetOfMarksAnnotator.annotate_image(raw_path, marks) or raw_path

            return {
                "status": "success",
                "url": page.url,
                "screenshot": screenshot_path,
                "marks": marks,
                "interactive_elements": interactive,
            }
        except Exception as exc:
            return {"status": "error", "reason": str(exc)}

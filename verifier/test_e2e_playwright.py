# SPDX-License-Identifier: MIT
"""Browser end-to-end checks for the Docker Compose stack.

These tests need a running stack (BUOY_E2E_BASE_URL, default
http://localhost:8080) and Playwright Chromium. When either is unavailable
the module skips with an explicit reason instead of pretending to run.
"""

from __future__ import annotations

import os
import urllib.request

import pytest

BASE_URL = os.environ.get("BUOY_E2E_BASE_URL", "http://localhost:8080")

playwright = pytest.importorskip("playwright.sync_api")


def _stack_reachable() -> bool:
    try:
        with urllib.request.urlopen(BASE_URL + "/api/health", timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


@pytest.fixture(scope="module")
def page():
    if not _stack_reachable():
        pytest.skip(f"stack not reachable at {BASE_URL}; start docker compose first")
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        pg = browser.new_page()
        pg.goto(BASE_URL)
        yield pg
        browser.close()


def test_board_renders_buoy_rows(page) -> None:
    page.wait_for_selector("table tbody tr")
    assert page.locator("table tbody tr").count() == 20
    assert "BY-001" in page.content()


def test_pagination_shows_page_two_rows(page) -> None:
    page.get_by_role("button", name="Next page").click()
    page.wait_for_function(
        "() => document.body.innerText.includes('BY-021')"
    )
    assert "BY-021" in page.content()

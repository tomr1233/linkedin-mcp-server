"""Browser-DOM tests for waking the reactions list.

``SCROLL_REACTIONS_JS`` clicks a button, and a reactor row can hold buttons of
its own (connect, follow) that must never be pressed. The unit suite mocks
``page.evaluate``, so only these tests run the script. The markup is synthetic:
it claims only the structure measured live in 2026-12 (a LazyColumn whose last
item holds a lone button), not LinkedIn's wording or classes. Skipped when
chromium is not installed.
"""

from __future__ import annotations

import pytest
from patchright.async_api import async_playwright

from linkedin_mcp_server.linkedin.engagement import SCROLL_REACTIONS_JS

pytestmark = [
    pytest.mark.browser_dom,
    pytest.mark.xdist_group("browser_runtime"),
]


async def clicked(page) -> list[str]:
    """Clicks recorded on the DOM: patchright evaluates in an isolated world,
    where the page's own globals are not visible."""
    raw = await page.evaluate("document.body.dataset.clicked || ''")
    return [c for c in raw.split(",") if c]


@pytest.fixture
async def dom_page():
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(channel="chromium", headless=True)
            page = await browser.new_page()
        except Exception as exc:  # browser binary missing
            pytest.skip(f"chromium unavailable: {exc}")
        try:
            yield page
        finally:
            await browser.close()


def _row(slug: str) -> str:
    return (
        f'<div><a href="/in/{slug}/"><p>{slug}</p></a>'
        f"<button onclick=\"record('row:{slug}')\">x</button></div>"
    )


def _list(items: str) -> str:
    return (
        "<!DOCTYPE html><html><body><script>function record(what) { document.body.dataset.clicked = `${document.body.dataset.clicked || ''}${what},`; }</script>"
        '<dialog open><div data-component-type="LazyColumn" '
        f'style="height:200px;overflow:auto">{items}</div></dialog></body></html>'
    )


MORE = "<div><button onclick=\"record('more')\">y</button></div>"
PLACEHOLDER = '<div data-lazy-mount-id=""><div></div></div>'


async def test_an_empty_list_has_its_trailing_button_clicked(dom_page):
    """The shape measured live: a placeholder, then a lone button."""
    await dom_page.set_content(_list(PLACEHOLDER + MORE))

    await dom_page.evaluate(SCROLL_REACTIONS_JS)

    assert await clicked(dom_page) == ["more"]


async def test_a_reactor_rows_buttons_are_never_clicked(dom_page):
    await dom_page.set_content(_list(_row("ada") + _row("grace") + MORE))

    count = await dom_page.evaluate(SCROLL_REACTIONS_JS)

    assert await clicked(dom_page) == ["more"]
    assert count == 2


async def test_a_list_ending_in_a_row_clicks_nothing(dom_page):
    """With no trailing button, the last item is a person's row."""
    await dom_page.set_content(_list(_row("ada") + _row("grace")))

    await dom_page.evaluate(SCROLL_REACTIONS_JS)

    assert await clicked(dom_page) == []


async def test_a_disabled_trailing_button_is_left_alone(dom_page):
    disabled = MORE.replace("<button ", '<button aria-disabled="true" ')
    await dom_page.set_content(_list(_row("ada") + disabled))

    await dom_page.evaluate(SCROLL_REACTIONS_JS)

    assert await clicked(dom_page) == []

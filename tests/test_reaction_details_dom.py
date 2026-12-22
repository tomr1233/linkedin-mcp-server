"""Browser-DOM tests for the control that opens a post's reactor list.

The unit suite mocks the locator, so which element the reader clicks is
whatever the double says. These cases resolve the production selector in
headless chromium against a synthetic document.

Every document here is synthetic, so each case is a claim about the selector
and never about LinkedIn's markup; the markup it imitates is described in
``linkedin/engagement.py``. Nothing reaches LinkedIn. Skipped automatically
when chromium is not installed; run locally after
``uv run patchright install chromium --no-shell``.
"""

from __future__ import annotations

from typing import Any

import pytest
from patchright.async_api import async_playwright

from linkedin_mcp_server.linkedin.engagement import _REACTION_DETAILS_SELECTOR

#: Keep every test that launches Chromium on one worker; see
#: ``test_root_content_dom.py``.
pytestmark = [
    pytest.mark.browser_dom,
    pytest.mark.xdist_group("browser_runtime"),
]


def _icons(*kinds: str) -> str:
    return "".join(
        f'<li><svg id="{kind}-consumption-ring-small" aria-hidden="true"></svg></li>'
        for kind in kinds
    )


# A comment's own reaction cluster, which opens that comment's reactions.
COMMENT = (
    '<div componentkey="replaceableComment_urn:li:comment:(activity:1,2)">'
    '<a href="https://www.linkedin.com/" data-case="comment">'
    f'<ul role="presentation">{_icons("like", "empathy")}</ul></a></div>'
)
# The facepile: avatars without an href, each opening a profile in a new tab and
# each carrying its reaction as a badge with the same icon ids.
FACEPILE = (
    '<a href="https://www.linkedin.com/" data-case="facepile">'
    '<div data-testid="ReactionFacepileCollection-urn:li:activity:1">'
    '<span role="link" tabindex="0" aria-label="x"><img alt="">'
    '<svg id="like-consumption-ring-small"></svg></span>'
    '<span role="link" tabindex="0" aria-label="x"><img alt="">'
    '<svg id="praise-consumption-ring-small"></svg></span>'
    "</div></a>"
)
# The post's own cluster, the one that opens the post's reactor list.
POST_CLUSTER = (
    '<a href="https://www.linkedin.com/" aria-labelledby="l" data-case="post">'
    '<div id="l">195</div>'
    f'<div><ul role="presentation">{_icons("like", "empathy", "praise")}</ul></div>'
    "</a>"
)


@pytest.fixture
async def dom_page():
    """Real chromium page in a fresh context, or skip when none is installed."""
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(channel="chromium", headless=True)
            page = await (await browser.new_context()).new_page()
        except Exception as exc:  # browser binary missing
            pytest.skip(f"chromium unavailable: {exc}")
        page.set_default_timeout(1500)
        try:
            yield page
        finally:
            await browser.close()


async def _cases(page: Any, body: str) -> list[str | None]:
    await page.set_content(f"<html><body><main>{body}</main></body></html>")
    locator = page.locator(_REACTION_DETAILS_SELECTOR)
    return [
        await locator.nth(i).get_attribute("data-case")
        for i in range(await locator.count())
    ]


async def test_only_the_posts_own_cluster_opens_the_reactor_list(dom_page):
    """Comment clusters and facepile badges come first and are still skipped."""
    assert await _cases(dom_page, COMMENT + FACEPILE + POST_CLUSTER) == ["post"]


async def test_a_post_without_reactions_offers_no_control(dom_page):
    """Reacted-to comments and the facepile alone are not the post's list."""
    assert await _cases(dom_page, FACEPILE + COMMENT) == []


async def test_a_cluster_outside_main_is_not_the_post(dom_page):
    await dom_page.set_content(
        f"<html><body><aside>{POST_CLUSTER}</aside></body></html>"
    )
    assert await dom_page.locator(_REACTION_DETAILS_SELECTOR).count() == 0

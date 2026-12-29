"""Fixtures for the browser checks of ``docs/index.html``.

Opt-in: ``uv sync --extra dev --extra e2e`` then ``uv run pytest -m e2e``.
The page serves its own Three.js and fonts, so no network connection is needed.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs"


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        """Keep request logs out of the test output."""


class _Server(ThreadingHTTPServer):
    #: The page asks for some forty files at once. The usual queue of 5 refuses some of them when
    #: the machine is busy, and the page then stops with a loading error.
    request_queue_size = 128


@pytest.fixture(scope="session")
def page_url() -> Iterator[str]:
    """Serve ``docs/`` on a free local port."""
    server = _Server(("127.0.0.1", 0), partial(_QuietHandler, directory=str(DOCS)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/index.html?debug=1"
    server.shutdown()


@pytest.fixture(scope="session")
def browser() -> Iterator[object]:
    """One Chromium for the whole run."""
    sync_api = pytest.importorskip("playwright.sync_api", reason="needs the 'e2e' extra")
    with sync_api.sync_playwright() as p:
        # Use the GPU where there is one: software rendering makes this suite far slower.
        instance = p.chromium.launch(
            args=["--use-angle=default", "--enable-gpu", "--ignore-gpu-blocklist"]
        )
        yield instance
        instance.close()


def _open(browser, url: str, **context_options):
    context = browser.new_context(viewport={"width": 1366, "height": 768}, **context_options)
    page = context.new_page()
    page.amh5_errors = []
    page.on("pageerror", lambda e: page.amh5_errors.append(str(e)))
    page.on("console", lambda m: page.amh5_errors.append(m.text) if m.type == "error" else None)
    page.goto(url)
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    return page


@pytest.fixture
def page(browser, page_url, request) -> Iterator[object]:
    """A freshly loaded page that must finish without any script or console error.

    Tests marked ``still`` look at where things end up, not at how they move. Their page skips
    camera flights and other motion, as it does for a visitor who asks for reduced motion.
    """
    still = {"reduced_motion": "reduce"} if request.node.get_closest_marker("still") else {}
    page = _open(browser, page_url, **still)
    yield page
    errors = list(page.amh5_errors)
    page.context.close()
    assert errors == []


@pytest.fixture
def touch_page(browser, page_url) -> Iterator[object]:
    """As ``page``, on an emulated touch screen."""
    page = _open(browser, page_url, has_touch=True)
    yield page
    page.context.close()

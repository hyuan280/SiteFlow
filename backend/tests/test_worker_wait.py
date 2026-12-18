import asyncio
from unittest.mock import AsyncMock

import pytest

from app.features.catalog import ActionWaitConfig
from worker import executor


async def run_wait(page, config, cancel=None):
    return await executor._run_step(
        page, {"feature_type": "action.wait", "config": config},
        None, None, None, cancel, None, "general",
    )


def test_appearance_requires_a_target():
    with pytest.raises(ValueError, match="至少填写"):
        ActionWaitConfig(mode="appearance")


def test_legacy_duration_still_sleeps(monkeypatch):
    sleep = AsyncMock(return_value=True)
    monkeypatch.setattr(executor, "_sleep", sleep)
    assert asyncio.run(run_wait(None, {"seconds": 4})) == ("success", "等待 4 秒", {})
    sleep.assert_awaited_once_with(4, None)


@pytest.mark.parametrize("match", ["selector", "text"])
def test_wait_appearance_accepts_either_target_after_an_update(monkeypatch, match):
    class Locator:
        def nth(self, index):
            return self

        async def count(self):
            return 1

        async def is_visible(self):
            return updated and match == "selector"

        async def inner_text(self, **kwargs):
            return "Welcome, READY!" if updated and match == "text" else "Loading"

    class Page:
        def locator(self, selector):
            return Locator()

    updated = False

    async def update_page(seconds, cancel):
        nonlocal updated
        assert not updated
        updated = True
        return True

    monkeypatch.setattr(executor, "_sleep", update_page)
    status, _, data = asyncio.run(run_wait(Page(), {
        "mode": "appearance", "seconds": 300,
        "target_selector": ["#ready"], "target_text": ["ready"],
    }))
    assert status == "success"
    assert data == {"matched": match}


def test_appearance_wait_uses_caller_timeout_and_accepts_cancel():
    class Page:
        def locator(self, selector):
            return self

        async def inner_text(self, **kwargs):
            return "Loading"

    async def run():
        config = {"mode": "appearance", "target_text": ["ready"]}
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(run_wait(Page(), config), timeout=0.02)
        cancel = asyncio.Event()
        cancel.set()
        assert (await run_wait(Page(), config, cancel))[0] == "canceled"

    asyncio.run(run())

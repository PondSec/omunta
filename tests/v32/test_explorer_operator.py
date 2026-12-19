"""PAY-001e: real Explorer proxy and Chromium, synthetic node responses."""
import asyncio
import shutil

import pytest

from omunta.explorer.server import STATIC, build
from omunta.http import Router, jsonr, serve, static_handler
from omunta.node.custody import diagnose

playwright = pytest.importorskip("playwright.async_api")


@pytest.mark.skipif(not shutil.which("chromium"), reason="requires system Chromium")
def test_operator_explorer():
    asyncio.run(check_explorer())


async def check_explorer():
    op = "a" * 64
    rnd = {"slot": 42, "full_assigned": [op], "full_delivered": []}
    events = [{"type": "registry", "step": 34, "effects": {"round": rnd}}]
    data = {
        "/v1/status": {"halted": {}, "name": "local", "step": 34},
        "/v1/rewards": {"profile": "v24-open", "local_operator": op, "audit_payable_atoms": 0,
                        "assignment": {"operators": [op], "slot": 43}},
        "/v1/guardian/" + op: {"status": "active", "service": 17, "available": 123456789, "locked": 1},
        "/v1/rewards/diagnosis": diagnose(events, {}, op),
    }
    node = Router()

    async def reply(req):
        return jsonr(data[req.path])

    for path in data:
        node.get(path)(reply)

    async with await serve(node, "127.0.0.1", 0) as upstream:
        proxy = build(f"http://127.0.0.1:{upstream.sockets[0].getsockname()[1]}")
        async with await serve(proxy, "127.0.0.1", 0, fallback=static_handler(STATIC)) as server:
            url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
            async with playwright.async_playwright() as pw:
                browser = await pw.chromium.launch(executable_path=shutil.which("chromium"))
                page = await browser.new_page(locale="de-DE")
                page.set_default_timeout(5000)
                await page.goto(url + "/#/rewards")
                await page.get_by_text("Keine eigene Lieferung", exact=False).wait_for()
                values = await page.locator("dd").all_text_contents()
                assert values[:7] == [op, "active", "42", "43", "17", "1,23456789 OMT", "0,00000001 OMT"]
                data["/v1/rewards/diagnosis"] = diagnose([], {}, op)
                data["/v1/rewards"]["assignment"]["operators"] = []
                await page.reload()
                await page.get_by_text("Abrufbar", exact=True).wait_for()
                values = await page.locator("dd").all_text_contents()
                assert values[2:4] == ["unbekannt"] * 2 and values[7] == "unbekannt"
                await browser.close()

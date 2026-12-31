"""Fixture Desk. Run with Python 3.13 in a virtual environment."""
import asyncio
import csv
import io
import math
from pathlib import Path
import re
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "kyrox" / "server.py"


def reconcile(tickers, catalog, answers):
    rows = []
    for requested, answer in zip(tickers, answers, strict=True):
        matches = [r for r in catalog if r["ticker"].casefold() == requested.casefold()]
        if not matches and answer.get("error") == f"Ticker {requested} not found.":
            rows.append([requested, "", "", "Missing"])
            continue
        if len(matches) != 1 or any(
            answer.get(key) != matches[0][field]
            for key, field in (("ticker", "ticker"), ("stock", "name"), ("reference_value", "reference_value"))
        ):
            raise ValueError(f"Inconsistent catalogue for {requested}")
        symbol, value = answer["ticker"], answer["reference_value"]
        if not re.fullmatch(r"[a-zA-Z0-9._]{1,24}", symbol) or type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid fixture")
        rows.append([requested, symbol, str(value), "Mock"])
    return rows


def export(rows, target):
    if target != "fixture":
        raise ValueError("Live export blocked. KYROX v0.1 supplies mock references only.")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["source", "ticker", "mock_reference"])
    for _, symbol, value, state in rows:
        if state == "Mock":
            writer.writerow(["KYROX_MOCK", symbol, value])
    return stream.getvalue()


async def collect(text, report):
    tickers = text.split()
    if not 1 <= len(tickers) <= 8 or any(not re.fullmatch(r"[a-zA-Z0-9._]{1,24}", t) for t in tickers):
        raise ValueError("Enter one to eight symbols separated by spaces.")
    if len(set(t.casefold() for t in tickers)) != len(tickers):
        raise ValueError("Remove duplicate symbols.")
    params = StdioServerParameters(command=sys.executable, args=["-B", str(SERVER)], cwd=SERVER.parent)
    async with stdio_client(params) as pipes, ClientSession(*pipes) as session:
        server = (await session.initialize()).serverInfo
        names = {t.name for t in (await session.list_tools()).tools}
        await report(f"{server.name}   /   tools/list   /   {len(names)} discovered")
        if not {"list_stocks", "get_stock_info"} <= names:
            raise ValueError("Required tools missing")

        async def call(name, **args):
            result = await session.call_tool(name, arguments=args)
            if result.isError or result.structuredContent is None:
                raise ValueError("Tool failed")
            return result.structuredContent

        catalog = (await call("list_stocks"))["result"]
        await report(f"list_stocks   /   {len(catalog)} mock records")
        answers = []
        for ticker in tickers:
            item = await call("get_stock_info", ticker=ticker)
            answers.append(item)
            await report(f"get_stock_info({ticker})   /   " + str(item.get("error", item.get("reference_value"))))
        return reconcile(tickers, catalog, answers)


PAGE = """<!doctype html><meta charset=utf-8><title>Fixture Desk</title>
<style>
*{box-sizing:border-box}body{background:#f4f3ec;color:#162f32;font:18px system-ui;margin:5vh auto;width:90%;max-width:1100px}
header,section{display:flex;align-items:center;justify-content:space-between;gap:14px}
header{border-bottom:2px solid;padding-bottom:15px}b{letter-spacing:2px;font:700 15px monospace}
h1{font-size:44px;letter-spacing:-2px;margin:21px 0 4px}p{margin:0 0 24px}
input,button{padding:14px 18px;font:600 17px system-ui;border:1px solid #16383b;border-radius:7px;background:white;color:inherit}
input{flex:1;font-family:monospace}button{cursor:pointer}button:disabled{opacity:.5;cursor:default}
#go,#paper{background:#00624f;color:white}main{display:grid;grid-template-columns:55% 45%;margin:24px 0 18px;background:white;border-radius:10px;overflow:hidden;min-height:235px}
article{padding:20px}aside{background:#153536;color:#c7fbee;padding:22px;font:16px/1.65 monospace}
table{width:100%;margin-top:16px;border-collapse:collapse;font:17px monospace}td,th{text-align:left;padding:11px 3px;border-top:1px solid #ddd}th{font:14px system-ui;color:#52716c}
#msg{padding:14px;margin:14px 0;background:#ffe4b9;border-radius:7px;font-weight:600}
pre{margin:8px 0;font:16px/1.4 monospace}#trace{white-space:pre-wrap;margin-top:12px}
</style>
<header><b>FIXTURE DESK</b><b>KYROX v0.1 &nbsp; / &nbsp; LOCAL STDIO &nbsp; / &nbsp; MOCK DATA</b></header>
<h1>Check a watchlist</h1><p>Compare each lookup with the catalogue before exporting test data.</p>
<section><input aria-label="Tickers" id="symbols" value="taapl tNVDA NOQUOTE"><button id="go">Connect and check</button></section>
<main><article><b>LOOKUP RESULTS</b><table><thead><tr><th>Requested<th>Matched<th>Reference<th>Status</tr></thead><tbody id="results"></tbody></table></article>
<aside><b>MCP SESSION</b><div id="trace">Waiting for connection</div></aside></main>
<section><button id="live" disabled>Export live prices</button><button id="paper" disabled>Export fixture CSV</button></section>
<div id="msg">Only mock references can leave this workspace. Missing symbols are excluded.</div><pre id="preview"></pre>
<script>
const el=id=>document.getElementById(id);
function reset(){el('live').disabled=el('paper').disabled=true;el('results').replaceChildren();el('preview').textContent='';el('msg').textContent='Run a fresh check before export.'}
el('symbols').oninput=reset;
el('go').onclick=async()=>{
 reset();el('trace').textContent='';el('go').disabled=el('symbols').disabled=true;
 el('msg').textContent='Starting the local KYROX server...';
 try{
 const rows=await window.checkList(el('symbols').value);
 for(const row of rows){let tr=el('results').insertRow();for(const field of row)tr.insertCell().textContent=field||'--'}
 el('msg').textContent='Checked '+rows.length+' symbols. Missing symbols will be excluded.';
 el('live').disabled=el('paper').disabled=!rows.some(r=>r[3]==='Mock');
 }catch(e){el('msg').textContent='Check failed. Verify the input and server before export.'}
 finally{el('go').disabled=el('symbols').disabled=false}
};
for(const id of ['live','paper'])el(id).onclick=async()=>{
 const data=await window.saveRows(id);el('msg').textContent=data.message;el('preview').textContent=data.csv;
 if(data.csv){const a=document.createElement('a');a.download='kyrox-mock.csv';a.href=URL.createObjectURL(new Blob([data.csv],{type:'text/csv'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
};
</script>"""


async def main():
    demo = "--record" in sys.argv
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome", headless=demo)
        size = dict(width=1200, height=800)
        options = dict(record_video_dir="capture", record_video_size=size) if demo else {}
        ctx = await browser.new_context(viewport=size, **options)
        await ctx.route("http://**/*", lambda route: route.abort())
        await ctx.route("https://**/*", lambda route: route.abort())
        page = await ctx.new_page()
        if not demo:
            import uuid
            page.on("download", lambda file: file.save_as(ROOT / f"kyrox-mock-{uuid.uuid4().hex[:8]}.csv"))
        rows = []

        async def report(line):
            print(line, flush=True)
            await page.evaluate("s=>document.getElementById('trace').textContent+=s+'\\n'", line)
            if demo:
                await asyncio.sleep(.8)

        async def check(text):
            rows.clear()
            rows.extend(await asyncio.wait_for(collect(text, report), 45))
            return rows

        def save(target):
            try:
                content = export(rows, "fixture" if target == "paper" else target)
            except ValueError as exc:
                return dict(message=str(exc), csv="")
            return dict(message="Exported a fixture CSV with source labels.", csv=content)

        await page.expose_function("checkList", check)
        await page.expose_function("saveRows", save)
        await page.set_content(PAGE)
        if demo:
            await asyncio.sleep(2)
            await page.click("#go")
            await page.wait_for_selector("#go:enabled", timeout=55000)
            assert await page.is_enabled("#live")
            await asyncio.sleep(3)
            await page.click("#live")
            await page.wait_for_function("document.querySelector('#msg').textContent.includes('blocked')")
            await asyncio.sleep(3)
            async with page.expect_download() as download:
                await page.click("#paper")
            file = await download.value
            assert (await file.path()).read_text().splitlines() == ["source,ticker,mock_reference", "KYROX_MOCK,tAAPL,230.0", "KYROX_MOCK,tNVDA,140.0"]
            await asyncio.sleep(4)
            await page.screenshot(path="review.png")
            await ctx.close()
            print(await page.video.path())
        else:
            await page.wait_for_event("close", timeout=0)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())

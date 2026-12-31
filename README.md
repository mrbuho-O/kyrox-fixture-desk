# Fixture Desk

[Download the unedited browser recording](./demo.webm?raw=true)

A mock price can look like a real quote in a spreadsheet. Fixture Desk checks a watchlist against the local KYROX MCP server, refuses a live export and labels every exported row with its source. The tool uses deterministic Python logic. It needs no model, wallet, secrets or RPC endpoint.

## Reproduce the recording

I tested on Windows with Python 3.13 and Google Chrome installed. Use a fresh virtual environment. Run these commands in the directory containing desk.py.

~~~sh
git clone https://github.com/SAIFew/kyrox-mcp.git kyrox
git -C kyrox checkout --detach 7128531dc24609bfdd547373efe564b6646b3528
python -m pip install "mcp==1.30.0" "web3==8.0.0" "requests>=2.32,<3" "python-dotenv>=1,<2" "playwright==1.66.1"
python -m playwright install ffmpeg
python -m unittest -v test_desk
python desk.py --record
~~~

The MCP Python SDK launches the active Python interpreter with -B and kyrox/server.py over stdio in the kyrox directory. It discovers seven tools. It calls only list_stocks and get_stock_info. The catalogue calls the company name "name" and the detail record uses "stock". The client compares those fields, ticker and reference value before allowing a fixture export.

Playwright drives a headless Chrome tab, captures the actual page in one continuous WebM under capture/ and checks the downloaded CSV. The demo pauses between operations for readability. Its timing does not measure server speed.

## Try another watchlist

Run `python desk.py` for the interactive Chrome window. Enter up to eight distinct symbols separated by spaces. Try `tTSLA taapl NOQUOTE`. Choose **Connect and check**, then **Export live prices**. The client refuses to write live data. Choose **Export fixture CSV** to save a uniquely named file beside desk.py.

The default recording uses taapl, tNVDA and NOQUOTE. The last symbol is missing, so its value stays blank and the export contains just two rows.

~~~csv
source,ticker,mock_reference
KYROX_MOCK,tAAPL,230.0
KYROX_MOCK,tNVDA,140.0
~~~

An unexpected lookup error, two matching catalogue records or a disagreement between summary and detail stops the entire export. A reference of zero remains a valid mock value. This workflow treats every KYROX v0.1 reference as mock data.

Built with AI assistance for the KYROX First Integrations program.

"""Point the frame.js dashboard resource at a new ?v= so browsers fetch the new file. Usage: python bump_resource.py 2"""
import asyncio, json, re, sys
import websockets
from build import settings

async def main(v):
    url, token_file = settings()
    token = token_file.read_text(encoding="utf-8-sig").strip()
    async with websockets.connect(url.replace("https://", "wss://").replace("http://", "ws://") + "/api/websocket") as ws:
        await ws.recv(); await ws.send(json.dumps({"type": "auth", "access_token": token})); await ws.recv()
        await ws.send(json.dumps({"id": 1, "type": "lovelace/resources"}))
        res = json.loads(await ws.recv())["result"]
        r = next(x for x in res if x["url"].startswith("/local/frame/frame.js"))
        url = re.sub(r"\?.*$", "", r["url"]) + f"?v={v}"
        await ws.send(json.dumps({"id": 2, "type": "lovelace/resources/update", "resource_id": r["id"], "url": url, "res_type": r["type"]}))
        out = json.loads(await ws.recv())
        print(r["url"], "->", url, "ok" if out.get("success") else out.get("error"))

asyncio.run(main(sys.argv[1]))

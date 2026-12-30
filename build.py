"""Build the frame dashboard and (optionally) save it to Home Assistant.

  python build.py            build frame-lite.json and check it
  python build.py --deploy   also create the /frame-lite dashboard if needed and save the config

Your own setup lives in private/ (not in git), and replaces the examples:
  private/config.yaml               ha_url: https://your-home-assistant
  private/templates/household.yaml  instead of templates/household.yaml
  private/views/*.yaml              instead of views/*.yaml
The ha_url can also come from the HA_URL environment variable. The token (a long-lived access token from
your Home Assistant profile) is read from ~/.ha-token, or HA_TOKEN_FILE.
"""
import asyncio, json, os, pathlib, sys
import yaml

HERE = pathlib.Path(__file__).parent
PRIVATE = HERE / "private"
URL_PATH = "frame-lite"


def settings():
    cfg = {}
    if (PRIVATE / "config.yaml").exists():
        cfg = yaml.safe_load((PRIVATE / "config.yaml").read_text(encoding="utf-8")) or {}
    url = os.environ.get("HA_URL") or cfg.get("ha_url")
    if not url:
        sys.exit("set ha_url in private/config.yaml (or HA_URL)")
    token_file = pathlib.Path(os.environ.get("HA_TOKEN_FILE") or cfg.get("token_file") or pathlib.Path.home() / ".ha-token")
    return url.rstrip("/"), token_file.expanduser()


def mine(path):
    """private/<path> when it exists, else the example."""
    return PRIVATE / path if (PRIVATE / path).exists() else HERE / path


# Small changes to the starter's own modules (templates/core.yaml stays a verbatim copy of upstream).
# Each one must match exactly, so an update of core.yaml that changes these lines fails the build.
PATCHES = [
    # frame_weather: forecasts from `variables.forecast` when set (current conditions and forecast
    # come from two different OpenWeatherMap entities here)
    ("frame_weather", "fx.forecast(id, 'hourly')", "fx.forecast(variables.forecast || id, 'hourly')"),
    ("frame_weather", "fx.forecast(id, 'daily')", "fx.forecast(variables.forecast || id, 'daily')"),
    # frame_next: 12-hour clock. "8:00 AM" is too wide for the big countdown, so AM/PM is set small.
    ("frame_next", "const big = running",
     "const tm = (d) => `<span class=\"hc-t\">${fx.time(d).replace(/\\s?([AP]M)$/i, '<em>$1</em>')}</span>`;\n        const big = running"),
    ("frame_next", "`${fx.time(next.to)}<small>", "`${tm(next.to)}<small>"),
    ("frame_next", ": `${fx.time(next.from)}<small>", ": `${tm(next.from)}<small>"),
    # frame_next: an all-day event on an earlier day than the next timed event is what's up next (on the
    # same day the timed one wins). Today's all-day events are listed at the foot, so they only take the
    # big spot when nothing else is coming in the next 7 days.
    ("frame_next", "if (!next) {", r"""const later = all.find((e) => e.all_day && fx.dayDiff(e.from, now) >= 1);
        const ad = next ? (later && fx.dayDiff(later.from, next.from) < 0 ? later : null)
          : later || all.find((e) => e.all_day && e.to > now);
        if (ad) {
          const ap = fx.person(ad.who), n = Math.max(0, fx.dayDiff(ad.from, now));
          const when = ad.from.toLocaleDateString(fx.lang, { weekday: 'long', month: 'long', day: 'numeric' });
          const big = n === 0 ? `<span style="font-size: .5em">${fx.t('today')}</span>` : `${n}<small>${n === 1 ? fx.t('tomorrow') : 'days'}</small>`;
          const adFoot = n ? foot : '';
          return `<div class="hero${adFoot ? ' hero--foot' : ''}" style="${fx.pstyle(ap)}">
            <div class="hero-main">
              <div class="label">${fx.t('up_next')} · ${fx.esc(ap.name)}</div>
              <div class="hero-title">${fx.esc(ad.title)}</div>
              <div class="hero-meta">All day · ${fx.esc(when)}</div>
            </div>
            <div class="hero-count num">${big}</div>
            ${adFoot}
          </div>`;
        }
        if (!next) {"""),
]


def patch(templates):
    for name, old, new in PATCHES:
        body = templates[name]["custom_fields"]["body"]
        if body.count(old) != 1:
            sys.exit(f"patch for {name} does not match core.yaml: {old!r}")
        templates[name]["custom_fields"]["body"] = body.replace(old, new)


def build():
    templates = {}
    for f in ("household.yaml", "core.yaml", "calendar.yaml", "lite.yaml"):  # later files may extend earlier ones
        templates.update(yaml.safe_load(mine(f"templates/{f}").read_text(encoding="utf-8")))
    patch(templates)
    views = []
    for f in sorted(mine("views").glob("*.yaml")):
        views += yaml.safe_load(f.read_text(encoding="utf-8"))
    used = set()
    def walk(c):
        if isinstance(c, dict):
            if c.get("type") == "custom:button-card" and "template" in c:
                used.add(c["template"])
            for v in c.values():
                walk(v)
        elif isinstance(c, list):
            for v in c:
                walk(v)
    walk(views)
    # follow template inheritance
    todo = list(used)
    while todo:
        t = templates.get(todo.pop())
        if t is None:
            continue
        parent = t.get("template")
        for p in ([parent] if isinstance(parent, str) else parent or []):
            if p not in used:
                used.add(p); todo.append(p)
    missing = sorted(u for u in used if u not in templates)
    if missing:
        sys.exit(f"missing templates: {missing}")
    # only ship templates that are used: less for the frame to load
    config = {
        "kiosk_mode": {"hide_header": True, "hide_sidebar": True},
        "button_card_templates": {k: v for k, v in templates.items() if k in used},
        "views": views,
    }
    (HERE / "frame-lite.json").write_text(json.dumps(config, indent=1), encoding="utf-8")
    print(f"built from {'private/' if (PRIVATE / 'views').exists() else 'the examples'}: {len(views)} views, templates {sorted(config['button_card_templates'])}")
    return config


async def deploy(config):
    import websockets
    url, token_file = settings()
    token = token_file.read_text(encoding="utf-8-sig").strip()
    ws_url = url.replace("https://", "wss://").replace("http://", "ws://") + "/api/websocket"
    async with websockets.connect(ws_url, max_size=1 << 26) as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "auth", "access_token": token}))
        if json.loads(await ws.recv())["type"] != "auth_ok":
            sys.exit("auth failed")
        n = 0
        async def call(msg):
            nonlocal n
            n += 1
            await ws.send(json.dumps({"id": n, **msg}))
            while True:
                r = json.loads(await ws.recv())
                if r.get("id") == n:
                    if not r.get("success"):
                        sys.exit(f"{msg['type']} failed: {r.get('error')}")
                    return r.get("result")
        dashboards = await call({"type": "lovelace/dashboards/list"})
        if not any(d.get("url_path") == URL_PATH for d in dashboards):
            await call({"type": "lovelace/dashboards/create", "url_path": URL_PATH, "title": "Frame Lite",
                        "icon": "mdi:image-frame", "show_in_sidebar": True, "require_admin": False, "mode": "storage"})
            print(f"created dashboard /{URL_PATH}")
        # helpers the dashboard needs: input_datetime.trash_out (frame_trash's Done button) and
        # input_datetime.mail_collected (frame_mail's Got it button)
        states = await call({"type": "get_states"})
        for eid, name, icon in (("input_datetime.trash_out", "Trash out", "mdi:delete-empty"),
                                ("input_datetime.mail_collected", "Mail collected", "mdi:mailbox-open-outline")):
            if any(s["entity_id"] == eid for s in states):
                continue
            await call({"type": "input_datetime/create", "name": name, "has_date": True, "has_time": True, "icon": icon})
            # a new helper starts at midnight today, which would count as "done"; start as not done
            await call({"type": "call_service", "domain": "input_datetime", "service": "set_datetime",
                        "service_data": {"datetime": "2000-01-01 00:00:00"}, "target": {"entity_id": eid}})
            print(f"created helper {eid}")
        await call({"type": "lovelace/config/save", "url_path": URL_PATH, "config": config})
        print(f"saved: {url}/{URL_PATH}/home")


if __name__ == "__main__":
    cfg = build()
    if "--deploy" in sys.argv:
        asyncio.run(deploy(cfg))

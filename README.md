# Frame Lite

A Home Assistant wall dashboard for a cheap digital photo frame, in the paper-and-ink style of
[ha-frame-starter](https://github.com/mahoneyp/ha-frame-starter). Built for a slow 10" Rockchip frame
(1200 × 800 landscape, Fully Kiosk Browser, Android System WebView 88), and it works in current browsers too.

- **Home:** big clock, weather with a "what to wear" hint and the next 12 hours, who's home, the next
  calendar event with a countdown, and the week
- **Calendar:** month view (day, 3 days and week too), in each person's colour. Tap to add an event, hold
  and drag to move one; holidays and birthdays are read-only
- **Doorbell pop-up:** when a person is seen at the door (or any sensor you pick), the camera's live view
  covers the screen for 30 seconds on whatever page is open; tap to close. Set in `frame_doorbell` (household.yaml)
- **Vacuums:** a page with one card per robot: status, battery, last clean, map, maintenance due, and
  Start/Pause, Dock and Find buttons
- **Planes overhead:** the starter's flights module, with the 3D clouds behind the flight card turned off
  (`clouds: false`) and darker planes (`brightness: 0.4`). Needs the Flightradar24 integration and `www/frame/flights.js` + `www/frame/flights/`
  copied next to frame.js
- **Mail:** turns blue with "Mail's here" when your mail automation sets an `input_datetime`, until someone
  taps Got it (stored in `input_datetime.mail_collected`, created on deploy); next to Laundry on Home
- **Night dimming:** between set hours (`dim:` in household.yaml) a black layer dims every page; a tap
  brightens it for a minute without pressing anything underneath. Done in the page, no Fully Kiosk settings
- **Trash:** weekly pickup with recycling every other week. Orange the day before, red and blinking from 7 PM (HA time zone) until
  someone taps **Done**
- **Laundry:** washer and dryer, running or idle, with low battery warnings
- **To-do list:** tap a task to tick it off (3 seconds to take it back)
- **Lights and switches:** tap toggles, drag dims, hold for details
- **Cameras:** still images that refresh every 10 s; tap for live video

## What you need

- Home Assistant with [HACS](https://hacs.xyz): **button-card**, **layout-card**, and optionally **kiosk-mode**
- The ha-frame-starter runtime in `/config/www/frame/` (`frame.js`, `frame.css`, and `calendar.js` from its
  calendar module) registered as the dashboard
  resource `/local/frame/frame.js?v=1`, and its `Frame` theme. See the starter's
  [getting started](https://github.com/mahoneyp/ha-frame-starter/blob/main/docs/getting-started.md).
- Python 3 with `pyyaml` and `websockets` (`pip install pyyaml websockets`)

## Set it up

1. Make a `private/` folder (it's in `.gitignore`) with your own setup:
   - `private/config.yaml`: `ha_url: https://your-home-assistant.example`
   - `private/templates/household.yaml`: a copy of `templates/household.yaml` with your people, calendars
     and weather
   - `private/views/`: a copy of `views/` with your own entities
2. Create a long-lived access token in your Home Assistant profile (Security tab) and save it in
   `~/.ha-token`.
3. `python build.py` builds `frame-lite.json` and checks it; `python build.py --deploy` creates the
   `/frame-lite` dashboard (UI mode) and the `input_datetime.trash_out` helper if needed, and saves it.
4. Point the frame's browser at `https://your-home-assistant/frame-lite/home`.

## Older browsers (Chrome 88 WebViews)

The starter's `frame.js` used top-level `await`, which needs Chrome 89 or newer. On older Android WebViews,
the whole runtime fails to load and every card stays blank. `www/frame/frame.js` here is the same runtime
with its startup code wrapped in an async function. Copy it over `/config/www/frame/frame.js`, then run
`python bump_resource.py 2` so browsers fetch the new file.

## How it's put together

```
templates/core.yaml        the starter's modules, unchanged; small fixes are PATCHES in build.py
templates/calendar.yaml    the starter's calendar page (optional/calendar), unchanged; needs its calendar.js
templates/lite.yaml        this dashboard's modules: frame_trash, frame_laundry, frame_todo, frame_switch, ...
templates/household.yaml   example household (people, calendars, weather)
views/                     example pages: Home, Calendar, Lights, Vacuums, Cameras
www/frame/frame.js         the starter runtime, fixed for Chrome 88
build.py                   merges it all into one dashboard config and deploys it
bump_resource.py           changes ?v= of the frame.js resource
```

Things worth knowing if you change it:

- **CSS overrides need `:host`.** `frame.css` is an adopted stylesheet, which comes *after* a card's
  `extra_styles` in the cascade, so write `:host .clk-time { ... }`, not `.clk-time { ... }`.
- **Anything you can tap needs `pointer-events: auto`.** button-card turns pointer events off for cards
  whose tap, hold and double-tap actions are all `none` (as in the `frame` base template).
- **Fonts** (Archivo, Instrument Serif) are added to the page by the `fx` variable in `household.yaml`,
  for this dashboard only.
- **Trash rules:** `pickup_day`, `recycling_even_weeks` and `warn_hour` in `templates/lite.yaml`. Done is
  stored in `input_datetime.trash_out`, so automations can use it too.
- **The rail** (`frame_rail_lite`) is sized to the screen with the clock pinned to the bottom; on Chrome 88 the
  starter's `height: 100%` chain didn't always resolve, leaving the clock right under the buttons.
- **12-hour clocks:** `build.py` patches `frame_next` so "8:00 AM" fits the big countdown.

## Credits

Built with [Claude Code](https://claude.com/claude-code). The design, `templates/core.yaml` and
`www/frame/frame.js` come from [ha-frame-starter](https://github.com/mahoneyp/ha-frame-starter) by Chris Jahn
(MIT).

## License

MIT, see [LICENSE](LICENSE).

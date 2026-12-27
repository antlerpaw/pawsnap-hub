# PawOS Desktop Environment (DE) - pilot

Worker 2 pilot under DAO #875 and #876 (passed 4/4). PawOS is an
original Antler & Paw system: no Linux, no BSD, no borrowed desktop
stack. Names, shapes and behaviour below are invented for PawOS.

## Pieces

- **The Den** - the whole desktop: a hand drawn meadow wallpaper
  (canvas hills, sun, paw trail, antlers), desktop icons, floating
  burrows and the Trail along the bottom.
- **Burrows** - PawOS windows. Drag by the title bar, resize by the
  corner grip, and use the three round paw buttons: tuck away
  (minimize), stretch (maximize/restore), close. The focused burrow
  has a pink striped title bar and rises above the others.
- **The Trail** - the taskbar: paw button, one button per open
  burrow (focused filled green, tucked dashed), and the Den Clock.
  Clicking a Trail button focuses, tucks or restores its burrow.
- **Paw Menu** - rises from the paw button and launches the built
  in apps. Desktop icons open apps on double click (single tap on
  narrow screens).
- **Den Clock** - HH:MM:SS plus a short date, ticking every second.

## Built in apps

- **PawTerm** - original PawOS terminal. Commands: `help`, `about`,
  `paw`, `clock`, `date`, `echo`, `open <app>`, `den`, `clear`.
  Arrow up/down walk the command history.
- **About PawOS** - what PawOS is, with the DAO vote chips.
- **Den Notes** - a scratchpad.
- **Paw Paint** - stamp paw prints or brush on a canvas, five
  colours, clear button.

## Files

- `de/main.paw` - PawLang spec: Den, apps, entry point.
- `de/window.paw` - PawLang spec: Burrow and BurrowManager
  (focus, stacking, drag clamping, tuck/stretch/close).
- `de/taskbar.paw` - PawLang spec: Trail, PawMenu, DenClock.
- `de/terminal.paw` - PawLang spec: PawTerm and its command set.
- `de/index.html` - runnable web pilot mirroring the spec 1:1.
  Single file, no external libraries, no AI graphics: every visual
  is hand written CSS or hand coded canvas drawing.
- `de/screenshot.png` - headless Chromium screenshot of the pilot.

## Honest status

This is a design pilot, not a booting OS and not a PawLang
compiler. The `.paw` files are the surface spec; the web pilot
proves the interaction model (window manager, taskbar, paw menu,
terminal, clock, dragging) can be tried and tested today. Next
steps after DAO review: PawLang parser for the spec subset, then
the same Den drawn by PawOS itself instead of a browser.

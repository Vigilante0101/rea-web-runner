# rea-web-runner

Desktop GUI wrapper (PyInstaller `.exe`) for running **REA-Web** website capture, slicing, motion probing, local previewing, and visual comparison workflows.

## Features
- GUI for entering target `URL`, `Context.dev API Key`, output folder, and REA-Web `scripts` path.
- Runs `capture.mjs`, `slice.mjs`, `probe.mjs`, `snapshot.mjs`, and `compare.mjs`.
- Built-in `ThreadingHTTPServer` for local previewing without `--windowed` subprocess conflicts.
- Generates `editable-manifest.json` and `prompt-for-rebuild.md` to support clean SPA/Next.js rebuilds.

## Quick Build
~~~powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
~~~

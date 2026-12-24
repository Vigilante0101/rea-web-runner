# REA-Web Runner

Desktop GUI wrapper (PyInstaller `.exe`) for running **REA-Web** website capture, slicing, motion probing, local previewing, and visual comparison workflows.

![REA-Web Runner Preview](./preview.png)

## Key Features
- **Simple Desktop UI:** Enter target `URL`, `Context.dev API Key` (or env var), output folder, and REA-Web `scripts` directory.
- **Full Pipeline Execution:** Orchestrates `capture.mjs`, `slice.mjs`, `probe.mjs`, `snapshot.mjs`, and `compare.mjs`.
- **Windowed-Safe Local Server:** Built-in `ThreadingHTTPServer` avoids `--windowed` subprocess conflicts and `Unable to connect` errors.
- **SPA-Ready Outputs:** Generates `editable-manifest.json` and `prompt-for-rebuild.md` alongside `.rea/reference` and `.rea/motion`.

## Installation & Build
1. Install **Python 3.10+** (with `tkinter`) and **Node.js** (with `sharp` inside the REA-Web `scripts` folder).
2. Install build dependencies:
   ~~~powershell
   pip install -r requirements.txt
   ~~~
3. Build `REA-Runner.exe`:
   ~~~powershell
   powershell -ExecutionPolicy Bypass -File .\build.ps1
   ~~~
4. Run `.\dist\REA-Runner.exe`.

## Technical Notes (SPAs vs. Static Sites)
- Static/simple sites can be previewed directly via **Open in Browser** and compared with `compare.mjs`.
- React / Next.js / SPA sites often rely on protected or external bundles; use `.rea/reference`, `.rea/motion`, and `prompt-for-rebuild.md` to rebuild cleanly instead of relying on raw `site/index.html`.

## License
This project is licensed under the **MIT License**. See [LICENSE](./LICENSE).

import functools
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext


DEFAULT_API_KEY = ""


def resource_base() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def find_scripts_dir(custom_path: str = "") -> Path | None:
    candidates = []
    if custom_path.strip():
        p = Path(custom_path.strip())
        candidates.extend([p, p / "reverse-engineer-website" / "scripts", p / "scripts"])
    home = Path.home()
    candidates.extend([
        home / "Desktop" / "REA-Web" / "skills" / "reverse-engineer-website" / "scripts",
        home / ".claude" / "skills" / "reverse-engineer-website" / "scripts",
        resource_base() / "skills" / "reverse-engineer-website" / "scripts",
    ])
    for c in candidates:
        if (c / "capture.mjs").exists():
            return c.resolve()
    return None


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for_port(host: str, port: int, timeout: float = 5.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def slugify_url(url: str) -> str:
    clean = re.sub(r"^https?://", "", url.strip().lower())
    clean = re.sub(r"[^a-z0-9.-]+", "_", clean).strip("_")
    return clean or "site"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class EmbeddedStaticServer:
    def __init__(self, directory: Path):
        self.directory = directory
        self.port = find_free_port()
        handler = functools.partial(QuietHandler, directory=str(directory))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", self.port), handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def start(self) -> bool:
        self.thread.start()
        return wait_for_port("127.0.0.1", self.port, timeout=5.0)

    def stop(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass


class ReaApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("REA-Web Runner")
        self.root.geometry("780x560")
        self.server: EmbeddedStaticServer | None = None
        self.last_folder: Path | None = None
        self.last_url: str | None = None

        self.url_var = tk.StringVar(value="https://example.com")
        self.api_var = tk.StringVar(value=os.environ.get("CONTEXT_DEV_API_KEY", DEFAULT_API_KEY))
        self.out_var = tk.StringVar(value=str(Path.home() / "Desktop" / "REA-Projects"))
        self.scripts_var = tk.StringVar(
            value=str(
                find_scripts_dir()
                or (Path.home() / "Desktop" / "REA-Web" / "skills" / "reverse-engineer-website" / "scripts")
            )
        )

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}

        tk.Label(self.root, text="Website URL:").grid(row=0, column=0, sticky="w", **pad)
        tk.Entry(self.root, textvariable=self.url_var, width=72).grid(row=0, column=1, columnspan=2, sticky="ew", **pad)

        tk.Label(self.root, text="Context.dev API Key:").grid(row=1, column=0, sticky="w", **pad)
        tk.Entry(self.root, textvariable=self.api_var, width=72, show="*").grid(row=1, column=1, columnspan=2, sticky="ew", **pad)

        tk.Label(self.root, text="Output Base Folder:").grid(row=2, column=0, sticky="w", **pad)
        tk.Entry(self.root, textvariable=self.out_var, width=58).grid(row=2, column=1, sticky="ew", **pad)
        tk.Button(self.root, text="Browse", command=self._pick_out).grid(row=2, column=2, **pad)

        tk.Label(self.root, text="Scripts Folder:").grid(row=3, column=0, sticky="w", **pad)
        tk.Entry(self.root, textvariable=self.scripts_var, width=58).grid(row=3, column=1, sticky="ew", **pad)
        tk.Button(self.root, text="Browse", command=self._pick_scripts).grid(row=3, column=2, **pad)

        btns = tk.Frame(self.root)
        btns.grid(row=4, column=0, columnspan=3, pady=8)

        self.run_btn = tk.Button(btns, text="Run & Build", command=self.start_pipeline, width=16)
        self.run_btn.pack(side="left", padx=5)

        self.open_site_btn = tk.Button(btns, text="Open in Browser", command=self._open_browser, state="disabled", width=16)
        self.open_site_btn.pack(side="left", padx=5)

        self.open_dir_btn = tk.Button(btns, text="Open Folder", command=self._open_folder, state="disabled", width=16)
        self.open_dir_btn.pack(side="left", padx=5)

        self.log = scrolledtext.ScrolledText(self.root, height=21, state="disabled")
        self.log.grid(row=5, column=0, columnspan=3, sticky="nsew", padx=10, pady=6)

        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(5, weight=1)

    def _pick_out(self):
        d = filedialog.askdirectory(initialdir=self.out_var.get() or str(Path.home()))
        if d:
            self.out_var.set(d)

    def _pick_scripts(self):
        d = filedialog.askdirectory(initialdir=self.scripts_var.get() or str(Path.home()))
        if d:
            self.scripts_var.set(d)

    def append_log(self, msg: str):
        def _write():
            self.log.configure(state="normal")
            self.log.insert("end", msg + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.root.after(0, _write)

    def _run_cmd(self, args, cwd: Path, env: dict, required: bool = True):
        self.append_log(f"$ {' '.join(str(a) for a in args)}")
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        proc = subprocess.Popen(
            args,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creationflags,
        )
        lines = []
        assert proc.stdout is not None
        for line in proc.stdout:
            clean = line.rstrip()
            lines.append(clean)
            self.append_log(clean)
        code = proc.wait()
        if code != 0:
            tail = "\n".join(lines[-5:]) if lines else "No output"
            msg = f"Command failed (exit {code}): {args[0]}\n{tail}"
            if required:
                raise RuntimeError(msg)
            self.append_log(f"[warn] {msg}")

    def _detect_spa_or_external(self, html_text: str) -> tuple[bool, list[str], list[str]]:
        has_spa_markers = bool(
            re.search(r"__NEXT_DATA__|/_next/|/assets/index-[^\"']+\.js|data-reactroot|id=[\"']root[\"']", html_text, re.I)
        )
        font_links = sorted(
            set(re.findall(r"https?://[^\"'\s<>]+(?:font|fonts\.googleapis|gstatic)[^\"'\s<>]*", html_text, re.I))
        )
        asset_links = sorted(
            set(re.findall(r"https?://[^\"'\s<>]+\.(?:png|jpe?g|webp|svg|woff2?|css|js)(?:\?[^\"'\s<>]*)?", html_text, re.I))
        )
        return has_spa_markers, font_links, asset_links

    def start_pipeline(self):
        url = self.url_var.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showerror("Error", "Enter a valid URL starting with http:// or https://")
            return

        scripts_dir = find_scripts_dir(self.scripts_var.get())
        if not scripts_dir:
            messagebox.showerror("Error", "Could not find capture.mjs in Scripts Folder.")
            return

        self.run_btn.configure(state="disabled")
        threading.Thread(target=self._worker, args=(url, scripts_dir), daemon=True).start()

    def _worker(self, url: str, scripts_dir: Path):
        try:
            self._stop_server()
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            base_out = Path(self.out_var.get().strip() or (Path.home() / "Desktop" / "REA-Projects"))
            project_dir = base_out / f"{slugify_url(url)}_{stamp}"
            project_dir.mkdir(parents=True, exist_ok=True)
            self.last_folder = project_dir

            env = os.environ.copy()
            api_key = self.api_var.get().strip()
            if api_key:
                env["CONTEXT_DEV_API_KEY"] = api_key

            node_exe = shutil.which("node")
            if not node_exe:
                raise RuntimeError("Node.js not found in PATH.")

            # 1. Capture (required)
            self._run_cmd([node_exe, str(scripts_dir / "capture.mjs"), url], project_dir, env, required=True)

            ref_dir = project_dir / ".rea" / "reference"
            desktop_png = ref_dir / "desktop.png"
            mobile_png = ref_dir / "mobile.png"

            # 2. Slice (optional per viewport so one missing image doesn't abort)
            slice_mjs = scripts_dir / "slice.mjs"
            if slice_mjs.exists():
                if desktop_png.exists():
                    self._run_cmd([node_exe, str(slice_mjs), str(desktop_png)], project_dir, env, required=False)
                if mobile_png.exists():
                    self._run_cmd([node_exe, str(slice_mjs), str(mobile_png)], project_dir, env, required=False)

            # 3. Probe motion (optional)
            probe_mjs = scripts_dir / "probe.mjs"
            if probe_mjs.exists():
                self._run_cmd([node_exe, str(probe_mjs), url], project_dir, env, required=False)

            # 4. Prepare editable site folder + manifests
            site_dir = project_dir / "site"
            site_dir.mkdir(parents=True, exist_ok=True)

            page_html = ref_dir / "page.html"
            html_text = page_html.read_text(encoding="utf-8", errors="replace") if page_html.exists() else ""
            if page_html.exists():
                shutil.copy2(page_html, site_dir / "index.html")

            assets_src = ref_dir / "assets"
            if assets_src.exists():
                shutil.copytree(assets_src, site_dir / "assets", dirs_exist_ok=True)

            is_spa, font_links, asset_links = self._detect_spa_or_external(html_text)
            manifest_data = {
                "source_url": url,
                "project_dir": str(project_dir),
                "site_dir": str(site_dir),
                "looks_like_spa_or_bundled": is_spa,
                "font_links": font_links,
                "asset_links_sample": asset_links[:200],
            }
            (project_dir / "editable-manifest.json").write_text(
                json.dumps(manifest_data, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

            rebuild_prompt = [
                f"# Rebuild Brief for {url}",
                f"- Reference folder: `{ref_dir}`",
                f"- Motion folder: `{project_dir / '.rea' / 'motion'}`",
                f"- Raw HTML copy: `{site_dir / 'index.html'}`",
                f"- SPA / external bundle detected: `{is_spa}`",
                "",
                "## Fonts / Styles detected",
                *([f"- {u}" for u in font_links] or ["- None detected in raw HTML"]),
                "",
                "## Instructions",
                "Rebuild cleanly in Next.js/Vite using `.rea/reference/desktop.png`, tiles, and `.rea/reference/assets` instead of relying on raw SPA `index.html`.",
            ]
            (project_dir / "prompt-for-rebuild.md").write_text("\n".join(rebuild_prompt), encoding="utf-8")

            # 5. Start embedded local static server (safe with PyInstaller --windowed)
            srv = EmbeddedStaticServer(site_dir)
            if not srv.start():
                raise RuntimeError("Embedded HTTP server failed to start.")
            self.server = srv
            self.last_url = srv.url

            # 6. Snapshot & compare (optional)
            snap_mjs = scripts_dir / "snapshot.mjs"
            cmp_mjs = scripts_dir / "compare.mjs"
            if snap_mjs.exists():
                self._run_cmd([node_exe, str(snap_mjs), srv.url], project_dir, env, required=False)

            build_desktop = project_dir / ".rea" / "build" / "desktop.png"
            if cmp_mjs.exists() and desktop_png.exists() and build_desktop.exists():
                self._run_cmd([node_exe, str(cmp_mjs), str(desktop_png), str(build_desktop)], project_dir, env, required=False)

            self.append_log("\nDONE!")
            self.append_log(f"Folder: {project_dir}")
            self.append_log(f"Browser URL: {srv.url}")
            if is_spa:
                self.append_log("[info] Site looks like an SPA/bundled app. Use .rea/reference + prompt-for-rebuild.md to rebuild cleanly.")

            self.root.after(0, lambda: self.open_site_btn.configure(state="normal"))
            self.root.after(0, lambda: self.open_dir_btn.configure(state="normal"))

            if not is_spa:
                webbrowser.open(srv.url)
            else:
                os.startfile(str(project_dir))
        except Exception as e:
            err_msg = str(e) or e.__class__.__name__
            self.append_log(f"[ERROR] {err_msg}")
            self.root.after(0, lambda m=err_msg: messagebox.showerror("Run Failed", m))
        finally:
            self.root.after(0, lambda: self.run_btn.configure(state="normal"))

    def _stop_server(self):
        if self.server:
            self.server.stop()
            self.server = None

    def _open_browser(self):
        if self.last_url:
            webbrowser.open(self.last_url)

    def _open_folder(self):
        if self.last_folder and self.last_folder.exists():
            os.startfile(str(self.last_folder))

    def _on_close(self):
        self._stop_server()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ReaApp(root)
    root.mainloop()
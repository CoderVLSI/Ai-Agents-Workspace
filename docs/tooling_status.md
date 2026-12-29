# Tooling & Environment Status

Verified on **Ubuntu 24.04.5 LTS (`noble`, `x86_64`)** — 4 vCPUs, 15 GiB RAM, 84 GiB free disk (10% used of 98 GiB), CPU-only VM (no `/dev/dri` hardware GPU).

## Directory Skeleton

All workspace directories created under `/home/antigravity/CoderVLSI/Ai-Agents-Workspace`:

- `assets/concepts/` — 2D concept art PNGs
- `assets/models/` — Exported modular `.glb` files (glTF `+Y Up`)
- `assets/renders/` — Blender headless beauty renders
- `assets/screens/` — Rendered live PC monitor & wall hub PNG textures
- `blender/scripts/` — Blender Python generation & assembly scripts
- `blender/blend/` — Saved `.blend` source files
- `godot/scenes/` — Godot 4 scenes (`.tscn`)
- `godot/scripts/` — Godot 4 GDScript files (`.gd`)
- `godot/assets/` — Godot-imported assets / models
- `bridge/` — Telemetry JSON, HTTP server, and Pillow screen renderer
- `web_viewer/` — Interactive Three.js web viewer
- `docs/` — Project documentation & art bible

## Installed Tooling & Exact Paths

| Tool | Exact Path | Version | Status / Notes |
| --- | --- | --- | --- |
| **Blender** | `/usr/bin/blender` | `4.0.2` (`4.0.2+dfsg-1ubuntu8`) | Installed via `apt-get`. `io_scene_gltf2` enabled (`export_scene.gltf` / `import_scene.gltf`). `python3-numpy` (`1.26.4`) installed in system Python so glTF export works. |
| **Godot 4** | `/home/antigravity/.local/bin/godot4` (symlink to `/home/antigravity/.local/share/godot/Godot_v4.8-stable_linux.x86_64`; also `/home/antigravity/.local/bin/godot`) | `4.8.stable.official.6b1d9928d` | **Not on default `$PATH`** — use full path or `export PATH="$HOME/.local/bin:$PATH"`. |
| **Godot Windows Templates** | `/home/antigravity/.local/share/godot/export_templates/4.8.stable/` | `4.8.stable` | `windows_release_x86_64.exe` (104.5 MB), `windows_debug_x86_64.exe` (98.6 MB), `*_console.exe` (189 KB each), `version.txt`. `.tpz` archive cleaned up. |
| **icoutils** | `/usr/bin/wrestool`, `/usr/bin/icotool` | `0.32.3-4build2` | Installed via `apt-get` for inspecting/verifying embedded Windows `.exe` icon resources. |
| **Python 3 (pyenv)** | `/opt/pyenv/shims/python3` | `3.12.16` | Default `python3` on `$PATH`. |
| **Pillow** | via `/opt/pyenv/shims/python3` | `13.0.0` | Installed & verified. |
| **numpy** | via `/opt/pyenv/shims/python3` | `2.6.0` | Installed & verified. (`python3-numpy 1.26.4` also installed for `/usr/bin/python3` / Blender). |
| **pygltflib** | via `/opt/pyenv/shims/python3` | `1.16.5` | Installed & verified. |
| **trimesh** | via `/opt/pyenv/shims/python3` | `5.2.6` | Installed & verified. |
| **pefile** | via `/opt/pyenv/shims/python3` | `2024.8.26` | Installed & verified (PE32+ header & icon resource inspection). |
| **xvfb-run** | `/usr/bin/xvfb-run` | `xvfb 2:21.1.12-1ubuntu1.9` | Preinstalled. Provides virtual X11 display for EEVEE / GL3. |
| **Mesa / llvmpipe** | `libgl1-mesa-dri` + `glxinfo` (`mesa-utils`) | `25.2.8-0ubuntu0.24.04.5` | Software OpenGL **4.5 Core** / GLES **3.2** (`llvmpipe`, LLVM 20.1.2, 256-bit, ~15 GiB aux VRAM). |
| **Node.js / npm** | `/opt/nvm/current/bin/node`, `/opt/nvm/current/bin/npm` | Node 22 (preinstalled) | Available for JS syntax checks / tooling. |
| **Utilities** | `unzip`, `wget`, `curl`, `gh` | Installed | `gh` authenticated as `CoderVLSI` (HTTPS). |

### Missing / Not Available
- Hardware GPU / `/dev/dri` (CPU/software rendering only; Vulkan Forward+ has no GPU device).
- `ffmpeg`, `imagemagick` (`convert`) — not installed (use Pillow for image ops).
- **OpenImageDenoiser (OIDN)** — Ubuntu's `blender 4.0.2` package is **built without OpenImageDenoiser** (see critical Cycles gotcha below).
- `PIL` inside Blender's bundled system Python (`/usr/bin/python3.12`, 3.12.3) — use `bpy.data.images` inside Blender scripts (`python3-numpy 1.26.4` **is** installed there).
- `rcedit` / `wine` — not installed and **not needed** for Godot 4.8-stable (Godot 4.8 uses native built-in Windows PE resource editing via `application/modify_resources`).

## Headless Rendering & Important Gotchas

### 1. Blender Headless (glTF Export / Import)
```bash
blender --background --factory-startup --python blender/scripts/office_env.py
```
- `bpy.ops.export_scene.gltf(...)` and `bpy.ops.import_scene.gltf(...)` are available out of the box.
- Pass `export_yup=True` when exporting `.glb` for Godot / Three.js.

### 2. Blender Cycles CPU (RECOMMENDED for beauty renders — MUST disable denoising!)
> **CRITICAL**: Ubuntu's Blender 4.0.2 package is built **without OpenImageDenoiser**. Leaving denoising enabled raises:
> `RuntimeError: Error: Build without OpenImageDenoiser`

Always set `scene.cycles.use_denoising = False`:
```bash
blender --background --factory-startup --python-expr "
import bpy
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.device = 'CPU'
s.cycles.use_denoising = False
s.cycles.samples = 32
s.render.resolution_x = 1280
s.render.resolution_y = 720
s.render.filepath = 'assets/renders/render_overview.png'
bpy.ops.render.render(write_still=True)
"
```
Verified working: 160x90 @ 8 samples rendered in `0.04s` (0.31s total incl. PNG save) with exit 0.

### 3. Blender EEVEE under `xvfb-run` + `llvmpipe`
```bash
xvfb-run -a blender --background --factory-startup --python blender/scripts/assemble_and_render.py
```
Verified working: `BLENDER_EEVEE` renders cleanly via Mesa `llvmpipe` OpenGL 4.5 (160x90 @ 64 samples took ~11.2s including startup & shader compile).

### 4. Godot 4.8 Headless & Software OpenGL3
```bash
# Headless import / validation (no display needed)
/home/antigravity/.local/bin/godot4 --headless --path godot --quit

# Import assets & validate GDScript syntax/project headless
/home/antigravity/.local/bin/godot4 --headless --path godot --editor --quit

# Single-script syntax check
/home/antigravity/.local/bin/godot4 --headless --path godot --script res://scripts/office_camera.gd --check-only

# Software OpenGL 3 / Compatibility rendering under Xvfb
xvfb-run -a /home/antigravity/.local/bin/godot4 --path godot --rendering-driver opengl3 --quit
```
- Verified `--headless --quit` exits `0` cleanly.
- Verified `xvfb-run -a /home/antigravity/.local/bin/godot4 --rendering-driver opengl3 --quit` initializes `OpenGL API 4.5 (Core Profile) Mesa 25.2.8 - Compatibility - Using Device: Mesa - llvmpipe` and exits `0` (minor expected warning: V-Sync mode unsupported by llvmpipe).
- Prefer the `gl_compatibility` renderer in `project.godot` (or keep scenes compatible with both Forward+ and GL Compatibility) so it runs smoothly both on CPU VMs and local GPUs.

### 5. Useful System Fonts for Pillow (`bridge/screen_renderer.py`)
- Monospace: `/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf`, `DejaVuSansMono-Bold.ttf`, `/usr/share/fonts/truetype/liberation/LiberationMono-BoldItalic.ttf`, `/usr/share/fonts/truetype/freefont/FreeMonoBold.ttf`
- Sans-serif: `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`, `DejaVuSans-ExtraLight.ttf`, `/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf`
- CJK fallback: `/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc`

### 6. Godot 4.8 Windows x86_64 Export & Icon Embedding
Export templates installed at `/home/antigravity/.local/share/godot/export_templates/4.8.stable/`:
- `version.txt` (`4.8.stable`, 11 B)
- `windows_release_x86_64.exe` (`104,544,768` B / `99.7 MiB`)
- `windows_debug_x86_64.exe` (`98,569,728` B / `94.0 MiB`)
- `windows_release_x86_64_console.exe` (`193,225` B / `189 KiB`)
- `windows_debug_x86_64_console.exe` (`193,225` B / `189 KiB`)

**Icon & PE Metadata Embedding (NO `rcedit`/`wine` needed)**:
Godot 4.8-stable includes a **built-in native PE resource editor** that runs directly on Linux when `application/modify_resources=true` in `godot/export_presets.cfg`. Supported keys include:
- `application/icon` (`"res://icon.ico"`)
- `application/console_wrapper_icon`
- `application/company_name`, `application/product_name`, `application/file_description`
- `application/file_version`, `application/product_version`, `application/copyright`, `application/trademarks`

```bash
# Headless Windows release export (target directory must already exist)
mkdir -p dist
/home/antigravity/.local/bin/godot4 --headless --path godot --export-release "Windows Desktop" ../dist/AIAgents3DOffice.exe

# Verify embedded Windows icon resources & PE32+ header
wrestool -l dist/AIAgents3DOffice.exe
python3 -c "import pefile; pe=pefile.PE('dist/AIAgents3DOffice.exe', fast_load=True); print(hex(pe.OPTIONAL_HEADER.Magic), hex(pe.FILE_HEADER.Machine))"
```

> **GitHub 100 MB File Limit Heads-Up**: The base `windows_release_x86_64.exe` template alone is `104.5 MB` (`99.7 MiB`). With an embedded `.pck` (`binary_format/embed_pck=true`), the final `.exe` will exceed GitHub's 100 MiB git object limit and **cannot be pushed directly to a standard Git branch** — distribute via a **GitHub Release asset** (`gh release create`), Git LFS, or `.gitignore` `dist/*.exe`.

### 7. Git / GitHub Push Readiness (Checked Read-Only)
- Remote `origin`: `https://github.com/CoderVLSI/Ai-Agents-Workspace.git` (fetch & push)
- Branch: `main` (unborn — no commits yet)
- `gh auth status`: Logged in to `github.com` as `CoderVLSI` (`GH_TOKEN`, HTTPS protocol)
- Root `.gitignore`: **Not yet created** (add one before committing to exclude `godot/.godot/`, `*.tmp`, `dist/*.exe`, etc.)
- Untracked top-level dirs: `assets/`, `blender/`, `bridge/`, `docs/`, `godot/`, `web_viewer/`


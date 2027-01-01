<p align="center">
  <img src="assets/icons/app_icon_256.png" width="96" height="96" alt="AI Agents 3D Office icon" />
</p>

# AI Agents 3D Office

An interactive 3D studio office showcasing three AI coding agents working side-by-side at custom themed workstations with live, dynamically updated PC monitors and a central wall status hub:

- **Antigravity (Google)** — Pearl-white & silver curved workstation, cyan/blue/violet prism motif (`#00D4FF` / `#4285F4` / `#7C5CFF`)
- **Codex (OpenAI)** — Matte obsidian chamfered workstation, ultrawide + portrait vertical coding monitors, emerald/mint accents (`#34E5A4` / `#10A37F`)
- **Claude (Anthropic)** — Oiled walnut desk, cream ceramic dome lamp, terracotta accents, warm amber displays (`#C97A57` / `#FFB969`)

**Walk the studio as the HR lead** in Godot or the browser. Press `5` for the follow camera, use `WASD` to walk up to a desk, then `E` to inspect that session's task, terminal and active code. `E` or `Esc` returns you to your spot. While stationary, press `Z` to stretch or `C` to drink coffee.

See [grok_handoff.md](grok_handoff.md) for the character assets, controls and how to feed your own sessions to the studio.

| Blender Cycles Overview | Godot 4.8 Live Runtime |
| --- | --- |
| ![Blender Cycles render](assets/renders/render_overview.png) | ![Godot 4.8 runtime screenshot](docs/qa/godot/0_overview.png) |

## Quick Start

### 1. Windows Standalone Executable
`AIAgents3DOffice.exe` (x86-64, embedded PCK & multi-resolution icon, **104.53 MiB**) exceeds GitHub's 100 MiB branch file limit, so it is published via **GitHub Releases** instead of being committed directly to `main`:
- **GitHub Actions (recommended):** Run the [`.github/workflows/release-windows.yml`](.github/workflows/release-windows.yml) workflow manually (`Actions → Release Windows EXE → Run workflow`) or push a `v*` tag (e.g. `git tag v1.0.0 && git push origin v1.0.0`) to build and attach `AIAgents3DOffice.exe` and `README_WINDOWS.txt` to a GitHub Release automatically.
- **Local build:** Export with Godot 4.8-stable using `godot4 --headless --path godot --export-release "Windows Desktop" ../dist/AIAgents3DOffice.exe` (see [Godot 4.8 Project](#3-godot-48-project) below).
- Runs standalone out-of-the-box with built-in telemetry defaults.
- **Controls:** Mouse orbit / pan / zoom, `0` Overview, `1` Antigravity, `2` Codex, `3` Claude, `4` Wall Hub, `5` HR Walk, `I` Task Inspector drawer, `R` Reset camera, `H` Toggle HUD.
- *(Optional)* Launch `bridge\start_telemetry_windows.bat` for simulated activity. Use the non-simulated command below for your own session data.

### 2. Live Telemetry Bridge & Three.js Web Viewer
Requires Python 3 (zero external deps for the HTTP server; `Pillow` for screen PNG rendering):
```bash
# Serve existing data and accept session updates at http://127.0.0.1:8765
python3 bridge/telemetry_server.py --no-render

# Demo only: simulate activity, overwriting fields in bridge/agent_status.json
python3 bridge/telemetry_server.py --simulate
# Or for the demo on Windows:
bridge\start_telemetry_windows.bat
```
- `GET /` — Interactive Three.js 3D Web Viewer (loads the exact Blender `.glb` exports + live animated Canvas2D monitor textures + Task Editor drawer)
- `GET /api/status` | `POST /api/status` — Read / update agent tasks, statuses, logs, and metrics
- `GET /api/screens/<name>.png` — Live rendered PNG screen textures

### 3. Godot 4.8 Project
Open `godot/project.godot` in **Godot 4.8-stable** (configured with Forward+ desktop / GL Compatibility fallback):
```bash
# Refresh synced GLB models and screen PNGs into godot/assets/
bash godot/sync_assets.sh

# Headless smoke check
godot4 --headless --path godot --quit

# Re-export Windows x86-64 EXE (native PE icon & metadata embedding)
godot4 --headless --path godot --export-release "Windows Desktop" ../dist/AIAgents3DOffice.exe
```

### 4. Blender Procedural Asset Pipeline
The original studio uses Blender 4.0.2. Use Blender 5.2 for the HR lead and its two NLA animation tracks.
```bash
blender --background --factory-startup --python blender/scripts/office_env.py
blender --background --factory-startup --python blender/scripts/office_props.py
blender --background --factory-startup --python blender/scripts/build_workstations.py
blender --background --factory-startup --python blender/scripts/build_agents.py
blender --background --factory-startup --python blender/scripts/build_hr_lead.py
blender --background --factory-startup --python blender/scripts/assemble_and_render.py
```

## Directory Structure

```text
assets/
  concepts/     # Studio concept art plus HR portrait and front/back outfit views
  icons/        # Master 1024px icon, resized PNGs (16–512px), multi-res ICO
  models/       # 9 modular glTF +Y Up .glb exports (office, props, 3 desks, 3 agents, HR lead)
  renders/      # 5 Cycles CPU 1280x720 beauty renders
  screens/      # 7 live Pillow-rendered PC & wall hub PNG textures
blender/
  blend/        # Source .blend files (master_office, office_env, office_props, workstations, agents, hr_lead)
  scripts/      # Procedural generation, assembly, and render scripts
bridge/         # agent_status.json, telemetry_server.py, screen_renderer.py, Windows launcher
dist/           # README_WINDOWS.txt (compiled .exe published via GitHub Releases)
docs/           # art_bible.md, tooling_status.md, QA screenshots
godot/          # Godot 4.8 project, scenes, GDScripts, icons, Windows export preset
web_viewer/     # Interactive Three.js ES-module viewer + favicons
```

See [docs/art_bible.md](docs/art_bible.md) for palettes, PBR materials, coordinate contracts, and exact `Screen_*` mesh names, and [docs/tooling_status.md](docs/tooling_status.md) for verified environment paths and export commands.

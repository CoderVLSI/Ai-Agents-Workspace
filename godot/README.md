# AI Agents Office Workspace — Godot 4 Project

Interactive 3D studio built for **Godot 4.2+ (tested on Godot 4.8-stable)** using the exact Blender-exported `.glb` assets from `assets/models/` and live telemetry from `bridge/agent_status.json` (or `bridge/telemetry_server.py`).

You can watch **Antigravity (Google)**, **Codex (OpenAI)**, and **Claude (Anthropic)** work live at their dual-monitor PCs, with animated avatars, glowing studio lighting, and a real-time **Central Status Wall Hub**.

---

## Quick Start

### 1. Sync GLB & Screen Assets (if updated from Blender / Pillow)
```bash
bash godot/sync_assets.sh
```
This mirrors:
- `../assets/models/*.glb` → `godot/assets/models/`
- `../assets/screens/*.png` → `godot/assets/screens/`

> Note: Even before importing into the editor, `main_office.gd` falls back to loading raw `.glb` files from `../assets/models/` via `GLTFDocument` at runtime.

### 2. Optional: Start the Live Telemetry Server
```bash
python3 bridge/telemetry_server.py --simulate
```
If the server is running on `http://127.0.0.1:8765`, Godot polls `GET /api/status` every `1.0s` and lets you push live task/status updates from the **Inspector `[I]`** drawer (`POST /api/status`).

If the server is **not** running, Godot seamlessly falls back to reading `../bridge/agent_status.json` directly every second (or built-in demo telemetry if standalone).

### 3. Run the Godot 4 Project

**Desktop (GPU / Forward+):**
```bash
/home/antigravity/.local/bin/godot4 --path godot
```

**Compatibility Mode / Software OpenGL 3 (no GPU VM):**
```bash
xvfb-run -a /home/antigravity/.local/bin/godot4 --path godot --rendering-driver opengl3
```
(`main_office.gd` automatically disables Forward+-only SSAO when running under `gl_compatibility`.)

**Headless Import & Verification:**
```bash
# Import GLBs/PNGs and check project health
/home/antigravity/.local/bin/godot4 --headless --path godot --editor --quit

# Run main scene headless (verifies GLB loading, screen binding, rig binding)
/home/antigravity/.local/bin/godot4 --headless --path godot --quit-after 3

# Syntax-check individual scripts
/home/antigravity/.local/bin/godot4 --headless --path godot --script res://scripts/main_office.gd --check-only
```

---

## Controls

| Input | Action |
| --- | --- |
| `0` / `R` | Overview (hero 3/4 view matching `assets/concepts/office_overview.png`) |
| `1` | Antigravity (Google) workstation close-up |
| `2` | Codex (OpenAI) workstation close-up |
| `3` | Claude (Anthropic) workstation close-up |
| `4` | Central Status Wall Hub close-up |
| Left-drag / Right-drag | Orbit camera |
| Middle-drag / Shift+drag | Pan camera |
| Mouse Wheel | Zoom in / out |
| `WASD` / Arrow Keys | Pan pivot inside studio bounds |
| `I` | Toggle Task Inspector Drawer (status switch & live task editor) |
| `H` | Toggle HUD overlay visibility |
| Top-right `Live UI` button | Toggle live `SubViewport` UI vs static `assets/screens/*.png` fallback |

---

## Project Structure

```text
godot/
├── project.godot                # Godot 4 project config (Forward+ / GL Compatibility mobile)
├── icon.svg                     # Studio project icon
├── sync_assets.sh               # Copies GLBs & screen PNGs from ../assets/
├── assets/
│   ├── models/                  # Modular .glb files from Blender
│   └── screens/                 # Fallback PNG textures from bridge/screen_renderer.py
├── scenes/
│   ├── main_office.tscn         # Master studio scene, lighting, WorldEnvironment, camera, HUD
│   ├── monitor_screen.tscn      # Reusable SubViewport IDE/terminal UI for main & side PCs
│   └── wall_hub_screen.tscn     # 1280×512 SubViewport command dashboard for Screen_Wall_Hub
└── scripts/
    ├── main_office.gd           # GLB loader, art_bible.md placement, screen & rig wiring
    ├── office_camera.gd         # Smooth orbit/pan/zoom camera + [0]-[4] presets
    ├── agent_monitor.gd         # Live SubViewport screen updater (auto-aspect + PNG fallback)
    ├── wall_hub_monitor.gd      # Live central dashboard updater + sparklines
    ├── agent_animator.gd        # Procedural breathing, typing, head gaze & visor glow
    ├── bridge_client.gd         # HTTP /api/status poller + local JSON file fallback + POST
    ├── hud_controller.gd        # CanvasLayer quick-focus dock & live Task Inspector drawer
    └── sparkline_control.gd     # Custom _draw() live throughput sparkline widget
```

---

## Shared Scene & Mesh Contract (`docs/art_bible.md`)

- **Room:** `12 × 10 × 3.4 m`, Y-up meters, floor top at `Y = 0`.
- **Workstations:**
  - `workstation_antigravity.glb` at `(-3.2, 0.0, -0.7)`, yaw `+0.35 rad`
  - `workstation_codex.glb` at `(0.0, 0.0, -1.6)`, yaw `0.0 rad`
  - `workstation_claude.glb` at `(3.2, 0.0, -0.7)`, yaw `-0.35 rad`
- **Live Screen Meshes:**
  - `Screen_Antigravity_Main`, `Screen_Antigravity_Side`
  - `Screen_Codex_Main`, `Screen_Codex_Side`
  - `Screen_Claude_Main`, `Screen_Claude_Side`
  - `Screen_Wall_Hub` (at `(0.0, 1.85, -4.3)`)
- **Avatar Animation Nodes:** `Head`, `Torso`, `Arm_L`, `Arm_R` (plus optional `Visor` emission pulsing).

---

## Exporting Builds

1. Open the project in the Godot 4 Editor: `godot4 --editor --path godot`.
2. Ensure **Editor → Manage Export Templates** has templates installed for your target platform (Linux x86_64, Windows Desktop, macOS, or Web).
3. Go to **Project → Export…**, add a preset, and set **Export Path** (e.g., `builds/AiAgentsStudio.x86_64`).
4. Note for **Web (HTML5)** exports: select the **Compatibility** renderer in **Project Settings → Rendering → Renderer** and include `assets/models/*.glb`, `assets/screens/*.png`, and optionally a copy of `agent_status.json` in the export filters.
5. Run headless export once a preset is defined in `export_presets.cfg`:
   ```bash
   /home/antigravity/.local/bin/godot4 --headless --path godot --export-release "Linux/X11" builds/AiAgentsStudio.x86_64
   ```

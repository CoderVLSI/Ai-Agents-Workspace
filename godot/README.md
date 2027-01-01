# AI Agents Office Workspace — Godot 4 Project

Interactive 3D studio built for **Godot 4.2+ (tested on Godot 4.8-stable)** using the exact Blender-exported `.glb` assets from `assets/models/` and live telemetry from `bridge/agent_status.json` (or `bridge/telemetry_server.py`).

You can watch **Antigravity (Google)**, **Codex (OpenAI)**, and **Claude (Anthropic)** work live at their dual-monitor PCs, with animated avatars, glowing studio lighting, and a real-time **Central Status Wall Hub**.

To visit a desk as the HR lead, press `5` or start walking with `WASD`. From the initial view, walk diagonally forward-left (`W` + `A`) toward Codex. When the agent's status and current task appear, press `E` to see their monitors, terminal and code in the Inspector. Press `E`, `Esc` or `5` to return to the same spot.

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

Run the commands from the repository root. Substitute `godot4` if that's the name of your Godot executable. On a fresh checkout, import the assets and script classes first:
```bash
godot --headless --path godot --import
```

**Desktop (GPU / Forward+):**
```bash
godot --path godot
```

**Compatibility Mode / Software OpenGL 3 (no GPU VM):**
```bash
xvfb-run -a godot --path godot --rendering-driver opengl3
```
(`main_office.gd` automatically disables Forward+-only SSAO when running under `gl_compatibility`.)

**Headless verification after import:**
```bash
# Expect 9/9 GLBs, 7/7 screens and 3/3 seated avatars
godot --headless --path godot --quit-after 3

# Exercise walking, Wake/Coffee playback, interruptions and desk visits offline
godot --headless --path godot --fixed-fps 60 --script res://tests/hr_walk.gd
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
| `5` / HR Walk dock button | Follow the HR lead |
| `WASD` | Enter HR Walk from any view and move relative to the camera |
| Arrow keys | Walk while following; otherwise pan the camera |
| `Z` | Wake up with a stretch |
| `C` | Take a sip of coffee |
| `E` | Inspect the nearest seated agent within 1.6 m, or return from a visit |
| `Esc` | Return from a visit |
| Left-drag / Right-drag | Orbit camera |
| Middle-drag / Shift+drag | Pan camera outside HR Walk |
| Mouse Wheel | Zoom in / out |
| `I` | Toggle Task Inspector Drawer (status switch & live task editor) |
| `H` | Toggle HUD overlay visibility |
| Top-right `Live UI` button | Toggle live `SubViewport` UI vs static `assets/screens/*.png` fallback |

`Z` and `C` switch to HR Walk and play once. You can orbit and zoom during the animation. Walking, changing views, opening the Inspector or starting another action interrupts it.

Movement and shortcuts pause while editing a task. Press Enter to submit a nonempty task and release text focus.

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
├── tests/hr_walk.gd             # Headless gameplay regression test
└── scripts/
    ├── main_office.gd           # GLB loader, art_bible.md placement, screen & rig wiring
    ├── hr_lead.gd               # CharacterBody3D movement, procedural gait and action clips
    ├── office_floor.gd          # Room and furniture collision, nearest seated agent
    ├── office_camera.gd         # Smooth orbit/pan/zoom camera + [0]-[5] presets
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
- **HR lead:** `hr_lead.glb` faces +Z with feet at the origin. Spawns at `(1.35, 0, 1.35)`, yaw `-0.18 rad`. Neutral pivots: `Torso`, `Head`, `Arm_L`, `Arm_R`, `Leg_L`, `Leg_R`, `Shin_L`, `Shin_R`.
- **HR actions:** `Wake` and `Coffee` are non-looping clips using `Elbow_L`, `Elbow_R` and the `Mug` prop. `Face` carries `Blink`, `Smile`, `Yawn` and `Sip`. Keep both endpoints neutral, with the mug scaled to `0.001` and every face weight at 0, so stopping and completing a clip both restore the walking pose.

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

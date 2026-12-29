AI Agents 3D Office — Windows Quick Start
========================================

Just double-click `AIAgents3DOffice.exe`!
Everything (3D studio, all 3 AI agent avatars, dual monitors, live SubViewport
IDE/terminal screens, central wall hub, and app icon) is embedded inside the EXE.
No installation or Python runtime is required to launch standalone.

Controls
--------
- [0] or [R]             : Hero Overview (3/4 studio view)
- [1]                    : Antigravity (Google) workstation close-up
- [2]                    : Codex (OpenAI) workstation close-up
- [3]                    : Claude (Anthropic) workstation close-up
- [4]                    : Central Status Wall Hub close-up
- Left-drag / Right-drag : Orbit camera
- Middle-drag / Shift+drag : Pan camera
- Mouse Wheel            : Zoom in / out
- WASD / Arrow Keys      : Pan camera pivot
- [I]                    : Toggle Task Inspector drawer (switch status / edit task)
- [H]                    : Show / hide HUD overlay
- Top-right "Live UI"    : Switch between live SubViewport UI and PNG fallback

Optional: Live Telemetry Bridge
-------------------------------
To drive what each AI agent is working on from live scripts or the browser:
1. Run `bridge\start_telemetry_windows.bat` (or `python bridge\telemetry_server.py --simulate`).
2. `AIAgents3DOffice.exe` automatically polls `http://127.0.0.1:8765/api/status` every 1s.
   (If no server is running, it falls back to `bridge\agent_status.json` next to the EXE
   or `..\bridge\agent_status.json`, and finally built-in demo telemetry.)
3. You can also view the companion Three.js browser viewer at `http://127.0.0.1:8765/`.

Renderer Note
-------------
Uses Godot 4.8 Forward+ on DX/Vulkan-capable Windows GPUs.
If launching on an older GPU without Vulkan support, pass:
  AIAgents3DOffice.exe --rendering-driver opengl3

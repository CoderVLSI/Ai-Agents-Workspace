AI Agents 3D Office — Windows Quick Start
========================================

Just double-click `AIAgents3DOffice.exe`!
Everything (3D studio, HR lead, all 3 AI agent avatars, dual monitors, live SubViewport
IDE/terminal screens, central wall hub, and app icon) is embedded inside the EXE.
No installation or Python runtime is required to launch standalone.

Controls
--------
- [0] or [R]             : Hero Overview (3/4 studio view)
- [1]                    : Antigravity (Google) workstation close-up
- [2]                    : Codex (OpenAI) workstation close-up
- [3]                    : Claude (Anthropic) workstation close-up
- [4]                    : Central Status Wall Hub close-up
- [5] / WASD             : Follow the HR lead / walk around the studio
- [E] near a seat        : Inspect that session; E or Esc returns to HR Walk
- [Z] / [C]              : Wake-up stretch / coffee break; move to interrupt
- Left-drag / Right-drag : Orbit camera
- Middle-drag / Shift+drag : Pan camera
- Mouse Wheel            : Zoom in / out
- Arrow Keys             : Walk in HR Walk; otherwise pan the camera
- [I]                    : Toggle Task Inspector drawer (switch status / edit task)
- [H]                    : Show / hide HUD overlay
- Top-right "Live UI"    : Switch between live SubViewport UI and PNG fallback

Optional: Live Telemetry Bridge
-------------------------------
To drive what each AI agent is working on from live scripts or the browser:
1. Run `python bridge\telemetry_server.py --no-render` from the repo and have your
   sessions POST to /api/status. The bridge does not discover local sessions.
   For demo data only, `bridge\start_telemetry_windows.bat` enables simulation.
2. `AIAgents3DOffice.exe` automatically polls `http://127.0.0.1:8765/api/status` every 1s.
   (If no server is running, it falls back to `bridge\agent_status.json` next to the EXE
   or `..\bridge\agent_status.json`, and finally built-in demo telemetry.)
3. You can also view the companion Three.js browser viewer at `http://127.0.0.1:8765/`.

Renderer Note
-------------
Uses Godot 4.8 Forward+ on DX/Vulkan-capable Windows GPUs.
If launching on an older GPU without Vulkan support, pass:
  AIAgents3DOffice.exe --rendering-driver opengl3

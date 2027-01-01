# Grok handoff — playable HR lead

The office now has a playable human visitor alongside Antigravity, Codex and Claude. The same model runs in Godot and the Three.js viewer. **Start with the committed assets; no Blender rebuild is needed to play.**

## Run from the repository root

```sh
# Browser and optional local telemetry for Godot (Python 3)
python3 bridge/telemetry_server.py --no-render
```

Open `http://127.0.0.1:8765/`. The viewer fetches Three.js from jsDelivr. On Windows, use `python` instead of `python3`. `--no-render` skips only the fallback PNG generator; the live monitors still update.

```sh
# Native client (Godot 4.8; use godot4 if that's your executable)
godot --headless --path godot --import
godot --path godot
```

The native client also works offline. It tries the local HTTP bridge, then `bridge/agent_status.json`, then built-in demo data. A previously released Windows EXE won't contain the new character; this change does not publish a release.

## Quick playtest

1. Press `5` for HR Walk. Use `WASD` or arrows, drag to orbit, scroll to zoom. `WASD` also starts walking from an overview or desk camera.
2. Stand still and press `Z` for the wake-up stretch or `C` for a coffee break. Start walking mid-sip: the cup should disappear and both arms should swing normally.
3. From spawn, walk diagonally forward-left (`W` + `A`) toward Codex. Within 1.6 m of a seat the nearest agent's name, status and task appear. Press `E` to see their monitors, task, active file, terminal and code. `E` or `Esc` returns to the same spot. Repeat at the left and right desks.
4. `0` or `R` returns to Overview; `1`–`3` focus desks and `4` focuses the wall hub. The lead is hidden for close-ups so it doesn't obstruct the screens. Godot's `I` opens the Inspector; the web viewer has a separate Task Editor.

## Connect actual PC sessions

The game shows **what the bridge receives**. It does not automatically discover processes, read terminal windows or dispatch tasks to AI clients. A successful HTTP connection alone does not mean the data is current. The checked-in JSON is an example snapshot. **Do not run `--simulate` or `bridge/start_telemetry_windows.bat` alongside real updates**: the simulator edits the same file.

For real data, have a local session hook send `POST http://127.0.0.1:8765/api/status` with `Content-Type: application/json`. Example payload:

```json
{
  "agent": "codex",
  "status": "working",
  "current_task": "Running the office tests",
  "active_file": "godot/tests/hr_walk.gd",
  "progress_pct": 60,
  "terminal_lines": ["Starting gameplay checks"],
  "code_snippet": "await _check_actions(office)"
}
```

Use `antigravity`, `codex` or `claude` for `agent`; `working`, `thinking` or `idle` for `status`. Unsent fields persist. Check `GET /api/status` and then the desk prompt. Both viewers poll about once per second. Keep the bridge on loopback and send only sanitized summaries: updates persist in the tracked `bridge/agent_status.json`. Don't commit private logs, snippets or credentials. No user PC session adapter was available for this build.

## Where to make changes

- **Appearance:** Keep the natural short beard and moustache, open blue shirt, white tee, jeans, sneakers and watch. Outfit references are `assets/concepts/{casual_full_body,casual_back}.jpg`. `assets/concepts/hr_portrait.jpg` is only a likeness reference. The original photo is not in the repository. The head is sculpted geometry with vertex color: skin, short beard, moustache, brows, eyes, lids, lips and hair. It is a game mesh, not a photo pasted onto the face and not facial motion capture.
- **Model:** `blender/scripts/build_hr_lead.py` builds the body. `blender/scripts/hr_face.py` builds the `Face` mesh and writes `blender/blend/hr_lead.blend` plus `assets/models/hr_lead.glb`. The GLB is the web asset. Godot imports the copy under `godot/assets/models/`. The office assembly script places the lead at `(1.35, 0, 1.35)` in game space. The old master scene and still images are snapshots; run `assemble_and_render.py` only if you need to regenerate them. `Face` has shape keys `Blink`, `Smile`, `Yawn` and `Sip`. Godot leaves tangent generation off for this import because the face has no normal map.
- **Animation:** The runtimes drive the walk, idle, blinks and a light smile procedurally. `Wake` and `Coffee` are separate glTF clips exported from like-named Blender NLA tracks, and those clips also key the face weights. `Wake` blinks, yawns, then smiles. `Coffee` blinks and purses the lips at the sip. Both viewers stop the procedural face as soon as a clip starts, then resume blinks and the smile when the clip ends or walking interrupts it. In Blender, unmute one body track at a time to preview it. Before a manual glTF export, unmute the `Face` shape-key tracks: Blender 5.2 otherwise writes those weights as zero. The build script does this after saving the `.blend`. Preserve the pivot names in `docs/art_bible.md` and the neutral clip endpoints, including `Mug` scale `0.001` and every face weight at 0.
- **Godot:** `godot/scenes/main_office.tscn`, `godot/project.godot` and `godot/scripts/{main_office,hr_lead,office_floor,office_camera,hud_controller,bridge_client}.gd` cover wiring, input, gait, collision, camera, UI and session data.
- **Web:** `web_viewer/hr-walk.js` handles movement, obstacles and animation. `index.html` handles loading, camera, shortcuts, telemetry and inspection. `walk.css` styles the walk and inspection UI. Keep desk footprints and seat offsets aligned with Godot if moving furniture.

## Rebuild and verify

Only after editing the avatar, use Blender 5.2 from the repository root:

```sh
blender -b --factory-startup --python-exit-code 1 --python blender/scripts/build_hr_lead.py
cp assets/models/hr_lead.glb godot/assets/models/
```

Then run:

```sh
godot --headless --path godot --import
godot --headless --path godot --fixed-fps 60 --script res://tests/hr_walk.gd
```

Expected: `9/9 GLBs`, `7/7 screens`, `3/3 avatars` (the seated agents) and `HR walk test: 0 failure(s)`. This test exercises navigation, collision, camera cutaways, all three desk visits, task editing guards, idle blinks and smiles, both action clips, their face weights, and interruption. If `Wake` or `Coffee` moves the body but the eyes and mouth stay still, the exported face weights are zero. For visual verification, repeat the playtest above in each client and watch the face during `Z` and `C`.

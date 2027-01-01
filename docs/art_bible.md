# AI Agents Workspace — Art Bible & Technical Contract

> **Visual Target:** Clean semi-stylized modern 3D tech studio (smooth beveled geometry, tactile matte PBR finishes, soft global illumination, warm architectural wood balanced against crisp emissive AI accents).
>
> **Concept Reference Images:** Located in [`assets/concepts/`](../assets/concepts/):
> - [`office_overview.png`](../assets/concepts/office_overview.png) — Master 3/4 cutaway studio layout & lighting
> - [`antigravity_station.png`](../assets/concepts/antigravity_station.png) — Antigravity (Google) workstation & avatar turnaround
> - [`codex_station.png`](../assets/concepts/codex_station.png) — Codex (OpenAI) workstation & avatar turnaround
> - [`claude_station.png`](../assets/concepts/claude_station.png) — Claude (Anthropic) workstation & avatar turnaround
> - [`office_props.png`](../assets/concepts/office_props.png) — Shared studio prop sheet

---

## 1. Color Palettes (Exact Hex Codes)

### 1.1 Studio Environment & Shared Props
| Role | Name | Hex | RGB (0–255) | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Floor | Light Terrazzo Concrete | `#D6D2CA` | `214, 210, 202` | Main 12×10 m polished concrete/terrazzo slab |
| Floor Edge | Exposed Slab Trim | `#B8B3AA` | `184, 179, 170` | Cutaway slab side face / subtle floor bevel |
| Wall Base | Warm Acoustic Felt | `#2E3033` | `46, 48, 51` | Dark charcoal felt backing behind wood slats & flanking wall panels |
| Wall Wood | Natural Oak Slats | `#B88B5A` | `184, 139, 90` | Vertical acoustic wall slats on back center wall |
| Ceiling / Trim | Soft Studio Plaster White | `#ECEAE5` | `236, 234, 229` | Upper perimeter header, cove soffit, structural columns |
| Cove Glow | Warm Cove LED | `#FFF0D4` | `255, 240, 212` | Recessed ceiling cove strip & wall-wash downlights |
| Glass Frame | Matte Black Aluminum | `#1E2023` | `30, 32, 35` | Glass partition mullions, server rack frame, hub bezel |
| Glass Pane | Low-Iron Tinted Glass | `#C9D6D8` | `201, 214, 216` | Side partition glazing & server rack door (semi-transparent) |
| Foliage | Monstera Leaf Green | `#4C7244` | `76, 114, 68` | Glossy sculpted monstera leaves |
| Planter | Matte Ribbed Cream Ceramic | `#E4DDD0` | `228, 221, 208` | Cylindrical ribbed ceramic plant pots |
| Planter Stand | Warm Oiled Oak | `#8B6745` | `139, 103, 69` | Low wooden cross-stand under planters |
| Server Chassis | Anodized Slate Metal | `#26292E` | `38, 41, 46` | Server rack enclosure & stacked rack blades |
| Hub Bezel | Dark Anodized Aluminum | `#23262B` | `35, 38, 43` | Central wall status display frame |
| Hub Screen BG | Deep Slate UI | `#131A22` | `19, 26, 34` | Dashboard background base |

### 1.2 Antigravity — Google (Left Station)
| Role | Name | Hex | RGB (0–255) | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Primary Shell | Pearl Matte White | `#F2F5F9` | `242, 245, 249` | Desk surface, avatar shell, chair frame, ceramic mug |
| Secondary Metal | Brushed Silver Aluminum | `#BFC7D1` | `191, 199, 209` | Desk legs, monitor dual arm, avatar joints, chair base |
| Chair Mesh | Cool Cloud Gray | `#8F98A3` | `143, 152, 163` | Ergonomic mesh backrest & desk mat |
| Dark Visor | Glossy Obsidian Glass | `#111622` | `17, 22, 34` | Curved avatar faceplate visor |
| Primary Accent | Electric Cyan | `#00D4FF` | `0, 212, 255` | Desk underglow strip, ear/wrist rings, mug band |
| Secondary Accent | Google Blue | `#4285F4` | `66, 133, 244` | Monitor UI cards, prism facet refraction, eye glow |
| Tertiary Accent | Indigo Violet | `#7C5CFF` | `124, 92, 255` | Gradient eye right bar, prism chest emblem, LED fade |
| Screen BG | Deep Cobalt Slate | `#101B2D` | `16, 27, 45` | Dual curved monitor UI background |

### 1.3 Codex — OpenAI (Center Station)
| Role | Name | Hex | RGB (0–255) | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Primary Shell | Matte Obsidian Charcoal | `#222629` | `34, 38, 41` | Desk top, avatar shell, keyboard, desk mat, mug |
| Structural Frame | Matte Black Anodized | `#16191C` | `22, 25, 28` | Desk T-legs, monitor dual arm, chair frame/base |
| Joint Metal | Brushed Gunmetal | `#444B52` | `68, 75, 82` | Avatar cylindrical joints, bevel highlights |
| Dark Visor | Deep Terminal Glass | `#0B1110` | `11, 17, 16` | Recessed avatar visor faceplate |
| Primary Accent | Crisp Mint Emerald | `#34E5A4` | `52, 229, 164` | Desk LED edge strip, terminal visor bar, ear/wrist rings, mug rim |
| Secondary Accent | Emerald Core | `#10A37F` | `16, 163, 127` | Chair lumbar/back accent cap, UI highlight bars |
| Soft Highlight | Pale Seafoam | `#86F2C9` | `134, 242, 201` | Cursor / active line highlights in UI |
| Screen BG | Obsidian Terminal | `#0F1616` | `15, 22, 22` | Ultrawide & portrait coding monitor background |

### 1.4 Claude — Anthropic (Right Station)
| Role | Name | Hex | RGB (0–255) | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Desk Wood | Warm Oiled Walnut | `#6F4B32` | `111, 75, 50` | Rounded walnut tabletop, tapered legs, curved chair shell |
| Primary Shell | Warm Cream Ceramic | `#EFE7DA` | `239, 231, 218` | Avatar shell, dome desk lamp shade, speckled mug |
| Primary Accent | Terracotta Clay | `#C97A57` | `201, 122, 87` | Oval accent rug, avatar shoulder/ear/waist bands, sunburst chest emblem, mug base |
| Chair Fabric | Oatmeal Taupe | `#9A8A7B` | `154, 138, 123` | Ergonomic chair seat/inner cushion, felt desk mat |
| Metal Trim | Brushed Warm Brass | `#C19E5F` | `193, 158, 95` | Lamp stem/base, walnut leg foot tips, avatar joints |
| Dark Hardware | Aged Dark Bronze | `#3A2F28` | `58, 47, 40` | Monitor dual arm, chair 5-star base, monitor bezels |
| Dark Visor | Espresso Glass | `#241B16` | `36, 27, 22` | Curved avatar faceplate visor |
| Emissive Glow | Soft Warm Amber | `#FFB969` | `255, 185, 105` | Friendly dot/arc eyes, lamp bulb glow |
| Screen BG (Light UI) | Soft Parchment | `#F7EFE4` | `247, 239, 228` | Warm light-mode editorial/code panels (or dark espresso `#231A15` for IDE contrast) |
| Screen Peach Accent | Soft Peach | `#F0B08A` | `240, 176, 138` | Chart highlights & UI tag blocks |

---

## 2. PBR Material Properties

| Material ID | Base Hex | Metallic | Roughness | Emission Hex | Emission Strength | Notes |
| :--- | :--- | :---: | :---: | :--- | :---: | :--- |
| `Mat_Floor_Terrazzo` | `#D6D2CA` | `0.00` | `0.38` | — | `0.0` | Subtle speckled procedural terrazzo noise; soft satin sheen |
| `Mat_Wall_Felt` | `#2E3033` | `0.00` | `0.95` | — | `0.0` | Matte acoustic charcoal felt |
| `Mat_Wood_OakSlat` | `#B88B5A` | `0.00` | `0.55` | — | `0.0` | Subtle vertical wood grain along Y/Z |
| `Mat_Wood_Walnut` | `#6F4B32` | `0.00` | `0.42` | — | `0.0` | Rich oiled walnut satin grain |
| `Mat_Plaster_White` | `#ECEAE5` | `0.00` | `0.85` | — | `0.0` | Clean architectural matte |
| `Mat_Glass_Partition` | `#C9D6D8` | `0.00` | `0.06` | — | `0.0` | Alpha `0.22`, IOR `1.5`, transparent |
| `Mat_Metal_BlackAnod` | `#1E2023` | `0.85` | `0.34` | — | `0.0` | Mullions, monitor arms, server rack frame |
| `Mat_Metal_SilverBrush` | `#BFC7D1` | `0.90` | `0.28` | — | `0.0` | Antigravity desk legs, joints, arm |
| `Mat_Metal_Gunmetal` | `#444B52` | `0.88` | `0.32` | — | `0.0` | Codex joints & hardware |
| `Mat_Metal_Brass` | `#C19E5F` | `0.95` | `0.26` | — | `0.0` | Lamp stem, walnut leg ferrules, Claude joints |
| `Mat_Metal_Bronze` | `#3A2F28` | `0.82` | `0.38` | — | `0.0` | Claude chair base & monitor arm |
| `Mat_Shell_PearlWhite` | `#F2F5F9` | `0.08` | `0.26` | — | `0.0` | Slight clearcoat feel for Antigravity desk/avatar |
| `Mat_Shell_Obsidian` | `#222629` | `0.15` | `0.48` | — | `0.0` | Soft satin matte charcoal for Codex desk/avatar |
| `Mat_Shell_CreamCeramic` | `#EFE7DA` | `0.00` | `0.34` | — | `0.0` | Smooth matte ceramic for Claude avatar & lamp shade |
| `Mat_Terracotta` | `#C97A57` | `0.00` | `0.78` | — | `0.0` | Matte clay accent bands & flat-woven rug (`0.92` on rug) |
| `Mat_Visor_Glass` | `#111622` | `0.00` | `0.06` | — | `0.0` | Glossy faceplate glass (tint per agent) |
| `Mat_Emit_Cove` | `#FFF0D4` | `0.00` | `0.20` | `#FFF0D4` | `2.8` | Ceiling cove strip |
| `Mat_Emit_Cyan` | `#00D4FF` | `0.00` | `0.15` | `#00D4FF` | `3.5` | Antigravity underglow, rings, eye bar |
| `Mat_Emit_Violet` | `#7C5CFF` | `0.00` | `0.15` | `#7C5CFF` | `3.0` | Antigravity prism & gradient eye bar |
| `Mat_Emit_Emerald` | `#34E5A4` | `0.00` | `0.15` | `#34E5A4` | `3.2` | Codex desk LED strip, terminal visor, wrist rings |
| `Mat_Emit_Amber` | `#FFB969` | `0.00` | `0.15` | `#FFB969` | `3.4` | Claude eyes & dome lamp bulb |
| `Mat_Screen_*` | `#FFFFFF` | `0.00` | `0.18` | Texture | `1.1–1.4` | Live texture drives Base Color & Emission so screens glow crisply without blowing out |
| `Mat_Prism_Crystal` | `#DCE8FF` | `0.00` | `0.04` | `#7C5CFF` | `0.4` | Translucent decorative desk prism (Alpha `0.45`, IOR `1.52`) |
| `Mat_Monstera_Leaf` | `#4C7244` | `0.00` | `0.36` | — | `0.0` | Natural semi-gloss indoor foliage |
| `Mat_Mesh_Chair` | per agent | `0.00` | `0.78` | — | `0.0` | Slightly breathable matte fabric look |

---

## 3. Shared 3D Coordinate & Naming Contract

### 3.1 Coordinate System & Units
- **Units:** Meters (`1 unit = 1 m`).
- **glTF / Godot / Three.js World Space:** Right-handed, **+Y Up**, **+X Right**, **-Z Into Scene (toward back wall)**, **+Z Toward Front Viewer Camera**.
- **Blender Authoring Space:** Right-handed, **+Z Up**, **+X Right**, **+Y Into Scene**.
- **Export Rule:** All Blender GLB exports MUST enable `+Y Up` (`export_yup=True`, `export_apply=True` or clean unscaled parent transforms).
  - Mapping: `Blender (bx, by, bz)` → `Godot / Three.js (bx, bz, -by)`.
  - Inverse: `Godot / Three.js (gx, gy, gz)` → `Blender (gx, -gz, gy)`.

### 3.2 Room Dimensions & Key Placement (Godot / glTF Y-Up)
| Element | Position `(X, Y, Z)` m | Yaw (around +Y) | Blender Equiv `(X, Y, Z)` m | Dimensions / Notes |
| :--- | :---: | :---: | :---: | :--- |
| **Office Room Floor** | `(0.0, 0.0, 0.0)` | `0.0 rad` | `(0.0, 0.0, 0.0)` | **12.0 m × 10.0 m** (`X ∈ [-6, +6]`, `Z ∈ [-5, +5]`), floor top at `Y = 0.0`, ceiling at `Y = 3.4` |
| **Central Wall Hub (`Screen_Wall_Hub`)** | `(0.0, 1.85, -4.3)` | `0.0 rad` | `(0.0, +4.3, 1.85)` | Mounted on back slat wall, screen normal faces **+Z** (toward desks & camera); ~`2.80 m × 1.12 m` (2.5:1 matching `1280×512`) |
| **Antigravity Desk (`workstation_antigravity.glb`)** | `(-3.2, 0.0, -0.7)` | `+0.35 rad` (+20.05°) | `(-3.2, +0.7, 0.0)` | Gentle arc on left; local front/screen normals face **+Z**, turning `+0.35 rad` aims screen gently right-forward toward center viewer |
| **Codex Desk (`workstation_codex.glb`)** | `(0.0, 0.0, -1.6)` | `0.0 rad` (0°) | `(0.0, +1.6, 0.0)` | Center rear of arc; local front/screen normals face **+Z** |
| **Claude Desk (`workstation_claude.glb`)** | `(+3.2, 0.0, -0.7)` | `-0.35 rad` (-20.05°) | `(+3.2, +0.7, 0.0)` | Gentle arc on right; local front/screen normals face **+Z**, turning `-0.35 rad` aims screen gently left-forward toward center viewer |
| **Agent Avatars (`agent_*.glb`)** | Placed at desk local `(0.0, 0.0, +0.82)` | Match parent desk yaw | Seated facing desk monitors (`-Z` local, wait see note below!) | Feet/base origin at `Y = 0.0`; seated height ~`1.15–1.25 m` (matches ergonomic chair & desk `Y = 0.74 m`) |
| **Server Rack** | `(-3.9, 0.0, -3.9)` | `+0.0 rad` | `(-3.9, +3.9, 0.0)` | Back-left corner near felt wall panel (matches `office_overview.png`) |
| **Corner Monstera Plants** | `(-5.0, 0.0, -3.9)` & `(+4.8, 0.0, -3.8)` | varied | `(-5.0, +3.9, 0.0)` & `(+4.8, +3.8, 0.0)` | Framing back-left & back-right corners |
| **Hero Overview Camera** | `(0.0, 5.2, 8.8)` | looking at `(0.0, 1.1, -1.2)` | `(0.0, -8.8, 5.2)` | 3/4 elevated view capturing all 3 desks, screens, hub & props |

> **Local Orientation Convention (Desks & Agents):**
> - Every `workstation_*.glb` has its **origin at floor center under the desk (`Y = 0`)**. Monitors sit near local `Z = -0.22` with their **display faces oriented toward `+Z`** so both the seated avatar and front camera see the screens upright. Desk tabletop height is `0.74 m`, width `1.60–1.80 m`, depth `0.78–0.82 m`.
> - Every `agent_*.glb` is exported facing local **`-Z`** (into the monitors when positioned at desk local `(0, 0, +0.78)` with the same desk yaw) OR check mesh forward visually in `assemble_and_render.py` / Godot / Three.js so the avatar's visor faces its monitors and hands hover naturally above the keyboard!

### 3.3 Exact Screen Mesh Names & UV Contract
Every live display surface MUST be its **own distinct mesh object/node** with clean planar UVs spanning `[0, 1] × [0, 1]` **upright** (bottom-left `(0,0)`, top-right `(1,1)` in glTF/Blender standard bottom-up UV space; non-mirrored when viewed from the front):

| Exact Mesh Name | Parent GLB | Target Aspect | Recommended PNG | Texture File (`assets/screens/`) |
| :--- | :--- | :---: | :---: | :--- |
| `Screen_Wall_Hub` | `office_env.glb` | `2.5 : 1` | `1280 × 512` | `wall_hub.png` |
| `Screen_Antigravity_Main` | `workstation_antigravity.glb` | `16 : 9` | `1024 × 576` | `antigravity_main.png` |
| `Screen_Antigravity_Side` | `workstation_antigravity.glb` | `16 : 9` (or `9 : 16` note below) | `1024 × 576` / `576 × 1024` | `antigravity_side.png` |
| `Screen_Codex_Main` | `workstation_codex.glb` | `21 : 9` (or `16 : 9`) | `1024 × 576` | `codex_main.png` |
| `Screen_Codex_Side` | `workstation_codex.glb` | `9 : 16` **(Portrait!)** | `576 × 1024` | `codex_side.png` |
| `Screen_Claude_Main` | `workstation_claude.glb` | `16 : 9` | `1024 × 576` | `claude_main.png` |
| `Screen_Claude_Side` | `workstation_claude.glb` | `16 : 9` (or `9 : 16` note below) | `1024 × 576` / `576 × 1024` | `claude_side.png` |

> **Aspect Ratio Note for `@blender-agents` & `@telemetry-web`:**
> In the concept art, **Codex Side** is explicitly a **vertical portrait monitor** (`576×1024`), while **Antigravity** and **Claude** have **dual landscape monitors** (`16:9` each). If `@telemetry-web` renders `antigravity_side.png` and `claude_side.png` as vertical `576×1024`, Blender should build matching monitor aspect ratios (or render dual-landscape matching the concept art). Always verify in `render_closeup_screens.png` that text is crisp and unstretched!

### 3.4 Modular GLB Filenames (`assets/models/`)
1. `office_env.glb` — Room shell (12×10×3.4 m), terrazzo floor, slatted wood back wall + dark felt flanking panels, glass side partitions with black mullions, ceiling cove lighting, `Screen_Wall_Hub` frame & mesh.
2. `office_props.glb` — Reusable stylized props: ergonomic chair accent, server rack with glass door & LEDs, potted monstera plants, acoustic panels, mugs, desk lamp reference. (Also note: workstation-specific chair, mug, lamp, rug, and prism live inside their respective `workstation_*.glb` so each station is self-contained when placed!)
3. `workstation_antigravity.glb` — White curved/beveled desk + cyan underglow + dual curved monitors + silver arm + white mesh chair + keyboard/mouse/mat + glass prism + cyan-band mug.
4. `workstation_codex.glb` — Obsidian chamfered desk + emerald edge LED + ultrawide + portrait side monitor + black arm + dark mesh chair + keyboard/mouse/mat + mint-rim mug.
5. `workstation_claude.glb` — Walnut rounded desk + brass leg ferrules + terracotta oval rug + dual monitors + bronze arm + walnut/taupe chair + cream ceramic dome lamp + keyboard/mouse/mat + speckled mug.
6. `agent_antigravity.glb` — Pearl-white/silver rounded robot with cyan-violet visor & diamond-prism chest emblem.
7. `agent_codex.glb` — Obsidian/gunmetal beveled robot with emerald terminal visor & interlocking-hexagon chest emblem.
8. `agent_claude.glb` — Cream/terracotta ceramic robot with warm amber friendly eyes & sunburst chest emblem.
9. `hr_lead.glb` — Playable human visitor in a casual open blue shirt, white tee, jeans and white sneakers. Clothing uses `casual_full_body.jpg` and `casual_back.jpg` in `assets/concepts/`. The head is one `Face` mesh with vertex color, not a portrait projection. Shape keys are `Blink`, `Smile`, `Yawn` and `Sip`.

The HR lead is **not** a fourth telemetry agent. Unlike the seated robots it faces local **+Z** and stands 1.76 m tall. Spawn at `(1.35, 0, 1.35)` with yaw `-0.18`. The procedural walk uses `Torso`, `Head`, `Arm_L/R`, `Leg_L/R` and `Shin_L/R`; the `Wake` and `Coffee` clips also use `Elbow_L/R` and `Mug`. While walking or idle, both viewers drive `Blink` and a light `Smile` on `Face`. `Wake` closes the eyes, yawns, then smiles. `Coffee` closes the eyes and purses the lips for the sip. Keep the neutral first and last poses, including every face weight at 0, so both viewers can interrupt a clip and resume walking.

### 3.5 Agent Rig / Animation Node Names
Each `agent_*.glb` MUST expose these named nodes/meshes with logical pivot points for procedural animation in Godot (`agent_animator.gd`) and Three.js (`web_viewer/index.html`):
- `Head` — pivot at base of neck (subtle nod, tilt, scan left/right)
- `Torso` — pivot at waist/pelvis (gentle breathing bob & lean forward when `WORKING`)
- `Arm_L` — pivot at left shoulder (alternating typing oscillation when `WORKING`)
- `Arm_R` — pivot at right shoulder (alternating typing oscillation when `WORKING`)
- `Legs` (optional static/seated lower body)

---

## 4. Visual Notes from Concept Art

### 4.1 `office_overview.png` — Studio Composition & Atmosphere
- **Spatial Layout:** Elevated 3/4 cutaway view of a bright, calm, ultra-clean architectural studio. Left and right side walls feature large floor-to-ceiling black-framed glass curtain partitions letting in cool daylight. Back wall features a wide dark charcoal felt band framing a centered vertical oak wood-slat accent wall.
- **Ceiling & Lighting:** Clean white perimeter soffit/header with recessed warm LED cove strips washing the top of the walls, plus subtle warm spotlights grazing the top of the wood slats. Overall lighting is soft, inviting, and balanced — warm ambient studio light so the three colored workstation glows (cyan left, emerald center, amber right) read as distinct islands of identity.
- **Central Wall Hub:** Sleek dark-bezel panoramic screen mounted cleanly on the center oak slats, displaying 6 crisp modular cards (top: node graph + line chart; bottom: donut ring + bar chart + horizontal progress bars) in subtle teal/cyan/blue tones against deep slate.
- **Three-Desk Arc:** Left = Antigravity (white curved desk, cyan underglow); Center = Codex (dark obsidian rectangular desk, emerald lip); Right = Claude (warm walnut desk anchored on a terracotta rounded-oval rug, glowing cream dome lamp). Server rack tucked neatly in the back-left corner; monstera plants anchor both back corners.

### 4.2 `antigravity_station.png` — Antigravity (Google)
- **Desk Silhouette:** Minimalist matte white tabletop with generously rounded beveled corners, slender angled brushed-silver aluminum legs (slight splayed A-frame look with curved upper knee bends), and a continuous recessed electric-cyan-to-violet LED strip glowing around the underside lip.
- **Monitor Setup:** Dual gently curved thin-bezel landscape monitors side-by-side on a V-shaped brushed-silver dual articulated desk-clamp arm. Displays show clean cobalt/cyan/indigo flow-node diagrams and stacked chart cards.
- **Desk Props:** Pale slate rectangular desk mat, sleek white compact wireless keyboard and rounded white mouse, white ceramic mug with a cyan upper band, and a small translucent **faceted triangular/square glass prism** resting on the left corner catching cyan/violet highlights.
- **Chair:** White-frame ergonomic task chair with cool gray translucent mesh backrest, white armrests, and brushed-aluminum 5-star caster base.
- **Avatar Silhouette:** Friendly chibi-proportioned geometric robot (head ~40% of total height). Smooth rounded pearl-white dome head with circular brushed-silver ear discs ringed in glowing cyan LEDs. Wide glossy dark curved visor with two **vertical rounded-pill glowing eyes** shifting left-cyan (`#00D4FF`) to right-violet (`#7C5CFF`). Compact rounded torso with a recessed glowing **faceted diamond-prism emblem** on the chest. Brushed silver spherical/cylindrical joints at neck, shoulders, elbows, hips, and knees; subtle cyan cuff rings on wrists; chunky rounded sneaker-like feet.

### 4.3 `codex_station.png` — Codex (OpenAI)
- **Desk Silhouette:** Crisp matte obsidian-charcoal desk with sharp chamfered rectangular edges, sturdy matte-black anodized height-adjustable **T-legs** with flat sled feet, and a crisp thin emerald-mint LED strip recessed along the front underside lip.
- **Monitor Setup:** One wide **curved ultrawide horizontal main monitor** paired on the right with one **vertical portrait coding monitor**, both mounted cleanly on a matte-black Y-shaped dual arm. Screens show clean dark-mode obsidian IDE panes with thin emerald/mint code lines and active line highlight bar.
- **Desk Props:** Obsidian dark desk mat, dark low-profile mechanical keyboard and contoured dark mouse, matte charcoal ceramic mug with a crisp **mint-emerald inner rim**.
- **Chair:** Matte black ergonomic mesh task chair featuring a subtle emerald-mint Y-back lumbar accent cap and mint top rim trim.
- **Avatar Silhouette:** Sleek matte obsidian-charcoal geometric robot with slightly crisper, subtly faceted bevel planes compared to Antigravity. Round dark ear pods with glowing mint circular rings. Recessed dark glossy visor displaying a glowing **crisp horizontal emerald-mint terminal light bar** above a subtle dim downward chevron (`⌄`). Gunmetal cylindrical articulated joints, faint mint wrist rings, and an **interlocking hexagonal-node geometric emblem** embossed on the chest. Sturdy rounded boots.

### 4.4 `claude_station.png` — Claude (Anthropic)
- **Desk Silhouette:** Mid-century-modern inspired **warm oiled walnut wood desk** with softly beveled curved corners and four **tapered angled cylindrical walnut legs tipped with brushed brass ferrules**. Anchored cleanly on a **flat-woven terracotta oval accent rug**.
- **Monitor Setup:** Dual clean thin-bezel flat landscape monitors side-by-side on a dark aged-bronze V-shaped dual arm. Displays show warm parchment/cream cards, espresso sidebar, soft peach/amber charts, and editorial document blocks.
- **Desk Props:** Iconic **matte cream ceramic dome desk lamp** on the left corner (hemispherical dome shade, thin brushed brass stem, circular brass base, warm amber inner glow), warm oatmeal felt desk mat, compact mechanical keyboard with alternating cream and terracotta keycaps, cream mouse, and a speckled cream ceramic mug.
- **Chair:** Mid-century ergonomic chair with curved molded **walnut outer shell back**, warm oatmeal-taupe fabric cushion/seat, and aged-bronze 5-star caster base.
- **Avatar Silhouette:** Warm, approachable cream ceramic rounded robot (friendly rounded proportions). Terracotta circular ear discs, terracotta rounded shoulder caps, terracotta lower torso/waist band, and terracotta knee caps. Glossy dark espresso curved visor showing **two warm soft-amber dot eyes and a subtle curved amber smile arc**. Brushed brass cylindrical joints at neck, shoulders, elbows, hips, and knees. Chest displays a clean **minimalist terracotta 12-ray sunburst/spark emblem**.

### 4.5 `office_props.png` — Studio Props
1. **Ergonomic Task Chair:** Matte dark charcoal frame, breathable curved mesh backrest with subtle lumbar support rib, adjustable T-armrests, pneumatic cylinder, 5-star wheeled caster base.
2. **Ceramic & Brass Desk Lamp:** Hemispherical matte cream ceramic dome shade (~`0.24 m` dia), slim brushed brass vertical stem (`~0.38 m` tall), round flat brass base, soft warm amber inner bulb glow.
3. **Potted Monstera Deliciosa:** Sculpted split fenestrated glossy green monstera leaves arching naturally from stems, seated inside a vertical-ribbed matte cream cylindrical ceramic pot elevated on a simple 4-leg oak wood cross-stand.
4. **Glass-Door Server Rack:** Half-height (~`1.35–1.60 m` tall) dark anodized aluminum enclosure with framed tinted glass front door, small vertical handle, 4 short rubber feet, and neatly stacked horizontal 1U/2U blades dotted with tiny cyan, emerald, and amber status LEDs.
5. **Trio of Ceramic Coffee Mugs:** Uniform rounded matte cylinder silhouettes (~`0.095 m` tall, smooth D-handle): (a) pearl-white with cyan band, (b) charcoal with mint rim, (c) speckled cream with unglazed terracotta base dip.
6. **Acoustic Wood Slat Wall Panel:** Square/rectangular modular tile with evenly spaced vertical beveled oak wood slats (`~0.03–0.04 m` wide, `~0.025 m` gap) backed onto thick dark charcoal acoustic felt.
7. **Central Wall Hub Frame:** Ultra-wide thin matte dark anodized rectangular bezel with softly rounded outer corners, dark glossy recessed display plane, and a continuous slim glowing gradient light bar (cyan → emerald → amber) running along the bottom lip.

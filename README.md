# Helicopter Flying Simulator

A browser-based helicopter flying simulator built with three.js. Learn what every switch, lever and gauge does, start the helicopter from cold yourself, then hover and fly.

**▶ Play in the browser:** https://yaroshitel.github.io/Helicopter-simulator-for-public-use/

**🖥 Desktop app (Windows / macOS / Linux, no browser needed, updates itself):** download once from the [latest release](https://github.com/Yaroshitel/Helicopter-simulator-for-public-use/releases/latest), see [DESKTOP.md](DESKTOP.md).

## Helicopters (Desktop Edition — 10 Aircraft)

| Aircraft | Category | Engine(s) | Main Rotor | Tail / Gear |
|---|---|---|---|---|
| **Robinson R22 Beta II** | Civil / Light | 1 × Lycoming O-360 (145 hp) | 2-blade teetering · 7.67 m · CCW | 2-blade · Fixed skids |
| **Robinson R44 Raven II** | Civil / Light | 1 × Lycoming IO-540 (245 hp) | 2-blade teetering · 10.06 m · CCW | 2-blade · Fixed skids |
| **Robinson R66 Turbine** | Civil / Light | 1 × Rolls-Royce RR300 (300 shp) | 2-blade teetering · 10.06 m · CCW | 2-blade · Fixed skids |
| **Bell 407GXi** | Civil / Executive | 1 × Rolls-Royce 250-C47E (862 shp) | 4-blade composite · 10.67 m · CCW | 2-blade · High skids |
| **Airbus H135** | Civil / HEMS | 2 × Safran Arrius 2B2+ (2 × 633 shp) | 4-blade bearingless · 10.40 m · CW | 10-blade Fenestron · Skids |
| **Mil Mi-8MTV** | Heavy Transport | 2 × Klimov TV3-117VM (2 × 2,200 shp) | 5-blade articulated · 21.29 m · CW | 3-blade · Fixed tricycle |
| **Mil Mi-24V Hind** | Attack / Gunship | 2 × Klimov TV3-117V (2 × 2,200 shp) | 5-blade articulated · 17.30 m · CW | 3-blade · Retractable tricycle |
| **Mil Mi-35M** | Attack / Gunship | 2 × Klimov VK-2500 (2 × 2,400 shp) | 5-blade composite · 17.30 m · CW | 4-blade X-scissor · Fixed tricycle |
| **Boeing AH-64D Apache** | Attack / Gunship | 2 × GE T700-GE-701C (2 × 1,890 shp) | 4-blade + Longbow radar · 14.63 m · CCW | 4-blade X-scissor · Tailwheel |
| **Bell AH-1W SuperCobra** | Attack / Gunship | 2 × GE T700-GE-401 (2 × 1,690 shp) | 2-blade wide-chord · 14.63 m · CCW | 2-blade · Fixed skids |

*(The browser version includes the R44 and Mi-8; all 10 aircraft with Blender-authored `.glb` exteriors in `tools/blender/` and tailored analog/glass 3D cockpits are in `native/`.)*

## Features

- Cold-start and shutdown lessons for each aircraft that tick off automatically and highlight the next control
- Hover over (or aim at, with Alt) any switch or gauge to learn what it does
- Built-in pilot's manual (press **M**) with pictures, diagrams and a guide to reading every round instrument
- Flight model with rotor RPM, governors, ground effect, translational lift, torque, vortex ring state, turbine lag and autorotation
- Rotor-driven handling: damping comes from the rotor disk itself (no artificial damping), gyroscopic pitch↔roll cross-coupling, flap-back that grows with collective, dynamic inflow and realistic inertias. Optional limited-authority SAS / attitude hold (HeliSAS-style on the R44, AP-34 with heading hold on the Mi-8) that works through the controls, off by default
- A river-valley world: a town of Soviet-era panel blocks and private houses with tin roofs, a ferro-alloy plant with smoking chimneys, a railway with a freight train, a bridge, moving traffic, forests, vineyards, a hilltop church and a high-voltage line; windows and street lights come on at night
- Day/night cycle with a moving sun, golden-hour sunsets, stars, moon, sun glare and lens flare, and airfield lights at night (time of day and cycle speed in the side panel, **N** = +1 hour)
- Glossy clear-coated paint and polished metal with live sky reflections, a reflective lake
- Reference-based Blender 4.2 PBR 3D models (`.glb`) and normal/roughness/metallic surface maps (rivets, panel seams, camouflage, concrete, asphalt, foliage, brushed metal) — see [ASSET_MANIFEST.md](ASSET_MANIFEST.md) for real-world photo references and asset provenance; the browser edition loads the `.glb`/`.png` assets asynchronously over HTTP(S) with seamless `file://` fallback
- Procedural engine, turbine, rotor and tail-rotor sound

## Controls

| Input | Action |
|---|---|
| Mouse | Cyclic (roll / pitch) |
| W / S | Collective up / down |
| A / D | Yaw pedals left / right |
| T / G | Throttle (R44) / correction grip (Mi-8) |
| Hold Alt | Free look — aim the dot at a switch and click (right-click = back) |
| V / C | 1st ⇄ 3rd person / cycle cameras |
| M | Pilot's manual |
| Space / X | Centre cyclic / pedals |
| N | Advance the time of day by one hour |
| Esc | Release the mouse |

Runs in Chrome or Edge on a desktop. Needs an internet connection to load three.js from a CDN.

*For learning and entertainment only — not an approved training device and not a substitute for any aircraft's flight manual.*

# Blender Animation Project

Animations built in [Blender](https://www.blender.org/) and driven by Claude Code.
Every scene is a plain Python script, so it can be read, versioned, tweaked and
re-rendered from the command line. Claude can also drive a *running* Blender
live through the BlenderMCP add-on.

## Layout

| Folder | What's in it |
| --- | --- |
| `scenes/` | One Python script per scene; running one builds the scene from nothing and renders it |
| `lib/` | Shared helpers: `render_settings.py` (Cycles/GPU/output) and `camera_utils.py` (look-at cameras) |
| `scripts/` | One-off tooling, e.g. `setup_blender_prefs.py` |
| `assets/` | Downloaded HDRIs, textures, models and the vendored add-on (gitignored: too large or third-party) |
| `renders/` | Output frames and videos (gitignored) |

## Machine

This project renders on a Windows 11 PC with an i7-12700KF, 32 GB RAM and an
RTX 3060 Ti (8 GB) GPU, using Blender 5.3 with Cycles + OptiX. Keep textures at
around 2K and use instancing so scenes fit in 8 GB of video memory.

## One-time setup

```powershell
winget install BlenderFoundation.Blender Gyan.FFmpeg astral-sh.uv
Invoke-WebRequest https://raw.githubusercontent.com/ahujasid/blender-mcp/main/addon.py -OutFile assets/vendor/addon.py
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --python scripts/setup_blender_prefs.py -- --addon assets/vendor/addon.py
```

The setup script installs and enables the BlenderMCP add-on (localhost only,
telemetry off, free Poly Haven assets on). It also switches Cycles to OptiX on
the GPU and saves Blender's preferences.

`.mcp.json` registers the `blender` MCP server (`uvx blender-mcp`) for Claude
Code in this folder. To use it, open Blender, press **N** in the 3D viewport,
open the **BlenderMCP** tab and click **Connect** (it auto-starts by default).
Claude can then inspect and change the live scene.

## Render a scene headless

```powershell
blender -b -P scenes/<name>.py
```

`-b` runs Blender in the background (no window) and `-P` runs the Python file.
If `blender` isn't on your PATH, use the full path,
`& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`.

Example: `blender -b -P scenes/test_scene.py` writes `renders/test_frame.png`
(1920x1080, Cycles, 128 samples, adaptive sampling, OpenImageDenoise). It takes
about 6 seconds on the RTX 3060 Ti.

## Turn frames into a video

```powershell
ffmpeg -framerate 30 -i renders/<scene>/frame_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 16 renders/<scene>.mp4
```

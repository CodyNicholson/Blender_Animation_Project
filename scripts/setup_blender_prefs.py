"""
One-time (repeatable) Blender preferences setup for this project.

What it does:
  1. Installs and enables the BlenderMCP add-on (lets Claude Code drive a
     running Blender over a local socket on localhost:9876).
  2. Switches Cycles to OptiX and enables the NVIDIA GPU (RTX 3060 Ti).
  3. Saves the user preferences so every future Blender session keeps them.

Run it headless (no window opens):

    blender -b --python scripts/setup_blender_prefs.py -- --addon assets/vendor/addon.py

Get addon.py first (we keep it out of git, it is a third-party file):

    Invoke-WebRequest https://raw.githubusercontent.com/ahujasid/blender-mcp/main/addon.py -OutFile assets/vendor/addon.py

Everything after the lone "--" on the command line is passed to this script
instead of to Blender. That is the standard trick for giving arguments to a
Blender Python script.
"""

import argparse
import os
import sys

import bpy  # Blender's Python API; only importable inside Blender itself.


def parse_args():
    # sys.argv holds Blender's own arguments too; keep only what follows "--".
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Set up Blender prefs for this project")
    parser.add_argument("--addon", default=None,
                        help="Path to BlenderMCP addon.py (skip MCP install if omitted)")
    parser.add_argument("--polyhaven", action="store_true", default=True,
                        help="Enable BlenderMCP's free Poly Haven asset integration")
    return parser.parse_args(argv)


def install_blender_mcp(addon_path, enable_polyhaven=True):
    """Install a single-file add-on and turn it on."""
    addon_path = os.path.abspath(addon_path)
    if not os.path.isfile(addon_path):
        raise FileNotFoundError(f"addon not found: {addon_path}")

    # addon_install copies the file into Blender's user add-ons folder
    # (%APPDATA%\Blender Foundation\Blender\5.3\scripts\addons on Windows).
    # The module name is the file name without ".py", here "addon".
    bpy.ops.preferences.addon_install(filepath=addon_path, overwrite=True)
    module = os.path.splitext(os.path.basename(addon_path))[0]
    bpy.ops.preferences.addon_enable(module=module)

    # Add-on preferences live under preferences.addons[<module>].preferences.
    addon = bpy.context.preferences.addons.get(module)
    if addon is not None:
        p = addon.preferences
        # Safety: stay on localhost and keep telemetry off (both are already
        # the defaults; we set them explicitly so the intent is visible).
        if hasattr(p, "bind_address"):
            p.bind_address = "localhost"
        if hasattr(p, "allow_remote_connections"):
            p.allow_remote_connections = False
        if hasattr(p, "telemetry_consent"):
            p.telemetry_consent = False
        # Poly Haven = free CC0 HDRIs, textures and models.
        if hasattr(p, "use_polyhaven"):
            p.use_polyhaven = enable_polyhaven
    print(f"[setup] BlenderMCP add-on '{module}' installed and enabled")


def enable_optix():
    """Tell Cycles to render on the NVIDIA GPU through OptiX."""
    # Cycles is itself an add-on; its settings are its add-on preferences.
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    cprefs.compute_device_type = "OPTIX"
    # Ask Cycles to (re)detect devices for the chosen backend.
    cprefs.refresh_devices()

    enabled = []
    for dev in cprefs.devices:
        # Each backend lists the GPU separately, plus the CPU. Use only the
        # OptiX GPU: mixing in the CPU usually slows OptiX renders down.
        dev.use = dev.type == "OPTIX"
        if dev.use:
            enabled.append(dev.name)
    if not enabled:
        raise RuntimeError("No OptiX device found; check the NVIDIA driver")
    print(f"[setup] Cycles compute: OPTIX on {', '.join(enabled)}")


def main():
    args = parse_args()
    if args.addon:
        install_blender_mcp(args.addon, args.polyhaven)
    enable_optix()
    # Persist everything to userpref.blend.
    bpy.ops.wm.save_userpref()
    print("[setup] user preferences saved")


if __name__ == "__main__":
    main()

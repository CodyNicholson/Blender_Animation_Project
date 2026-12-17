"""
Render setup helpers: one place to choose the engine, GPU, quality and output.

Every scene script calls these so all renders look and behave the same.
"""

import os

import bpy


def use_optix_gpu():
    """Make sure Cycles renders on the OptiX GPU in this session.

    scripts/setup_blender_prefs.py saves this permanently, but setting it
    here too means a scene still renders on the GPU on a fresh machine.
    Returns the names of the devices in use.
    """
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    cprefs.compute_device_type = "OPTIX"
    cprefs.refresh_devices()
    used = []
    for dev in cprefs.devices:
        dev.use = dev.type == "OPTIX"
        if dev.use:
            used.append(dev.name)
    if not used:
        raise RuntimeError("No OptiX GPU available; refusing to fall back to CPU silently")
    # The scene must also ask for the GPU (the default is CPU).
    bpy.context.scene.cycles.device = "GPU"
    return used


def setup_cycles(scene=None, samples=128, noise_threshold=0.01,
                 resolution=(1920, 1080), percentage=100):
    """Typical high-quality Cycles setup.

    samples          upper limit of samples per pixel
    noise_threshold  adaptive sampling stops a pixel early once it is this
                     clean (lower = cleaner and slower); 0.01 is the default
    """
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"

    cyc = scene.cycles
    cyc.samples = samples
    cyc.use_adaptive_sampling = True
    cyc.adaptive_threshold = noise_threshold

    # Denoising: OpenImageDenoise (Intel's AI denoiser) gives the cleanest
    # stills; it can run on the GPU in recent Blender versions.
    cyc.use_denoising = True
    cyc.denoiser = "OPENIMAGEDENOISE"
    if hasattr(cyc, "denoising_use_gpu"):
        cyc.denoising_use_gpu = True

    # More light bounces than default for nicer glass and metal.
    cyc.max_bounces = 16
    cyc.transmission_bounces = 16
    cyc.glossy_bounces = 8
    # Clamp very bright indirect samples: removes "fireflies" for a tiny
    # loss of accuracy.
    cyc.sample_clamp_indirect = 10.0

    r = scene.render
    r.resolution_x, r.resolution_y = resolution
    r.resolution_percentage = percentage

    # AgX is Blender's modern view transform: natural highlight roll-off.
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            continue  # look names differ between Blender versions
    return scene


def set_png_output(path, scene=None, color_depth="16"):
    """Render to a PNG at `path` (folders are created if needed)."""
    scene = scene or bpy.context.scene
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    scene.render.filepath = os.path.abspath(path)
    img = scene.render.image_settings
    img.file_format = "PNG"
    img.color_mode = "RGB"
    img.color_depth = color_depth
    img.compression = 15

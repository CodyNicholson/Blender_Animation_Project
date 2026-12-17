"""
Test scene: a glass sphere, a gold Suzanne and a chrome cube on a curved
studio backdrop, lit by two area lights. It renders one 1920x1080 frame on
the GPU (Cycles + OptiX) to renders/test_frame.png.

Run it headless from the repo root:

    blender -b -P scenes/test_scene.py

  -b  background: no window, just compute
  -P  run this Python file (same as --python)

How a Blender Python scene script works:
  * `bpy` is the Blender API. bpy.data holds every data-block (meshes,
    materials, lights...), bpy.context is "what's current" (the scene).
  * Objects = transform (location/rotation/scale) + data (mesh, light...).
  * Materials are node graphs, the same nodes you see in the Shader Editor.
"""

import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Vector

# Let this script import our shared helpers from lib/ (one folder up).
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from lib.camera_utils import add_look_at_camera  # noqa: E402
from lib.render_settings import set_png_output, setup_cycles, use_optix_gpu  # noqa: E402

OUTPUT = os.path.join(REPO_ROOT, "renders", "test_frame.png")


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def clear_scene():
    """Delete everything from Blender's default startup scene (cube, light,
    camera) so we start from nothing."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights,
                 bpy.data.cameras):
        for block in list(coll):
            coll.remove(block)


def principled_material(name, **inputs):
    """Make a material whose node tree is a single Principled BSDF.

    Keyword arguments are Principled BSDF input names with spaces replaced
    by underscores, e.g. Base_Color=(1, 0, 0, 1), Roughness=0.2.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True  # (always on in Blender 5, harmless to set)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    for key, value in inputs.items():
        socket_name = key.replace("_", " ")
        if socket_name in bsdf.inputs:
            bsdf.inputs[socket_name].default_value = value
        else:
            print(f"warning: Principled BSDF has no input '{socket_name}'")
    return mat


def rest_on_floor(obj, floor_z=0.0):
    """Move an object up/down so its lowest point touches the floor.

    We check the real vertices *after* modifiers (the "evaluated" mesh),
    not the bounding box: a rotated box dips below the actual surface and
    would leave the object floating.
    """
    bpy.context.view_layer.update()  # make sure matrices are current
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    lowest = min((obj.matrix_world @ v.co).z for v in mesh.vertices)
    evaluated.to_mesh_clear()  # free the temporary mesh
    obj.location.z += floor_z - lowest


def shade_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True


# --------------------------------------------------------------------------
# Scene building
# --------------------------------------------------------------------------

def build_backdrop():
    """A photo-studio 'cyclorama': a floor that curves up into a back wall,
    so there is no visible horizon line.

    We draw its side profile (a line with a rounded corner) with bmesh,
    Blender's low-level mesh-editing API, then extrude it sideways.
    """
    radius, depth, height, width = 3.0, 8.0, 8.0, 30.0
    profile = []
    # Floor: from the front (y = -depth) to where the curve starts (y = 0).
    for i in range(9):
        profile.append((-depth + depth * i / 8, 0.0))
    # Quarter circle bending up into the wall.
    for i in range(1, 17):
        a = (math.pi / 2) * i / 16
        profile.append((radius * math.sin(a), radius * (1 - math.cos(a))))
    # Wall going straight up.
    for i in range(1, 5):
        profile.append((radius, radius + (height - radius) * i / 4))

    bm = bmesh.new()
    left = [bm.verts.new((-width / 2, y, z)) for y, z in profile]
    right = [bm.verts.new((width / 2, y, z)) for y, z in profile]
    for i in range(len(profile) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))

    mesh = bpy.data.meshes.new("Backdrop")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Backdrop", mesh)
    bpy.context.scene.collection.objects.link(obj)
    shade_smooth(obj)

    # Push it back a little so the curve sits behind the objects.
    obj.location.y = 1.5
    obj.data.materials.append(principled_material(
        "Backdrop", Base_Color=(0.32, 0.31, 0.3, 1.0), Roughness=0.5))
    return obj


def build_hero_objects():
    # 1) Glass sphere. Transmission = light passes through; IOR 1.45 = glass.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48,
                                         radius=0.85, location=(-1.35, 0.2, 0))
    glass = bpy.context.active_object
    glass.name = "GlassSphere"
    shade_smooth(glass)
    glass.data.materials.append(principled_material(
        "Glass", Base_Color=(1.0, 1.0, 1.0, 1.0), Roughness=0.0,
        Transmission_Weight=1.0, IOR=1.45))
    rest_on_floor(glass)

    # 2) Gold Suzanne (Blender's monkey mascot), smoothed with a
    #    Subdivision Surface modifier (modifiers are non-destructive).
    bpy.ops.mesh.primitive_monkey_add(size=1.5, location=(0.55, 0.6, 0),
                                      rotation=(math.radians(-10), 0, math.radians(-20)))
    monkey = bpy.context.active_object
    monkey.name = "GoldSuzanne"
    sub = monkey.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = 2          # viewport
    sub.render_levels = 3   # final render
    shade_smooth(monkey)
    monkey.data.materials.append(principled_material(
        "Gold", Base_Color=(1.0, 0.71, 0.29, 1.0), Metallic=1.0, Roughness=0.18))
    rest_on_floor(monkey)

    # 3) Chrome cube with rounded edges (Bevel modifier) and a clear coat.
    bpy.ops.mesh.primitive_cube_add(size=0.7, location=(1.95, -0.8, 0),
                                    rotation=(0, 0, math.radians(30)))
    cube = bpy.context.active_object
    cube.name = "ChromeCube"
    bevel = cube.modifiers.new("Bevel", "BEVEL")
    bevel.width = 0.06
    bevel.segments = 6
    shade_smooth(cube)
    cube.data.materials.append(principled_material(
        "Chrome", Base_Color=(0.9, 0.9, 0.92, 1.0), Metallic=1.0, Roughness=0.06,
        Coat_Weight=0.5))
    rest_on_floor(cube)
    return glass, monkey, cube


def add_area_light(name, location, target, power, size, color):
    """Area light = a glowing rectangle, like a photographer's softbox.
    Bigger size = softer shadows. Power is in watts."""
    data = bpy.data.lights.new(name, type="AREA")
    data.energy = power
    data.size = size
    data.color = color
    light = bpy.data.objects.new(name, data)
    light.location = location
    bpy.context.scene.collection.objects.link(light)
    # Point the light at the target: lights shine down their -Z axis too.
    direction = Vector(target) - Vector(location)
    light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return light


def build_lighting():
    # Key light: big, warm, front-left, high.
    add_area_light("Key", (-4.0, -4.0, 5.0), (0, 0, 0.6), 450, 4.0, (1.0, 0.93, 0.85))
    # Rim light: behind-right, cool, outlines the shapes against the wall.
    # (Placed well in front of the wall: too close and it paints a hard-edged
    # bright patch onto the backdrop.)
    add_area_light("Rim", (3.5, 1.2, 3.5), (0, 0, 0.6), 350, 2.0, (0.75, 0.85, 1.0))
    # Faint fill from the world so shadows are not pure black.
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.05, 0.06, 0.08, 1.0)
    bg.inputs["Strength"].default_value = 1.0


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    clear_scene()
    build_backdrop()
    glass, monkey, cube = build_hero_objects()
    build_lighting()

    # Slightly low, telephoto-ish camera with gentle depth of field on Suzanne.
    add_look_at_camera(location=(0.0, -11.0, 2.4), target=(0.25, 0.1, 0.75),
                       lens=55, focus_object=monkey, f_stop=2.8)

    devices = use_optix_gpu()
    setup_cycles(samples=128, noise_threshold=0.005, resolution=(1920, 1080))
    # 8-bit so it previews cleanly anywhere; final frames can use 16-bit/EXR.
    set_png_output(OUTPUT, color_depth="8")

    print(f"[test_scene] Blender {bpy.app.version_string}")
    print(f"[test_scene] Cycles device={bpy.context.scene.cycles.device} "
          f"backend={bpy.context.preferences.addons['cycles'].preferences.compute_device_type} "
          f"using {devices}")

    # Handlers are callbacks Blender runs on events. render_stats fires with
    # the status-bar text (which includes memory use); keep the last one.
    stats = {"last": "", "mem": ""}

    def on_stats(text):
        stats["last"] = text
        if "Peak" in text:  # e.g. "... Mem:310.5M, Peak:350.2M | ..."
            stats["mem"] = text

    bpy.app.handlers.render_stats.append(on_stats)

    start = time.perf_counter()
    bpy.ops.render.render(write_still=True)  # render + save to filepath
    elapsed = time.perf_counter() - start
    print(f"[test_scene] render time: {elapsed:.1f} s -> {OUTPUT}")
    print(f"[test_scene] final stats: {stats['last']}")
    print(f"[test_scene] memory stats: {stats['mem'] or 'not reported'}")


if __name__ == "__main__":
    main()

"""
Camera helpers.

The key idea: instead of working out rotation angles by hand, we put an
invisible "Empty" object where we want to look and add a Track To
constraint, so the camera always points at it (even while either moves).
"""

import bpy
from mathutils import Vector


def add_look_at_camera(location, target, lens=50.0, name="Camera",
                       focus_object=None, f_stop=None):
    """Create a camera at `location` that always looks at `target`.

    location      (x, y, z) of the camera
    target        (x, y, z) point to aim at
    lens          focal length in mm (35 wide, 50 normal, 85+ tele)
    focus_object  object to keep in focus when depth of field is on
    f_stop        aperture; smaller numbers = blurrier background.
                  None leaves depth of field off.
    Returns (camera_object, target_empty).
    """
    scene = bpy.context.scene

    # Camera data (lens etc.) and the object that places it in the scene
    # are separate things in Blender: data-block + object.
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam = bpy.data.objects.new(name, cam_data)
    cam.location = Vector(location)
    scene.collection.objects.link(cam)

    # The aim point: an Empty is an object with no geometry.
    aim = bpy.data.objects.new(f"{name}_Target", None)
    aim.location = Vector(target)
    aim.empty_display_size = 0.2
    scene.collection.objects.link(aim)

    track = cam.constraints.new(type="TRACK_TO")
    track.target = aim
    track.track_axis = "TRACK_NEGATIVE_Z"  # cameras look down their -Z axis
    track.up_axis = "UP_Y"

    if f_stop is not None:
        cam_data.dof.use_dof = True
        cam_data.dof.aperture_fstop = f_stop
        cam_data.dof.focus_object = focus_object or aim

    scene.camera = cam  # the camera used for rendering
    return cam, aim

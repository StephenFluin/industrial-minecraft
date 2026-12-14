#!/usr/bin/env python3
"""A cinematic flyby of the machine models, as a GIF and an MP4.

Run from the mod root, after tools/render_machines.py has saved the models to models/*.blend:
  python3 tools/flyby.py             render every frame, then encode docs/flyby.gif and docs/flyby.mp4
  python3 tools/flyby.py --stills    render six frames round the camera path as a contact sheet
  python3 tools/flyby.py --encode    encode again from the frames already rendered

All thirteen models are laid out as a small factory at dusk with their lights on and their
animations looping. A perspective camera flies a closed circuit: out along the front row, low and
close, then back high and wide, ending where it began so the film loops. Frames go to
IMF_FRAMES (default /tmp/imf-flyby). Needs a Blender that can render on the GPU (see
render_machines.py) and ffmpeg.
"""
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
FPS = 20
LENGTH = 192            # frames: six turns of the machines' 32-frame loops, so the film repeats seamlessly
SIZE = (1280, 720)
GIF_WIDTH = 480         # 480 px wide at 15 frames a second keeps the GIF under 10 MB
GIF_FPS = 15

# machine -> (x, y) on the ground and the colour of its accent parts
LAYOUT = {
    "crusher": ((-10.5, 0.0), (0.25, 0.4, 0.9)),
    "smelter": ((-6.3, 0.0), (0.9, 0.5, 0.15)),
    "infuser": ((-2.1, 0.0), (0.8, 0.25, 0.2)),
    "washer": ((2.1, 0.0), (0.25, 0.55, 0.9)),
    "crystallizer": ((6.3, 0.0), (0.3, 0.8, 0.85)),
    "injector": ((10.5, 0.0), (0.7, 0.8, 0.2)),
    "dissolver": ((-8.0, 8.5), (0.35, 0.7, 0.3)),
    "farm": ((-1.5, 8.0), (0.45, 0.75, 0.3)),
    "controller": ((5.0, 8.5), (0.25, 0.6, 1.0)),
    "interface": ((8.6, 7.2), (0.25, 0.6, 1.0)),
    "disk-drive": ((9.9, 7.2), (0.25, 0.6, 1.0)),
    "importer": ((8.6, 9.2), (0.25, 0.6, 1.0)),
    "exporter": ((9.9, 9.2), (0.9, 0.5, 0.15)),
}


def camera_at(t):
    """Camera position and the point it looks at, for t from 0 to 1 round a closed circuit: out along
    the front row low and close, then back high and wide. The near pass is taken more slowly."""
    angle = 2 * math.pi * t + 0.35 * (math.cos(2 * math.pi * t) - 1)
    swing = math.sin(angle)
    x = -14.0 * math.cos(angle)
    return (x, -13.0 + 6.0 * swing, 7.9 - 5.6 * swing), ((0.5 + 0.25 * swing) * x, 2.5 - 2.5 * swing, 0.7)


try:
    import bpy
except ImportError:
    bpy = None


if bpy:
    from mathutils import Vector

    sys.path.insert(0, str(ROOT / "tools"))
    import render_machines as rm

    def loop_forever():
        """Make every animation that came with the models repeat."""
        for action in bpy.data.actions:
            for layer in action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for curve in bag.fcurves:
                            if not curve.modifiers:
                                curve.modifiers.new("CYCLES")

    def light_up(mat, spec, tint):
        """Switch a model's material to its working look."""
        kind = mat.name.split(".")[0]
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
        if not bsdf:
            return

        def emit(color, strength):
            bsdf.inputs["Emission Color"].default_value = (*color, 1)
            bsdf.inputs["Emission Strength"].default_value = strength

        led = spec.get("led", (0.35, 1.0, 0.45))
        if kind == "hot" and spec.get("hot"):
            emit(spec["hot"], 1.5)
        elif kind == "screen":
            emit((0.25, 0.9, 1.0), 1.4)
        elif kind == "lamp":
            emit((1.0, 0.82, 0.5), 6.0)
        elif kind in ("led1", "led2"):
            emit(led, 4.0)
        elif kind == "led3":
            emit((1.0, 0.55, 0.1), 4.0)
        elif kind == "spark" and spec.get("hot"):
            bsdf.inputs["Alpha"].default_value = 1.0
            emit(spec["hot"], 12.0)
        elif kind == "accent":
            for node in mat.node_tree.nodes:   # the grey that worn() scales by its dirt
                if node.type == "VECT_MATH" and node.operation == "SCALE" and not node.inputs[0].is_linked \
                        and abs(node.inputs[0].default_value[0] - 0.5) < 0.01:
                    node.inputs[0].default_value = tint

    def place(name, at, tint):
        with bpy.data.libraries.load(str(MODELS / f"{name}.blend")) as (source, target):
            target.objects = list(source.objects)
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        root.location = (at[0], at[1], 0)
        seen = set()
        for obj in target.objects:
            if obj is None or obj.type in ("CAMERA", "LIGHT"):
                continue
            bpy.context.scene.collection.objects.link(obj)
            if obj.parent is None:
                obj.parent = root
            for slot in obj.material_slots:
                if slot.material and slot.material.name not in seen:
                    seen.add(slot.material.name)
                    light_up(slot.material, rm.MACHINES[name], tint)

    def ground():
        bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0))
        mat = rm.material("ground", (0.2, 0.15, 0.09), 0.0, 0.95)
        tree = mat.node_tree
        bsdf = tree.nodes["Principled BSDF"]
        coords = rm.n_coords(tree)
        patches = rm.n_noise(tree, coords, 0.35, 8)
        grit = rm.n_noise(tree, coords, 9.0, 6)
        color = rm.n_mix(tree, rm.n_remap(tree, patches, 0.0, 1.0, 0.35, 0.65), (0.2, 0.15, 0.085), (0.13, 0.14, 0.06))
        color = rm.n_mix(tree, rm.n_remap(tree, grit, 0.0, 0.5, 0.4, 0.7), color, (0.3, 0.24, 0.15))
        tree.links.new(color, bsdf.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.5
        tree.links.new(grit, bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        bpy.context.active_object.data.materials.append(mat)
        # concrete pads under the two rows
        pad = rm.worn(rm.material("pad", (0.3, 0.3, 0.29), 0.0, 0.8), 6, grime=0.5, rust=0.1, chips=0.2)
        rm.box("pad", (25.5, 4.6, 0.08), (0, 0, 0.02), pad, 0.03)
        rm.box("pad", (23.0, 6.6, 0.08), (0.2, 8.4, 0.02), pad, 0.03)

    def build(stills):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        rm.FRAMES = rm.DEFAULT_FRAMES
        scene.render.engine = "CYCLES"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for device_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                prefs.compute_device_type = device_type
                prefs.refresh_devices()
            except Exception:
                continue
            if any(d.type == device_type for d in prefs.devices):
                for device in prefs.devices:
                    device.use = device.type == device_type
                scene.cycles.device = "GPU"
                break
        print("IMF render device:", scene.cycles.device)
        scene.cycles.samples = 96
        scene.cycles.use_denoising = True
        scene.render.resolution_x, scene.render.resolution_y = SIZE
        scene.render.resolution_percentage = 100
        scene.render.fps = FPS
        scene.frame_start, scene.frame_end = 1, LENGTH
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"

        # dusk: a low warm sun, a dim blue sky that fades to orange at the horizon
        world = bpy.data.worlds.new("world")
        world.use_nodes = True
        tree = world.node_tree
        background = tree.nodes["Background"]
        gradient = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Generated"], gradient.inputs[0])
        sky = rm.n_mix(tree, rm.n_remap(tree, gradient.outputs["Z"], 0.0, 1.0, 0.0, 0.35), (0.95, 0.5, 0.25), (0.1, 0.16, 0.35))
        tree.links.new(sky, background.inputs["Color"])
        background.inputs["Strength"].default_value = 0.35
        scene.world = world
        sun_data = bpy.data.lights.new("sun", "SUN")
        sun_data.energy = 2.6
        sun_data.color = (1.0, 0.72, 0.45)
        sun_data.angle = math.radians(4)
        sun = bpy.data.objects.new("sun", sun_data)
        scene.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(68), 0, math.radians(-58))

        ground()
        for name, (at, tint) in LAYOUT.items():
            place(name, at, tint)
        loop_forever()

        camera_data = bpy.data.cameras.new("camera")
        camera_data.lens = 32
        camera_data.dof.use_dof = True
        camera_data.dof.aperture_fstop = 1.2
        camera = bpy.data.objects.new("camera", camera_data)
        scene.collection.objects.link(camera)
        scene.camera = camera
        target = bpy.data.objects.new("target", None)
        scene.collection.objects.link(target)
        camera_data.dof.focus_object = target
        track = camera.constraints.new("TRACK_TO")
        track.target = target
        track.track_axis = "TRACK_NEGATIVE_Z"
        track.up_axis = "UP_Y"
        bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
        for frame in range(1, LENGTH + 1):
            camera.location, target.location = camera_at((frame - 1) / LENGTH)
            camera.keyframe_insert("location", frame=frame)
            target.keyframe_insert("location", frame=frame)

        frames_dir = sys.argv[sys.argv.index("--") + 1]
        if stills:
            for frame in (1, 33, 65, 97, 129, 161):
                scene.frame_set(frame)
                scene.render.filepath = os.path.join(frames_dir, f"still-{frame:04d}.png")
                bpy.ops.render.render(write_still=True)
        else:
            scene.render.filepath = os.path.join(frames_dir, "flyby-")
            bpy.ops.render.render(animation=True)

    if __name__ == "__main__":
        build("stills" in sys.argv)


def main():
    from render_machines import find_blender

    stills = "--stills" in sys.argv
    frames_dir = Path(os.environ.get("IMF_FRAMES", "/tmp/imf-flyby"))
    frames_dir.mkdir(parents=True, exist_ok=True)
    if "--encode" not in sys.argv:
        subprocess.run([find_blender(), "-b", "--factory-startup", "-P", __file__, "--", str(frames_dir)] + (["stills"] if stills else []),
                       check=True, stdout=open(frames_dir / "blender.log", "w"))
    if stills:
        from PIL import Image

        shots = [Image.open(p).convert("RGB").resize((640, 360)) for p in sorted(frames_dir.glob("still-*.png"))]
        sheet = Image.new("RGB", (1280, 360 * ((len(shots) + 1) // 2)))
        for index, shot in enumerate(shots):
            sheet.paste(shot, ((index % 2) * 640, (index // 2) * 360))
        sheet.save(frames_dir / "stills.png")
        print(frames_dir / "stills.png")
        return
    source = ["-framerate", str(FPS), "-i", str(frames_dir / "flyby-%04d.png")]
    quiet = ["ffmpeg", "-y", "-loglevel", "error"]
    subprocess.run(quiet + source + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(ROOT / "docs" / "flyby.mp4")], check=True)
    palette = f"fps={GIF_FPS},scale={GIF_WIDTH}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=112:stats_mode=diff[p];" \
              "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle"
    subprocess.run(quiet + source + ["-vf", palette, str(ROOT / "docs" / "flyby.gif")], check=True)
    for name in ("flyby.gif", "flyby.mp4"):
        print(f"docs/{name}", f"{(ROOT / 'docs' / name).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__" and not bpy:
    sys.path.insert(0, str(ROOT / "tools"))
    main()

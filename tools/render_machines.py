#!/usr/bin/env python3
"""Machine sprites rendered from procedural 3D models in Blender.

Run from the mod root:  python3 tools/render_machines.py [machine ...]

Outside Blender this script launches `blender` on itself to render frames, then packs them into
sprite sheets under graphics/entity/rendered/:
  <machine>.png         animated body sheet
  <machine>-mask.png    the accent-coloured parts only, lit in white, to be tinted per tier in Lua
  <machine>-shadow.png  ground shadow
Scale: 64 px per tile (use scale = 0.5 in Lua). The camera matches Factorio's: orthographic, pitched
45 degrees, with the image stretched vertically by sqrt(2) so ground tiles come out square.
"""
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "graphics" / "entity" / "rendered"
PX_PER_TILE = 64
SUPERSAMPLE = 2
FRAMES = 16

# machine -> view width/height in tiles, height of the camera target above ground, columns in the sheet
MACHINES = {
    "crusher": {"view": (5.0, 5.0), "target_z": 0.55, "columns": 8},
}

try:
    import bpy
except ImportError:
    bpy = None


# ======================================================================================
# Inside Blender
# ======================================================================================
if bpy:
    from mathutils import Vector

    def material(name, color, metallic=0.0, roughness=0.5, emission=None, strength=0.0):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1)
            bsdf.inputs["Emission Strength"].default_value = strength
        return mat

    def worn(mat, scale=14.0, amount=0.25):
        """Break up flat surfaces with a little noise in roughness and bump."""
        tree = mat.node_tree
        bsdf = tree.nodes["Principled BSDF"]
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 6
        ramp = tree.nodes.new("ShaderNodeMapRange")
        ramp.inputs["To Min"].default_value = bsdf.inputs["Roughness"].default_value - amount / 2
        ramp.inputs["To Max"].default_value = bsdf.inputs["Roughness"].default_value + amount
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
        tree.links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    def box(name, size, location, mat, bevel=0.03, rotation=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=rotation)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = size
        bpy.ops.object.transform_apply(scale=True)
        if bevel:
            mod = obj.modifiers.new("bevel", "BEVEL")
            mod.width = bevel
            mod.segments = 3
        obj.data.materials.append(mat)
        return obj

    def cylinder(name, radius, depth, location, mat, rotation=(0, 0, 0), vertices=32, bevel=0.0):
        bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=location, rotation=rotation,
                                            vertices=vertices)
        obj = bpy.context.active_object
        obj.name = name
        if bevel:
            mod = obj.modifiers.new("bevel", "BEVEL")
            mod.width = bevel
            mod.segments = 2
        bpy.ops.object.shade_smooth()
        obj.data.materials.append(mat)
        return obj

    def parent(child, to):
        child.parent = to
        child.matrix_parent_inverse = to.matrix_world.inverted()

    # ---------------------------------------------------------------- crusher
    def build_crusher(m):
        """A squat pale block with an open hopper on top and two toothed rollers turning inside."""
        box("plinth", (2.86, 2.86, 0.22), (0, 0, 0.11), m["dark"], 0.04)
        box("body", (2.62, 2.62, 0.95), (0, 0, 0.66), m["casing"], 0.07)
        # corner posts
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("post", (0.26, 0.26, 1.12), (sx * 1.25, sy * 1.25, 0.72), m["dark"], 0.04)
                box("post-cap", (0.3, 0.3, 0.08), (sx * 1.25, sy * 1.25, 1.3), m["accent"], 0.02)
        # accent band around the body
        box("band-front", (2.66, 0.04, 0.16), (0, -1.31, 0.42), m["accent"], 0.01)
        box("band-left", (0.04, 2.66, 0.16), (-1.31, 0, 0.42), m["accent"], 0.01)
        box("band-right", (0.04, 2.66, 0.16), (1.31, 0, 0.42), m["accent"], 0.01)
        # front face: control panel, vent, output chute
        box("panel", (0.9, 0.06, 0.42), (-0.62, -1.32, 0.82), m["dark"], 0.02)
        box("screen", (0.5, 0.03, 0.22), (-0.74, -1.36, 0.84), m["glow"], 0.01)
        for k in range(3):
            box("button", (0.07, 0.04, 0.07), (-0.36, -1.36, 0.74 + k * 0.09), m["accent"], 0.01)
        for k in range(5):
            box("vent", (0.7, 0.05, 0.035), (0.62, -1.32, 0.68 + k * 0.075), m["dark"], 0.008)
        box("chute", (0.62, 0.34, 0.2), (0.62, -1.4, 0.3), m["steel"], 0.03)
        box("chute-mouth", (0.5, 0.05, 0.11), (0.62, -1.575, 0.3), m["black"], 0.0)
        # hopper: four sloped walls around an open pit
        box("rim", (2.3, 2.3, 0.1), (0, 0, 1.18), m["dark"], 0.03)
        box("pit", (1.86, 1.86, 0.2), (0, 0, 1.15), m["black"], 0.0)
        wall = 0.14
        for sy in (-1, 1):
            box("hopper-x", (2.2, wall, 0.5), (0, sy * 1.0, 1.42), m["casing"], 0.03, rotation=(sy * math.radians(-18), 0, 0))
        for sx in (-1, 1):
            box("hopper-y", (wall, 2.2, 0.5), (sx * 1.0, 0, 1.42), m["casing"], 0.03, rotation=(0, sx * math.radians(18), 0))
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("hopper-corner", (0.2, 0.2, 0.56), (sx * 1.03, sy * 1.03, 1.44), m["accent"], 0.03)
        # rollers (axis along X), counter-rotating
        rollers = []
        teeth = 8
        for index, y in enumerate((-0.42, 0.42)):
            roller = cylinder("roller", 0.3, 1.74, (0, y, 1.3), m["steel"], rotation=(0, math.radians(90), 0), bevel=0.02)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)   # so the spin is a plain rotation about X
            for ring in range(6):
                x = -0.72 + ring * 0.288
                for tooth in range(teeth):
                    angle = 2 * math.pi * (tooth + 0.5 * (ring % 2)) / teeth
                    t = box("tooth", (0.2, 0.13, 0.16), (x, y + math.cos(angle) * 0.34, 1.3 + math.sin(angle) * 0.34),
                            m["tooth"], 0.02, rotation=(angle - math.pi / 2, 0, 0))
                    parent(t, roller)
            for sx in (-1, 1):
                cylinder("bearing", 0.16, 0.12, (sx * 0.93, y, 1.3), m["accent"], rotation=(0, math.radians(90), 0))
            direction = 1 if index == 0 else -1
            # one tooth pitch over the whole loop, so the animation repeats seamlessly
            for frame in (1, FRAMES + 1):
                roller.rotation_euler = (direction * (frame - 1) / FRAMES * 2 * math.pi / teeth, 0, 0)
                roller.keyframe_insert("rotation_euler", frame=frame)
            rollers.append(roller)
        for roller in rollers:
            if roller.animation_data and roller.animation_data.action:
                for fcurve in getattr(roller.animation_data.action, "fcurves", []):
                    for point in fcurve.keyframe_points:
                        point.interpolation = "LINEAR"
        # side pipe run for silhouette
        for sy in (-0.6, 0.6):
            cylinder("pipe", 0.09, 0.5, (1.4, sy, 0.75), m["steel"], rotation=(0, math.radians(90), 0))
        cylinder("pipe-v", 0.09, 1.3, (1.56, 0, 0.75), m["steel"], rotation=(math.radians(90), 0, 0))

    BUILDERS = {"crusher": build_crusher}

    # ---------------------------------------------------------------- scene
    def setup_scene(spec):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            for device in prefs.devices:
                device.use = True
            scene.cycles.device = "GPU"
        except Exception as error:  # fall back to CPU
            print("GPU unavailable:", error)
        scene.cycles.samples = 96
        scene.cycles.use_denoising = True
        scene.render.film_transparent = True
        scene.view_settings.view_transform = "Standard"
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        width, height = spec["view"]
        scene.render.resolution_x = int(width * PX_PER_TILE * SUPERSAMPLE)
        # rendered squashed; stretched by sqrt(2) when packing
        scene.render.resolution_y = int(round(height * PX_PER_TILE * SUPERSAMPLE / math.sqrt(2)))
        scene.render.resolution_percentage = 100
        scene.frame_start, scene.frame_end = 1, FRAMES
        bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

        world = bpy.data.worlds.new("world")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.78, 0.82, 0.9, 1)
        world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
        scene.world = world

        camera_data = bpy.data.cameras.new("camera")
        camera_data.type = "ORTHO"
        camera_data.ortho_scale = width
        camera = bpy.data.objects.new("camera", camera_data)
        scene.collection.objects.link(camera)
        target = Vector((0, 0, spec["target_z"]))
        camera.location = target + Vector((0, -20, 20))
        camera.rotation_euler = (math.radians(45), 0, 0)
        scene.camera = camera

        sun_data = bpy.data.lights.new("sun", "SUN")
        sun_data.energy = 2.6
        sun_data.angle = math.radians(6)
        sun = bpy.data.objects.new("sun", sun_data)
        scene.collection.objects.link(sun)
        # light from the upper left front, so shadows fall to the right like the base game's
        sun.rotation_euler = (math.radians(14), math.radians(-46), 0)
        return scene

    def render_machine(name, frames_dir):
        spec = MACHINES[name]
        scene = setup_scene(spec)
        m = {
            "casing": worn(material("casing", (0.72, 0.74, 0.78), 0.35, 0.45)),
            "dark": worn(material("dark", (0.16, 0.17, 0.2), 0.6, 0.5)),
            "steel": worn(material("steel", (0.42, 0.44, 0.47), 0.9, 0.35), 30),
            "tooth": material("tooth", (0.62, 0.62, 0.6), 0.95, 0.3),
            "black": material("black", (0.015, 0.015, 0.02), 0.0, 0.9),
            "glow": material("glow", (0.02, 0.05, 0.06), 0.0, 0.3, emission=(0.25, 0.9, 1.0), strength=2.5),
            "accent": material("accent", (0.5, 0.5, 0.5), 0.2, 0.45),
        }
        BUILDERS[name](m)
        machine_objects = [o for o in scene.objects if o.type == "MESH"]

        # 1. body animation
        scene.render.filepath = os.path.join(frames_dir, f"{name}-body-")
        bpy.ops.render.render(animation=True)

        # 2. accent mask: accent parts lit in white, everything else a holdout (still occludes)
        holdout = bpy.data.materials.new("holdout")
        holdout.use_nodes = True
        tree = holdout.node_tree
        tree.nodes.clear()
        out = tree.nodes.new("ShaderNodeOutputMaterial")
        tree.links.new(tree.nodes.new("ShaderNodeHoldout").outputs[0], out.inputs["Surface"])
        white = material("accent-white", (0.9, 0.9, 0.9), 0.1, 0.5)
        for obj in machine_objects:
            for slot in obj.material_slots:
                slot.material = white if slot.material.name == "accent" else holdout
        scene.frame_set(1)
        scene.render.filepath = os.path.join(frames_dir, f"{name}-mask.png")
        bpy.ops.render.render(write_still=True)

        # 3. shadow: only what the machine casts onto the ground
        for obj in machine_objects:
            obj.visible_camera = False
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
        bpy.context.active_object.is_shadow_catcher = True
        scene.render.filepath = os.path.join(frames_dir, f"{name}-shadow.png")
        bpy.ops.render.render(write_still=True)

    if __name__ == "__main__":
        arguments = sys.argv[sys.argv.index("--") + 1:]
        frames_dir, names = arguments[0], arguments[1:]
        for machine in names:
            render_machine(machine, frames_dir)


# ======================================================================================
# Outside Blender: launch the render, then pack sprite sheets
# ======================================================================================
def pack(name, frames_dir):
    from PIL import Image

    spec = MACHINES[name]
    width, height = (int(v * PX_PER_TILE) for v in spec["view"])

    def load(path):
        return Image.open(path).convert("RGBA").resize((width, height), Image.LANCZOS)

    frames = [load(frames_dir / f"{name}-body-{index:04d}.png") for index in range(1, FRAMES + 1)]
    mask = load(frames_dir / f"{name}-mask.png")
    shadow = load(frames_dir / f"{name}-shadow.png")

    # crop every sheet to the same box so one shift serves all layers
    box = None
    for image in frames + [mask]:
        b = image.getbbox()
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    box = (box[0] // 2 * 2, box[1] // 2 * 2, -(-box[2] // 2) * 2, -(-box[3] // 2) * 2)
    w, h = box[2] - box[0], box[3] - box[1]
    columns = spec["columns"]
    sheet = Image.new("RGBA", (w * columns, h * (FRAMES // columns)))
    for index, frame in enumerate(frames):
        sheet.paste(frame.crop(box), ((index % columns) * w, (index // columns) * h))
    OUT.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT / f"{name}.png", optimize=True)
    mask.crop(box).save(OUT / f"{name}-mask.png", optimize=True)

    alpha = shadow.getchannel("A").point(lambda a: max(0, min(255, int((a - 14) * 1.7))))
    shadow.putalpha(alpha)
    sbox = alpha.getbbox()
    sbox = (sbox[0] // 2 * 2, sbox[1] // 2 * 2, -(-sbox[2] // 2) * 2, -(-sbox[3] // 2) * 2)
    black = Image.new("RGBA", shadow.size, (0, 0, 0, 255))
    black.putalpha(shadow.getchannel("A"))
    black.crop(sbox).save(OUT / f"{name}-shadow.png", optimize=True)

    # item icon: first frame and its mask, scaled into 64 px
    side = max(w, h)
    for suffix, image in (("", frames[0].crop(box)), ("-mask", mask.crop(box))):
        square = Image.new("RGBA", (side, side))
        square.paste(image, ((side - w) // 2, (side - h) // 2))
        icons = ROOT / "graphics" / "icons" / "rendered"
        icons.mkdir(parents=True, exist_ok=True)
        square.resize((64, 64), Image.LANCZOS).save(icons / f"{name}{suffix}.png")

    def shift(b):
        # offset of the crop centre from the entity origin, in tiles
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        return round((cx - width / 2) / PX_PER_TILE, 4), round((cy - height / 2) / PX_PER_TILE - spec["target_z"], 4)

    return {"width": w, "height": h, "shift": shift(box), "frames": FRAMES, "columns": columns,
            "shadow_width": sbox[2] - sbox[0], "shadow_height": sbox[3] - sbox[1], "shadow_shift": shift(sbox)}


def main():
    names = sys.argv[1:] or list(MACHINES)
    frames_dir = Path(os.environ.get("IMF_FRAMES", "/tmp/imf-frames"))
    frames_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["blender", "-b", "--factory-startup", "-P", __file__, "--", str(frames_dir), *names], check=True,
                   stdout=subprocess.DEVNULL)
    lines = ["-- Generated by tools/render_machines.py. Sizes and shifts of the rendered machine sprites.", "return", "{"]
    for name in MACHINES:
        info = pack(name, frames_dir) if name in names else None
        if info is None:
            continue
        lines.append(f'  ["{name}"] = {{width = {info["width"]}, height = {info["height"]}, '
                     f'shift = {{{info["shift"][0]}, {info["shift"][1]}}}, frame_count = {info["frames"]}, '
                     f'line_length = {info["columns"]}, shadow_width = {info["shadow_width"]}, '
                     f'shadow_height = {info["shadow_height"]}, '
                     f'shadow_shift = {{{info["shadow_shift"][0]}, {info["shadow_shift"][1]}}}}},')
        print(name, info)
    lines.append("}")
    (OUT / "manifest.lua").write_text("\n".join(lines) + "\n")


if __name__ == "__main__" and not bpy:
    main()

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

# machine -> view width/height in tiles, height of the camera target above ground, columns in the sheet,
# and the colour of its glowing parts (rendered as a separate sheet shown while the machine works)
MACHINES = {
    "crusher": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8},
    "smelter": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (1.0, 0.42, 0.08)},
    "infuser": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (1.0, 0.75, 0.3)},
    "washer": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8},
    "crystallizer": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (0.45, 0.95, 1.0)},
    "injector": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (0.75, 1.0, 0.25)},
    "dissolver": {"view": (8.0, 8.0), "target_z": 0.8, "columns": 8, "hot": (0.45, 1.0, 0.3)},
    # Mystical Agriculture
    "farm": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (0.7, 1.0, 0.35)},
    # Refined Storage: a small data centre
    "controller": {"view": (7.0, 7.0), "target_z": 0.7, "columns": 8},
    "interface": {"view": (2.5, 2.5), "target_z": 0.3, "columns": 1, "frames": 1},
    "disk-drive": {"view": (2.5, 2.5), "target_z": 0.3, "columns": 1, "frames": 1},
    # 1x1 and rotatable: four frames, one per facing, in the order an inserter's platform sheet uses
    "importer": {"view": (2.5, 2.5), "target_z": 0.2, "columns": 4, "frames": 4, "turntable": (180, 90, 0, -90)},
    "exporter": {"view": (2.5, 2.5), "target_z": 0.2, "columns": 4, "frames": 4, "turntable": (180, 90, 0, -90)},
}
MODELS = ROOT / "models"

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

    def worn(mat, scale=14.0, amount=0.3, grime=0.35):
        """Rough the surface up: blotchy colour, grime in the crevices, uneven shine and a little bump."""
        tree = mat.node_tree
        bsdf = tree.nodes["Principled BSDF"]
        base = tuple(bsdf.inputs["Base Color"].default_value)[:3]

        def noise(noise_scale, detail):
            node = tree.nodes.new("ShaderNodeTexNoise")
            node.inputs["Scale"].default_value = noise_scale
            node.inputs["Detail"].default_value = detail
            return node

        def remap(source, low, high):
            node = tree.nodes.new("ShaderNodeMapRange")
            node.inputs["To Min"].default_value = low
            node.inputs["To Max"].default_value = high
            tree.links.new(source, node.inputs["Value"])
            return node.outputs["Result"]

        def multiply(a, b):
            node = tree.nodes.new("ShaderNodeMath")
            node.operation = "MULTIPLY"
            tree.links.new(a, node.inputs[0])
            tree.links.new(b, node.inputs[1])
            return node.outputs["Value"]

        fine, blotch = noise(scale * 3, 8), noise(2.2, 5)
        occlusion = tree.nodes.new("ShaderNodeAmbientOcclusion")
        occlusion.inputs["Distance"].default_value = 0.35
        factor = multiply(remap(blotch.outputs["Fac"], 1 - grime * 1.3, 1.08), remap(fine.outputs["Fac"], 0.82, 1.1))
        factor = multiply(factor, remap(occlusion.outputs["AO"], 1 - grime * 1.6, 1.0))
        tint = tree.nodes.new("ShaderNodeVectorMath")
        tint.operation = "SCALE"
        tint.inputs[0].default_value = base
        tree.links.new(factor, tint.inputs["Scale"])
        tree.links.new(tint.outputs["Vector"], bsdf.inputs["Base Color"])

        rough = bsdf.inputs["Roughness"].default_value
        tree.links.new(remap(fine.outputs["Fac"], rough - amount / 3, min(1.0, rough + amount)), bsdf.inputs["Roughness"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        tree.links.new(noise(scale, 6).outputs["Fac"], bump.inputs["Height"])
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

    def torus(name, major, minor, location, mat, rotation=(0, 0, 0)):
        bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=location, rotation=rotation,
                                         major_segments=40, minor_segments=12)
        obj = bpy.context.active_object
        obj.name = name
        bpy.ops.object.shade_smooth()
        obj.data.materials.append(mat)
        return obj

    def sphere(name, radius, location, mat, scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=32, ring_count=16)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        bpy.ops.object.shade_smooth()
        obj.data.materials.append(mat)
        return obj

    def cone(name, radius, depth, location, mat, vertices=6, rotation=(0, 0, 0), top=0.0):
        bpy.ops.mesh.primitive_cone_add(radius1=radius, radius2=top, depth=depth, vertices=vertices, location=location,
                                        rotation=rotation)
        obj = bpy.context.active_object
        obj.name = name
        obj.data.materials.append(mat)
        return obj

    def parent(child, to):
        child.parent = to
        child.matrix_parent_inverse = to.matrix_world.inverted()

    def spin(obj, axis, turn):
        """Rotate by `turn` (fraction of a full turn) over the loop; pick 1/n for n-fold symmetric parts."""
        for frame in (1, FRAMES + 1):
            rotation = list(obj.rotation_euler)
            rotation[axis] += (frame - 1) / FRAMES * turn * 2 * math.pi
            obj.rotation_euler = rotation
            obj.keyframe_insert("rotation_euler", frame=frame)
            rotation[axis] -= (frame - 1) / FRAMES * turn * 2 * math.pi
            obj.rotation_euler = rotation

    def bob(obj, axis, amplitude):
        """Move back and forth once per loop."""
        start = obj.location[axis]
        for frame in range(1, FRAMES + 2):
            obj.location[axis] = start + amplitude * 0.5 * (1 - math.cos((frame - 1) / FRAMES * 2 * math.pi))
            obj.keyframe_insert("location", frame=frame)
        obj.location[axis] = start

    def fan(name, radius, location, m, blades=4):
        hub = cylinder(name, radius * 0.25, 0.1, location, m["steel"])
        for k in range(blades):
            angle = 2 * math.pi * k / blades
            blade = box("blade", (radius * 0.8, radius * 0.3, 0.03),
                        (location[0] + math.cos(angle) * radius * 0.55, location[1] + math.sin(angle) * radius * 0.55, location[2]),
                        m["tooth"], 0.01, rotation=(math.radians(18), 0, angle))
            parent(blade, hub)
        spin(hub, 2, 1 / blades)
        return hub

    def base_block(m, height, size=2.62, band=True):
        """Shared chassis: dark plinth, casing block, corner posts with accent caps, accent band, front panel."""
        half = size / 2
        top = 0.22 + height
        box("plinth", (size + 0.24, size + 0.24, 0.22), (0, 0, 0.11), m["dark"], 0.04)
        box("body", (size, size, height), (0, 0, 0.22 + height / 2), m["casing"], 0.07)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("post", (0.26, 0.26, height + 0.12), (sx * (half - 0.06), sy * (half - 0.06), 0.22 + height / 2 + 0.04), m["dark"], 0.04)
                box("post-cap", (0.3, 0.3, 0.07), (sx * (half - 0.06), sy * (half - 0.06), top + 0.13), m["accent"], 0.02)
        if band:
            box("band-front", (size + 0.04, 0.04, 0.12), (0, -half, 0.34), m["accent"], 0.01)
            box("band-left", (0.04, size + 0.04, 0.12), (-half, 0, 0.34), m["accent"], 0.01)
            box("band-right", (0.04, size + 0.04, 0.12), (half, 0, 0.34), m["accent"], 0.01)
        return top

    def front_panel(m, x, z, y=-1.32):
        box("panel", (0.8, 0.06, 0.3), (x, y, z), m["dark"], 0.02)
        box("screen", (0.42, 0.03, 0.16), (x - 0.12, y - 0.04, z + 0.01), m["glow"], 0.01)
        for k in range(3):
            box("button", (0.06, 0.04, 0.06), (x + 0.26, y - 0.04, z - 0.08 + k * 0.08), m["accent"], 0.01)

    # ---------------------------------------------------------------- crusher
    def build_crusher(m):
        """A squat block with an open hopper on top and two toothed rollers turning inside."""
        top = base_block(m, 0.6)
        front_panel(m, -0.62, 0.6)
        for k in range(4):
            box("vent", (0.7, 0.05, 0.03), (0.62, -1.32, 0.5 + k * 0.065), m["dark"], 0.008)
        box("chute", (0.62, 0.34, 0.18), (0.62, -1.4, 0.27), m["steel"], 0.03)
        box("chute-mouth", (0.5, 0.05, 0.1), (0.62, -1.575, 0.27), m["black"], 0.0)
        box("rim", (2.3, 2.3, 0.08), (0, 0, top + 0.03), m["dark"], 0.03)
        box("pit", (1.86, 1.86, 0.16), (0, 0, top + 0.02), m["black"], 0.0)
        for sy in (-1, 1):
            box("hopper-x", (2.2, 0.14, 0.34), (0, sy * 1.0, top + 0.2), m["casing"], 0.03, rotation=(sy * math.radians(-18), 0, 0))
        for sx in (-1, 1):
            box("hopper-y", (0.14, 2.2, 0.34), (sx * 1.0, 0, top + 0.2), m["casing"], 0.03, rotation=(0, sx * math.radians(18), 0))
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("hopper-corner", (0.2, 0.2, 0.4), (sx * 1.03, sy * 1.03, top + 0.22), m["accent"], 0.03)
        teeth, z = 8, top + 0.12
        for index, y in enumerate((-0.42, 0.42)):
            roller = cylinder("roller", 0.27, 1.74, (0, y, z), m["steel"], rotation=(0, math.radians(90), 0), bevel=0.02)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
            for ring in range(6):
                x = -0.72 + ring * 0.288
                for tooth in range(teeth):
                    angle = 2 * math.pi * (tooth + 0.5 * (ring % 2)) / teeth
                    t = box("tooth", (0.2, 0.12, 0.15), (x, y + math.cos(angle) * 0.31, z + math.sin(angle) * 0.31),
                            m["tooth"], 0.02, rotation=(angle - math.pi / 2, 0, 0))
                    parent(t, roller)
            for sx in (-1, 1):
                cylinder("bearing", 0.15, 0.12, (sx * 0.93, y, z), m["accent"], rotation=(0, math.radians(90), 0))
            spin(roller, 0, (1 if index == 0 else -1) / teeth)
        for sy in (-0.6, 0.6):
            cylinder("pipe", 0.08, 0.4, (1.38, sy, 0.6), m["steel"], rotation=(0, math.radians(90), 0))
        cylinder("pipe-v", 0.08, 1.3, (1.52, 0, 0.6), m["steel"], rotation=(math.radians(90), 0, 0))

    # ---------------------------------------------------------------- smelter
    def build_smelter(m):
        """A furnace: glowing mouth at the front, two crucibles of molten metal on top, a stack and a fan."""
        top = base_block(m, 0.7)
        box("mouth-frame", (1.3, 0.1, 0.5), (-0.45, -1.32, 0.56), m["dark"], 0.03)
        box("mouth", (1.1, 0.06, 0.36), (-0.45, -1.36, 0.56), m["black"], 0.0)
        for k in range(6):
            box("bar", (0.07, 0.05, 0.34), (-0.9 + k * 0.18, -1.39, 0.56), m["hot"], 0.01)
        front_panel(m, 0.78, 0.66)
        box("deck", (2.3, 2.3, 0.06), (0, 0, top + 0.02), m["dark"], 0.02)
        for x in (-0.58, 0.58):
            cylinder("crucible", 0.46, 0.3, (x, 0.35, top + 0.18), m["steel"], bevel=0.03)
            cylinder("melt", 0.37, 0.04, (x, 0.35, top + 0.325), m["hot"])
            torus("crucible-ring", 0.47, 0.05, (x, 0.35, top + 0.1), m["accent"])
        cylinder("stack", 0.2, 0.75, (0.9, -0.75, top + 0.38), m["dark"], bevel=0.02)
        torus("stack-ring", 0.21, 0.04, (0.9, -0.75, top + 0.7), m["accent"])
        cylinder("fan-housing", 0.42, 0.12, (-0.55, -0.72, top + 0.08), m["dark"], bevel=0.02)
        cylinder("fan-well", 0.36, 0.02, (-0.55, -0.72, top + 0.145), m["black"])
        fan("fan", 0.34, (-0.55, -0.72, top + 0.17), m)
        cylinder("feed", 0.08, 1.1, (0, 0.35, top + 0.3), m["steel"], rotation=(0, math.radians(90), 0))

    # ---------------------------------------------------------------- infuser
    def build_infuser(m):
        """A chamber between two hoppers with a press that pumps up and down."""
        top = base_block(m, 0.5)
        front_panel(m, 0, 0.5)
        cylinder("chamber-base", 0.68, 0.12, (0, 0, top + 0.06), m["dark"], bevel=0.02)
        cylinder("chamber", 0.56, 0.5, (0, 0, top + 0.36), m["glass"])
        cylinder("chamber-core", 0.3, 0.44, (0, 0, top + 0.36), m["hot"])
        torus("chamber-ring", 0.58, 0.05, (0, 0, top + 0.14), m["accent"])
        torus("chamber-ring", 0.58, 0.05, (0, 0, top + 0.58), m["accent"])
        for sx in (-1, 1):
            box("hopper", (0.5, 1.5, 0.36), (sx * 0.98, 0, top + 0.18), m["casing"], 0.04)
            box("hopper-lid", (0.4, 1.3, 0.05), (sx * 0.98, 0, top + 0.38), m["accent"], 0.02)
            cylinder("feed", 0.09, 0.4, (sx * 0.66, 0, top + 0.22), m["steel"], rotation=(0, math.radians(90), 0))
        for sy in (-1, 1):
            box("gantry-post", (0.16, 0.16, 0.86), (0, sy * 0.86, top + 0.43), m["dark"], 0.03)
        box("gantry-beam", (0.26, 1.9, 0.14), (0, 0, top + 0.9), m["dark"], 0.03)
        press = cylinder("press", 0.2, 0.3, (0, 0, top + 0.86), m["steel"], bevel=0.02)
        head = cylinder("press-head", 0.34, 0.08, (0, 0, top + 0.72), m["accent"], bevel=0.02)
        parent(head, press)
        bob(press, 2, -0.1)

    # ---------------------------------------------------------------- washer
    def build_washer(m):
        """An open tub of water with paddles turning in it."""
        top = base_block(m, 0.62)
        front_panel(m, -0.62, 0.58)
        box("rim", (2.4, 2.4, 0.1), (0, 0, top + 0.03), m["dark"], 0.03)
        box("water", (2.0, 2.0, 0.06), (0, 0, top + 0.07), m["water"], 0.0)
        for sy in (-1, 1):
            box("wall-x", (2.3, 0.14, 0.2), (0, sy * 1.08, top + 0.12), m["casing"], 0.03)
        for sx in (-1, 1):
            box("wall-y", (0.14, 2.3, 0.2), (sx * 1.08, 0, top + 0.12), m["casing"], 0.03)
        shaft = cylinder("shaft", 0.1, 0.5, (0, 0, top + 0.28), m["steel"])
        for k in range(4):
            angle = math.pi / 2 * k
            paddle = box("paddle", (0.8, 0.08, 0.22), (math.cos(angle) * 0.48, math.sin(angle) * 0.48, top + 0.16),
                         m["tooth"], 0.02, rotation=(0, 0, angle))
            parent(paddle, shaft)
        spin(shaft, 2, 1 / 4)
        box("bridge", (2.5, 0.3, 0.1), (0, 0, top + 0.56), m["dark"], 0.03)
        box("motor", (0.5, 0.5, 0.22), (0, 0, top + 0.7), m["casing"], 0.04)
        box("motor-cap", (0.4, 0.4, 0.05), (0, 0, top + 0.83), m["accent"], 0.02)
        for sx in (-1, 1):
            box("bridge-leg", (0.16, 0.3, 0.5), (sx * 1.17, 0, top + 0.3), m["dark"], 0.03)
        box("spout", (0.5, 0.3, 0.16), (0.62, -1.38, 0.3), m["steel"], 0.03)
        cylinder("inlet", 0.1, 0.5, (0.7, 1.0, top + 0.3), m["steel"], rotation=(math.radians(60), 0, 0))

    # ---------------------------------------------------------------- crystallizer
    def build_crystallizer(m):
        """A tray of growing crystals under a turning emitter ring."""
        top = base_block(m, 0.5)
        front_panel(m, 0.62, 0.5)
        box("tray-rim", (2.2, 2.2, 0.12), (0, 0, top + 0.05), m["dark"], 0.03)
        box("tray", (1.9, 1.9, 0.04), (0, 0, top + 0.1), m["black"], 0.0)
        import random
        rng = random.Random(7)
        for k in range(11):
            angle, radius = rng.uniform(0, 6.28), rng.uniform(0.05, 0.7)
            height = rng.uniform(0.25, 0.62) * (1.2 - radius * 0.6)
            cone("crystal", rng.uniform(0.1, 0.17), height, (math.cos(angle) * radius, math.sin(angle) * radius, top + 0.1 + height / 2),
                 m["hot"], vertices=6, rotation=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 1)))
        for k in range(3):
            angle = 2 * math.pi * k / 3 + 0.5
            box("ring-post", (0.14, 0.14, 0.8), (math.cos(angle) * 1.02, math.sin(angle) * 1.02, top + 0.4), m["dark"], 0.03)
        ring = torus("ring", 0.98, 0.06, (0, 0, top + 0.82), m["steel"])
        for k in range(4):
            angle = math.pi / 2 * k
            nub = box("emitter", (0.2, 0.2, 0.16), (math.cos(angle) * 0.98, math.sin(angle) * 0.98, top + 0.8), m["accent"], 0.03,
                      rotation=(0, 0, angle))
            parent(nub, ring)
        spin(ring, 2, 1 / 4)

    # ---------------------------------------------------------------- injection chamber
    def build_injector(m):
        """A pressure capsule fed by gas canisters, with a valve wheel on the front."""
        top = base_block(m, 0.5)
        front_panel(m, -0.7, 0.5)
        for sx in (-1, 1):
            box("cradle", (0.2, 1.1, 0.3), (sx * 0.6, -0.15, top + 0.15), m["dark"], 0.03)
        capsule = cylinder("capsule", 0.52, 1.5, (0, -0.15, top + 0.62), m["casing"], rotation=(0, math.radians(90), 0))
        for sx in (-1, 1):
            sphere("capsule-end", 0.52, (sx * 0.75, -0.15, top + 0.62), m["casing"], scale=(0.6, 1, 1))
            torus("capsule-ring", 0.54, 0.05, (sx * 0.5, -0.15, top + 0.62), m["accent"], rotation=(0, math.radians(90), 0))
        cylinder("window", 0.2, 0.06, (0, -0.68, top + 0.62), m["hot"], rotation=(math.radians(90), 0, 0))
        torus("window-ring", 0.21, 0.04, (0, -0.68, top + 0.62), m["dark"], rotation=(math.radians(90), 0, 0))
        for k in range(3):
            x = -0.7 + k * 0.7
            cylinder("canister", 0.24, 0.8, (x, 0.85, top + 0.4), m["steel"], bevel=0.03)
            sphere("canister-top", 0.24, (x, 0.85, top + 0.8), m["steel"], scale=(1, 1, 0.5))
            torus("canister-ring", 0.25, 0.035, (x, 0.85, top + 0.62), m["accent"])
            cylinder("canister-pipe", 0.05, 0.6, (x, 0.5, top + 0.9), m["steel"], rotation=(math.radians(70), 0, 0))
        wheel = torus("valve", 0.24, 0.04, (0.75, -1.4, 0.55), m["accent"], rotation=(math.radians(90), 0, 0))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        for k in range(2):
            spoke = box("spoke", (0.46, 0.04, 0.05), (0.75, -1.4, 0.55), m["steel"], 0.01, rotation=(0, math.pi / 2 * k, 0))
            parent(spoke, wheel)
        spin(wheel, 1, 1 / 4)
        cylinder("valve-stem", 0.05, 0.16, (0.75, -1.34, 0.55), m["steel"], rotation=(math.radians(90), 0, 0))

    # ---------------------------------------------------------------- dissolution chamber (5x5)
    def build_dissolver(m):
        """A big vat of acid with four feed tanks and a mixer on top."""
        top = base_block(m, 0.5, size=4.62)
        front_panel(m, -1.5, 0.5, y=-2.32)
        cylinder("vat", 1.55, 1.1, (0, 0, top + 0.55), m["casing"], vertices=48)
        sphere("vat-dome", 1.55, (0, 0, top + 1.1), m["casing"], scale=(1, 1, 0.3))
        for z in (0.12, 0.6, 1.05):
            torus("vat-ring", 1.57, 0.06, (0, 0, top + z), m["accent"])
        cylinder("porthole", 0.42, 0.1, (0, -1.52, top + 0.55), m["hot"], rotation=(math.radians(90), 0, 0))
        torus("porthole-ring", 0.44, 0.07, (0, -1.56, top + 0.55), m["dark"], rotation=(math.radians(90), 0, 0))
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = sx * 1.75, sy * 1.75
                cylinder("tank", 0.42, 1.0, (x, y, top + 0.5), m["steel"], bevel=0.03)
                sphere("tank-top", 0.42, (x, y, top + 1.0), m["steel"], scale=(1, 1, 0.45))
                torus("tank-ring", 0.43, 0.045, (x, y, top + 0.75), m["accent"])
                cylinder("tank-pipe", 0.09, 1.0, (x * 0.72, y * 0.72, top + 0.95), m["steel"],
                         rotation=(math.radians(90), 0, math.atan2(y, x) + math.pi / 2))
        cylinder("mixer-mount", 0.5, 0.16, (0, 0, top + 1.6), m["dark"], bevel=0.03)
        cylinder("mixer-well", 0.42, 0.02, (0, 0, top + 1.69), m["black"])
        fan("mixer", 0.4, (0, 0, top + 1.72), m)
        box("motor", (0.5, 0.36, 0.3), (0.72, 0, top + 1.5), m["casing"], 0.04)
        box("motor-cap", (0.4, 0.26, 0.05), (0.72, 0, top + 1.67), m["accent"], 0.02)

    # ---------------------------------------------------------------- essence farm
    def build_farm(m):
        """A raised wooden planter of glowing crops with a turning sprinkler and a water barrel."""
        box("planter", (2.74, 2.74, 0.46), (0, 0, 0.23), m["wood"], 0.03)
        for k in range(-4, 5):
            box("plank-gap", (0.02, 0.03, 0.4), (k * 0.3, -1.375, 0.23), m["black"], 0.0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("post", (0.2, 0.2, 0.62), (sx * 1.3, sy * 1.3, 0.31), m["dark"], 0.03)
                box("post-cap", (0.24, 0.24, 0.06), (sx * 1.3, sy * 1.3, 0.65), m["accent"], 0.02)
        box("soil", (2.44, 2.44, 0.06), (0, 0, 0.47), m["soil"], 0.0)
        for row in range(4):
            y = -0.9 + row * 0.6
            box("furrow", (2.3, 0.3, 0.05), (0, y, 0.5), m["soil"], 0.02)
            for col in range(5):
                x = -0.96 + col * 0.48
                if abs(x) < 0.2 and abs(y) < 0.4:
                    continue
                height = 0.26 + 0.07 * ((row * 5 + col * 3) % 4)
                cylinder("stem", 0.025, height, (x, y, 0.52 + height / 2), m["leaf"], vertices=8)
                for side in (-1, 1):
                    sphere("leaf", 0.12, (x + side * 0.1, y, 0.52 + height * 0.55), m["leaf"], scale=(1, 0.45, 0.25))
                sphere("bud", 0.075, (x, y, 0.54 + height), m["hot"])
        cylinder("sprinkler-post", 0.06, 0.8, (0, 0, 0.9), m["steel"])
        arm = cylinder("sprinkler-arm", 0.035, 1.9, (0, 0, 1.3), m["steel"], rotation=(0, math.radians(90), 0))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        for sx in (-1, 1):
            parent(box("nozzle", (0.1, 0.1, 0.1), (sx * 0.92, 0, 1.27), m["accent"], 0.02), arm)
        spin(arm, 2, 1 / 2)
        cylinder("barrel", 0.3, 0.6, (-0.95, 1.0, 0.82), m["wood"], bevel=0.03)
        for z in (0.66, 0.98):
            torus("barrel-hoop", 0.305, 0.025, (-0.95, 1.0, z), m["accent"])
        cylinder("barrel-pipe", 0.04, 0.9, (-0.5, 0.55, 0.9), m["steel"], rotation=(math.radians(90), 0, math.radians(-45)))
        box("panel", (0.6, 0.05, 0.24), (0.8, -1.39, 0.25), m["dark"], 0.02)
        box("screen", (0.34, 0.03, 0.13), (0.72, -1.42, 0.26), m["glow"], 0.01)

    # ---------------------------------------------------------------- storage controller (4x4)
    def build_controller(m):
        """A small data centre: four server racks around a core, with status lights and cooling fans."""
        top = base_block(m, 0.3, size=3.62)
        for sx in (-1, 1):
            for sy in (-1, 1):
                height = 1.25 if sy > 0 else 0.9
                x, y = sx * 0.95, sy * 0.95
                box("rack", (1.25, 1.25, height), (x, y, top + height / 2), m["dark"], 0.04)
                box("rack-top", (1.05, 1.05, 0.04), (x, y, top + height + 0.01), m["steel"], 0.01)
                units = int(height / 0.14) - 1
                for k in range(units):
                    z = top + 0.14 + k * 0.14
                    box("unit", (1.05, 0.03, 0.09), (x, y - 0.63, z), m["black"], 0.005)
                    for led in range(3):
                        box("led", (0.05, 0.03, 0.035), (x - 0.4 + led * 0.11, y - 0.645, z), m["accent"], 0.0)
                    box("handle", (0.3, 0.03, 0.02), (x + 0.25, y - 0.645, z), m["steel"], 0.0)
                box("rack-strip", (0.05, 1.27, 0.05), (x + sx * 0.6, y, top + height - 0.1), m["accent"], 0.01)
                if sy > 0:
                    cylinder("fan-well", 0.38, 0.03, (x, y, top + height + 0.03), m["black"])
                    fan("fan", 0.36, (x, y, top + height + 0.07), m)
                    torus("fan-ring", 0.4, 0.04, (x, y, top + height + 0.05), m["accent"])
                else:
                    for k in range(5):
                        box("grille", (0.8, 0.05, 0.03), (x, y - 0.3 + k * 0.15, top + height + 0.03), m["black"], 0.0)
        cylinder("core", 0.24, 1.5, (0, 0, top + 0.75), m["glass"])
        for z in (0.2, 0.6, 1.0, 1.4):
            torus("core-ring", 0.26, 0.04, (0, 0, top + z), m["accent"])
        sphere("core-cap", 0.2, (0, 0, top + 1.55), m["accent"])
        for sx in (-1, 1):
            box("cable-tray", (0.2, 2.6, 0.06), (sx * 0.2, 0, top + 0.05), m["steel"], 0.01)
        box("cable-tray", (2.6, 0.2, 0.06), (0, 0, top + 0.06), m["steel"], 0.01)

    # ---------------------------------------------------------------- storage interface (1x1)
    def build_interface(m):
        """A terminal: a pedestal with a tilted screen."""
        box("base", (0.8, 0.8, 0.14), (0, 0, 0.07), m["dark"], 0.03)
        box("pedestal", (0.5, 0.4, 0.4), (0, 0.1, 0.33), m["casing"], 0.04)
        box("console", (0.74, 0.5, 0.1), (0, -0.05, 0.6), m["dark"], 0.02, rotation=(math.radians(35), 0, 0))
        box("screen", (0.6, 0.38, 0.03), (0, -0.09, 0.66), m["accent"], 0.01, rotation=(math.radians(35), 0, 0))
        box("keys", (0.5, 0.12, 0.03), (0, -0.33, 0.44), m["steel"], 0.01, rotation=(math.radians(35), 0, 0))
        for sx in (-1, 1):
            box("side-light", (0.04, 0.3, 0.2), (sx * 0.27, 0.1, 0.33), m["accent"], 0.01)

    # ---------------------------------------------------------------- disk drive (1x1)
    def build_disk_drive(m):
        """A rack cabinet with four disk bays, each with a status light."""
        box("base", (0.84, 0.8, 0.1), (0, 0, 0.05), m["dark"], 0.02)
        box("cabinet", (0.78, 0.72, 0.84), (0, 0, 0.5), m["casing"], 0.04)
        for k in range(4):
            z = 0.2 + k * 0.19
            box("bay", (0.6, 0.03, 0.13), (-0.04, -0.365, z), m["black"], 0.005)
            box("bay-handle", (0.2, 0.03, 0.03), (-0.14, -0.38, z), m["steel"], 0.0)
            box("bay-led", (0.06, 0.03, 0.06), (0.32, -0.375, z), m["accent"], 0.0)
        box("top-strip", (0.7, 0.06, 0.03), (0, -0.28, 0.93), m["accent"], 0.01)
        for k in range(4):
            box("vent", (0.5, 0.05, 0.02), (0, -0.1 + k * 0.11, 0.925), m["black"], 0.0)

    # ---------------------------------------------------------------- importer / exporter (1x1, four facings)
    def build_port(m, outward):
        """A low block with a nozzle on the side it faces (+Y here); chevrons show which way items move."""
        box("block", (0.8, 0.8, 0.28), (0, -0.04, 0.14), m["casing"], 0.05)
        box("plate", (0.6, 0.6, 0.03), (0, -0.04, 0.285), m["black"], 0.01)
        box("nozzle", (0.34, 0.26, 0.2), (0, 0.42, 0.14), m["steel"], 0.03)
        box("flange", (0.42, 0.06, 0.26), (0, 0.5, 0.14), m["accent"], 0.02)
        for k in range(2):
            y = -0.2 + k * 0.24
            for sx in (-1, 1):
                angle = math.radians(45) * sx * (-1 if outward else 1)
                box("chevron", (0.26, 0.07, 0.04), (sx * 0.085, y + 0.04, 0.31), m["accent"], 0.01, rotation=(0, 0, angle))

    BUILDERS = {"farm": build_farm, "controller": build_controller, "interface": build_interface,
                "disk-drive": build_disk_drive, "importer": lambda m: build_port(m, False),
                "exporter": lambda m: build_port(m, True),
                "crusher": build_crusher, "smelter": build_smelter, "infuser": build_infuser, "washer": build_washer,
                "crystallizer": build_crystallizer, "injector": build_injector, "dissolver": build_dissolver}

    # ---------------------------------------------------------------- scene
    def setup_scene(spec):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        # Use a GPU when this Blender build can see one; otherwise Cycles stays on the CPU.
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for device_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                prefs.compute_device_type = device_type
                prefs.refresh_devices()
            except Exception:
                continue
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if gpus:
                for device in gpus:
                    device.use = True
                scene.cycles.device = "GPU"
                break
        scene.cycles.samples = 48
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
        global FRAMES
        FRAMES = spec.get("frames", 16)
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
        hot = spec.get("hot")
        m = {
            "casing": worn(material("casing", (0.56, 0.58, 0.61), 0.35, 0.55)),
            "dark": worn(material("dark", (0.13, 0.14, 0.16), 0.6, 0.6)),
            "steel": worn(material("steel", (0.36, 0.37, 0.39), 0.9, 0.42), 30),
            "tooth": worn(material("tooth", (0.55, 0.54, 0.5), 0.95, 0.38), 40, grime=0.25),
            "black": material("black", (0.015, 0.015, 0.02), 0.0, 0.9),
            "glass": material("glass", (0.05, 0.08, 0.09), 0.0, 0.08),
            "water": material("water", (0.05, 0.22, 0.42), 0.0, 0.06),
            "glow": material("glow", (0.02, 0.05, 0.06), 0.0, 0.3, emission=(0.25, 0.9, 1.0), strength=1.6),
            "accent": worn(material("accent", (0.5, 0.5, 0.5), 0.2, 0.5), grime=0.25),
            # cold in the body render; the glow sheet adds the light while the machine works
            "wood": worn(material("wood", (0.33, 0.2, 0.1), 0.0, 0.75), 20, grime=0.45),
            "soil": worn(material("soil", (0.09, 0.055, 0.035), 0.0, 0.95), 50, grime=0.5),
            "leaf": worn(material("leaf", (0.1, 0.32, 0.07), 0.0, 0.6), 40, grime=0.2),
            "hot": material("hot", tuple(0.16 + 0.2 * c for c in hot) if hot else (0.2, 0.2, 0.2), 0.2, 0.4),
        }
        BUILDERS[name](m)
        machine_objects = [o for o in scene.objects if o.type == "MESH"]

        # Keep the model itself, so it can be opened and edited in Blender later.
        MODELS.mkdir(exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(MODELS / f"{name}.blend"), copy=True)

        turntable = spec.get("turntable")
        root = None
        if turntable:
            root = bpy.data.objects.new("turntable", None)
            scene.collection.objects.link(root)
            for obj in machine_objects:
                if obj.parent is None:
                    obj.parent = root

        def render_frames(kind):
            """One still per facing for turntable models; otherwise the animation (or frame 1 for masks)."""
            if turntable:
                for index, degrees in enumerate(turntable):
                    root.rotation_euler = (0, 0, math.radians(degrees))
                    scene.render.filepath = os.path.join(frames_dir, f"{name}-{kind}-{index + 1:04d}.png")
                    bpy.ops.render.render(write_still=True)
                root.rotation_euler = (0, 0, 0)
            elif kind == "body":
                scene.render.filepath = os.path.join(frames_dir, f"{name}-body-")
                bpy.ops.render.render(animation=True)
            else:
                scene.frame_set(1)
                scene.render.filepath = os.path.join(frames_dir, f"{name}-{kind}-0001.png")
                bpy.ops.render.render(write_still=True)

        # 1. body
        render_frames("body")

        holdout = bpy.data.materials.new("holdout")
        holdout.use_nodes = True
        tree = holdout.node_tree
        tree.nodes.clear()
        out = tree.nodes.new("ShaderNodeOutputMaterial")
        tree.links.new(tree.nodes.new("ShaderNodeHoldout").outputs[0], out.inputs["Surface"])
        original = {(obj.name, index): slot.material.name for obj in machine_objects for index, slot in enumerate(obj.material_slots)}

        def only(kept_name, replacement):
            for obj in machine_objects:
                for index, slot in enumerate(obj.material_slots):
                    slot.material = replacement if original[(obj.name, index)] == kept_name else holdout

        # 2. accent mask: accent parts lit in white, everything else a holdout (still occludes)
        only("accent", worn(material("accent-white", (0.9, 0.9, 0.9), 0.1, 0.5), grime=0.25))
        render_frames("mask")

        # 3. glow: only the hot parts, emitting, with the lights off
        if hot:
            only("hot", material("hot-lit", (0, 0, 0), 0.0, 0.5, emission=hot, strength=1.0))
            sun = bpy.data.objects["sun"]
            energy, ambient = sun.data.energy, scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value
            sun.data.energy = 0
            scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0
            scene.render.filepath = os.path.join(frames_dir, f"{name}-glow.png")
            bpy.ops.render.render(write_still=True)
            sun.data.energy = energy
            scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = ambient

        # 4. shadow: only what the machine casts onto the ground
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

    count = spec.get("frames", FRAMES)
    frames = [load(frames_dir / f"{name}-body-{index:04d}.png") for index in range(1, count + 1)]
    masks = [load(path) for path in sorted(frames_dir.glob(f"{name}-mask-*.png"))]
    mask = masks[0]
    shadow = load(frames_dir / f"{name}-shadow.png")

    # crop every sheet to the same box so one shift serves all layers
    box = None
    for image in frames + masks:
        b = image.getbbox()
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    box = (box[0] // 2 * 2, box[1] // 2 * 2, -(-box[2] // 2) * 2, -(-box[3] // 2) * 2)
    w, h = box[2] - box[0], box[3] - box[1]
    columns = spec["columns"]
    sheet = Image.new("RGBA", (w * columns, h * (count // columns)))
    for index, frame in enumerate(frames):
        sheet.paste(frame.crop(box), ((index % columns) * w, (index // columns) * h))
    OUT.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT / f"{name}.png", optimize=True)
    mask_sheet = Image.new("RGBA", (w * len(masks), h))
    for index, image in enumerate(masks):
        mask_sheet.paste(image.crop(box), (index * w, 0))
    mask_sheet.save(OUT / f"{name}-mask.png", optimize=True)
    has_glow = "hot" in spec
    if has_glow:
        glow = load(frames_dir / f"{name}-glow.png").crop(box)
        from PIL import ImageFilter
        halo = glow.filter(ImageFilter.GaussianBlur(5))
        Image.alpha_composite(halo, glow).save(OUT / f"{name}-glow.png", optimize=True)

    alpha = shadow.getchannel("A").point(lambda a: max(0, min(255, int((a - 14) * 1.7))))
    shadow.putalpha(alpha)
    sbox = alpha.getbbox()
    sbox = (sbox[0] // 2 * 2, sbox[1] // 2 * 2, -(-sbox[2] // 2) * 2, -(-sbox[3] // 2) * 2)
    black = Image.new("RGBA", shadow.size, (0, 0, 0, 255))
    black.putalpha(shadow.getchannel("A"))
    black.crop(sbox).save(OUT / f"{name}-shadow.png", optimize=True)

    # item icon: first frame and its mask, scaled into 64 px
    side = max(w, h)
    front = 2 if spec.get("turntable") else 0
    for suffix, image in (("", frames[front].crop(box)), ("-mask", masks[min(front, len(masks) - 1)].crop(box))):
        square = Image.new("RGBA", (side, side))
        square.paste(image, ((side - w) // 2, (side - h) // 2))
        icons = ROOT / "graphics" / "icons" / "rendered"
        icons.mkdir(parents=True, exist_ok=True)
        square.resize((64, 64), Image.LANCZOS).save(icons / f"{name}{suffix}.png")

    def shift(b):
        # offset of the crop centre from the entity origin, in tiles
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        return round((cx - width / 2) / PX_PER_TILE, 4), round((cy - height / 2) / PX_PER_TILE - spec["target_z"], 4)

    return {"glow": has_glow, "width": w, "height": h, "shift": shift(box), "frames": count, "columns": columns,
            "shadow_width": sbox[2] - sbox[0], "shadow_height": sbox[3] - sbox[1], "shadow_shift": shift(sbox)}


def main():
    names = sys.argv[1:] or list(MACHINES)
    frames_dir = Path(os.environ.get("IMF_FRAMES", "/tmp/imf-frames"))
    frames_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["blender", "-b", "--factory-startup", "-P", __file__, "--", str(frames_dir), *names], check=True,
                   stdout=open(frames_dir / "blender.log", "w"))
    lines = ["-- Generated by tools/render_machines.py. Sizes and shifts of the rendered machine sprites.", "return", "{"]
    for name in MACHINES:
        if not (frames_dir / f"{name}-mask-0001.png").exists():
            continue
        info = pack(name, frames_dir)
        lines.append(f'  ["{name}"] = {{width = {info["width"]}, height = {info["height"]}, '
                     f'shift = {{{info["shift"][0]}, {info["shift"][1]}}}, frame_count = {info["frames"]}, '
                     f'line_length = {info["columns"]}, shadow_width = {info["shadow_width"]}, '
                     f'shadow_height = {info["shadow_height"]}, '
                     f'shadow_shift = {{{info["shadow_shift"][0]}, {info["shadow_shift"][1]}}}, '
                     f'glow = {"true" if info["glow"] else "false"}}},')
        print(name, info)
    lines.append("}")
    (OUT / "manifest.lua").write_text("\n".join(lines) + "\n")


if __name__ == "__main__" and not bpy:
    main()

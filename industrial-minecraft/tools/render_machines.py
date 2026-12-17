#!/usr/bin/env python3
"""Machine sprites rendered from procedural 3D models in Blender.

Run from the mod root:
  python3 tools/render_machines.py [machine ...]            render and pack (all machines by default)
  python3 tools/render_machines.py --preview [machine ...]  one quick frame each, as a contact sheet

Outside Blender this script launches `blender` on itself to render frames, then packs them into
sprite sheets under graphics/entity/rendered/:
  <machine>.png         animated body sheet
  <machine>-mask.png    the accent-coloured parts only, lit in white, to be tinted per tier in Lua
  <machine>-glow.png    light from the lit parts (molten metal, screens, lamps, status lights) and what
                        it throws on the rest of the machine; drawn over the body while the machine works
  <machine>-shadow.png  ground shadow
Scale: 64 px per tile (use scale = 0.5 in Lua). The camera matches Factorio's: orthographic, pitched
45 degrees, with the image stretched vertically by sqrt(2) so ground tiles come out square.

Each model is one build_<machine> function made from the shared primitives (box, cylinder, rod, pipe,
torus ...) and the detail kit (bolts, plates, motor, gauge, louvres, tank, wheel, gear, fan ...).
Material names matter: "accent" parts go to the mask sheet and must not move; "hot", "screen", "lamp"
and "led1".."led3" parts are dull in the body and lit in the glow sheet.
"""
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Machines with a "mod" key belong to another mod in this repository and are written into its folder.
REPO = ROOT.parent
PX_PER_TILE = 64
SUPERSAMPLE = 2
DEFAULT_FRAMES = 32
BODY_SAMPLES = 32   # Cycles samples per pixel; frames are denoised and rendered at twice the final size
GLOW_SAMPLES = 16
FRAMES = DEFAULT_FRAMES

# machine -> view width/height in tiles, height of the camera target above ground, columns in the sheet,
# the colour of its hot parts and status lights, and whether the glow sheet needs every frame ("anim")
MACHINES = {
    "crusher": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8},
    "smelter": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (1.0, 0.42, 0.08), "glow": "anim"},
    "infuser": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (1.0, 0.75, 0.3), "glow": "anim"},
    "washer": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8},
    "crystallizer": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (0.45, 0.95, 1.0), "glow": "anim"},
    "injector": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (0.75, 1.0, 0.25), "glow": "anim"},
    "dissolver": {"tiles": 5, "view": (8.0, 8.0), "target_z": 0.8, "columns": 8, "hot": (0.45, 1.0, 0.3), "glow": "anim"},
    # Mystical Agriculture
    "farm": {"view": (5.0, 5.0), "target_z": 0.5, "columns": 8, "hot": (0.7, 1.0, 0.35), "glow": "anim"},
    # Refined Storage (the refined-storage-factorio mod): a small data centre
    "controller": {"mod": "refined-storage-factorio", "tiles": 4, "view": (7.0, 7.0), "target_z": 0.7, "columns": 8, "hot": (0.3, 0.8, 1.0), "led": (0.3, 0.85, 1.0),
                   "glow": "anim"},
    "interface": {"mod": "refined-storage-factorio", "tiles": 1, "view": (2.5, 2.5), "target_z": 0.3, "columns": 1, "frames": 1, "led": (0.3, 0.85, 1.0)},
    "disk-drive": {"mod": "refined-storage-factorio", "tiles": 1, "view": (2.5, 2.5), "target_z": 0.3, "columns": 1, "frames": 1, "led": (0.3, 0.85, 1.0)},
    "request-monitor": {"mod": "refined-storage-factorio", "tiles": 1, "view": (2.5, 2.5), "target_z": 0.45, "columns": 1, "frames": 1, "led": (1.0, 0.3, 0.22)},
    # 1x1 and rotatable: four frames, one per facing, in the order an inserter's platform sheet uses
    "importer": {"mod": "refined-storage-factorio", "tiles": 1, "view": (2.5, 2.5), "target_z": 0.2, "columns": 4, "frames": 4, "turntable": (180, 90, 0, -90)},
    "exporter": {"mod": "refined-storage-factorio", "tiles": 1, "view": (2.5, 2.5), "target_z": 0.2, "columns": 4, "frames": 4, "turntable": (180, 90, 0, -90)},
    # Powah: the orb stands taller than its footprint ("rise"); the rod is one still, its crystal tinted per tier.
    # "clean_accent": the accent parts are polished crystal and glowing trim, not weathered paint.
    "energizing-orb": {"view": (5.0, 5.5), "target_z": 1.0, "columns": 8, "hot": (0.78, 0.6, 1.0), "glow": "anim",
                       "rise": 0.95, "clean_accent": True},
    "energizing-rod": {"tiles": 1, "view": (2.0, 2.5), "target_z": 0.75, "columns": 1, "frames": 1, "rise": 1.2,
                       "clean_accent": True},
}
MODELS = ROOT / "models"


def mod_root(name):
    """The folder of the mod a machine's sprites go into."""
    mod = MACHINES[name].get("mod")
    return REPO / mod if mod else ROOT


def out_dir(name):
    return mod_root(name) / "graphics" / "entity" / "rendered"

try:
    import bpy
except ImportError:
    bpy = None


# ======================================================================================
# Inside Blender
# ======================================================================================
if bpy:
    import random

    import bmesh
    from mathutils import Matrix, Vector

    UP = Vector((0, 0, 1))
    rad = math.radians

    # ---------------------------------------------------------------- materials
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

    def n_coords(tree):
        return tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def n_noise(tree, coords, scale, detail, stretch=None):
        node = tree.nodes.new("ShaderNodeTexNoise")
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        source = coords
        if stretch:
            mapping = tree.nodes.new("ShaderNodeMapping")
            mapping.inputs["Scale"].default_value = stretch
            tree.links.new(coords, mapping.inputs["Vector"])
            source = mapping.outputs["Vector"]
        tree.links.new(source, node.inputs["Vector"])
        return node.outputs[0]

    def n_remap(tree, source, low, high, from_min=0.25, from_max=0.75):
        node = tree.nodes.new("ShaderNodeMapRange")
        node.inputs["From Min"].default_value = from_min
        node.inputs["From Max"].default_value = from_max
        node.inputs["To Min"].default_value = low
        node.inputs["To Max"].default_value = high
        tree.links.new(source, node.inputs["Value"])
        return node.outputs[0]

    def n_math(tree, operation, a, b, clamp=False):
        node = tree.nodes.new("ShaderNodeMath")
        node.operation = operation
        node.use_clamp = clamp
        for socket, value in zip(node.inputs, (a, b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                tree.links.new(value, socket)
        return node.outputs[0]

    def n_mix(tree, factor, a, b):
        node = tree.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        for socket, value in ((node.inputs[0], factor), (node.inputs[6], a), (node.inputs[7], b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            elif isinstance(value, tuple):
                socket.default_value = (*value[:3], 1)
            else:
                tree.links.new(value, socket)
        return node.outputs[2]

    def n_drift(tree, coords, radius=0.3):
        """Texture coordinates that travel round a small circle once per loop, so patterns move and repeat."""
        mapping = tree.nodes.new("ShaderNodeMapping")
        tree.links.new(coords, mapping.inputs["Vector"])
        for frame in range(1, FRAMES + 2):
            turn = 2 * math.pi * (frame - 1) / FRAMES
            mapping.inputs["Location"].default_value = (radius * math.cos(turn), radius * math.sin(turn), 0)
            mapping.inputs["Location"].keyframe_insert("default_value", frame=frame)
        return mapping.outputs["Vector"]

    def worn(mat, scale=14.0, amount=0.3, grime=0.4, rust=0.35, chips=0.6, chip_color=(0.6, 0.58, 0.55)):
        """Weather a surface: blotches, streaks, dirt near the ground and in crevices, rust patches,
        paint chipped along edges, uneven shine and a little bump."""
        tree = mat.node_tree
        bsdf = tree.nodes["Principled BSDF"]
        socket = bsdf.inputs["Base Color"]
        base = socket.links[0].from_socket if socket.is_linked else tuple(socket.default_value)[:3]
        coords = n_coords(tree)
        fine = n_noise(tree, coords, scale * 3, 8)
        blotch = n_noise(tree, coords, 2.2, 5)
        patch = n_noise(tree, coords, 5.5, 6)
        streak = n_noise(tree, coords, 1.0, 4, stretch=(16, 16, 1.3))
        occlusion = tree.nodes.new("ShaderNodeAmbientOcclusion")
        occlusion.inputs["Distance"].default_value = 0.3
        ao = occlusion.outputs["AO"]
        geometry = tree.nodes.new("ShaderNodeNewGeometry")
        split = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(geometry.outputs["Position"], split.inputs[0])

        factor = n_math(tree, "MULTIPLY", n_remap(tree, blotch, 1 - grime * 1.1, 1.1), n_remap(tree, fine, 0.9, 1.07))
        factor = n_math(tree, "MULTIPLY", factor, n_remap(tree, ao, 1 - grime * 1.8, 1.0, 0.0, 1.0))
        factor = n_math(tree, "MULTIPLY", factor, n_remap(tree, streak, 1 - grime * 0.7, 1.04, 0.3, 0.7))
        factor = n_math(tree, "MULTIPLY", factor, n_remap(tree, split.outputs["Z"], 1 - grime * 0.8, 1.0, 0.0, 0.5))
        tint = tree.nodes.new("ShaderNodeVectorMath")
        tint.operation = "SCALE"
        if isinstance(base, tuple):
            tint.inputs[0].default_value = base
        else:
            tree.links.new(base, tint.inputs[0])
        tree.links.new(factor, tint.inputs["Scale"])
        color = tint.outputs["Vector"]

        rust_mask = n_math(tree, "ADD", n_remap(tree, patch, 0.0, rust * 1.7, 0.64 - rust * 0.2, 0.74),
                           n_remap(tree, ao, 0.0, rust * 1.3, 0.8, 0.3), clamp=True)
        rust_color = tree.nodes.new("ShaderNodeVectorMath")
        rust_color.operation = "SCALE"
        rust_color.inputs[0].default_value = (0.26, 0.11, 0.045)
        tree.links.new(n_remap(tree, fine, 0.6, 1.3), rust_color.inputs["Scale"])
        color = n_mix(tree, rust_mask, color, rust_color.outputs["Vector"])

        bevel = tree.nodes.new("ShaderNodeBevel")
        bevel.samples = 4
        bevel.inputs["Radius"].default_value = 0.04
        dot = tree.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        tree.links.new(bevel.outputs["Normal"], dot.inputs[0])
        tree.links.new(geometry.outputs["Normal"], dot.inputs[1])
        edge = n_remap(tree, dot.outputs["Value"], 0.0, 1.0, 0.985, 0.86)
        chip = n_math(tree, "MULTIPLY", edge, n_remap(tree, n_noise(tree, coords, scale * 2.2, 4), 0.0, chips, 0.4, 0.58), clamp=True)
        color = n_mix(tree, chip, color, chip_color)
        tree.links.new(color, socket)

        metallic = bsdf.inputs["Metallic"].default_value
        tree.links.new(n_remap(tree, chip, metallic, 0.95, 0.0, 1.0), bsdf.inputs["Metallic"])
        rough = bsdf.inputs["Roughness"].default_value
        roughness = n_math(tree, "ADD", n_remap(tree, fine, rough - amount / 3, min(1.0, rough + amount)),
                           n_math(tree, "MULTIPLY", rust_mask, 0.35), clamp=True)
        tree.links.new(roughness, bsdf.inputs["Roughness"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.3
        tree.links.new(n_noise(tree, coords, scale, 6), bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    def striped(name, a, b, scale=6.5):
        """Diagonal warning stripes."""
        mat = material(name, a, 0.1, 0.55)
        tree = mat.node_tree
        split = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(n_coords(tree), split.inputs[0])
        total = n_math(tree, "ADD", n_math(tree, "ADD", split.outputs["X"], split.outputs["Y"]), split.outputs["Z"])
        band = n_math(tree, "GREATER_THAN", n_math(tree, "FRACT", n_math(tree, "MULTIPLY", total, scale), 0.0), 0.5)
        tree.links.new(n_mix(tree, band, a, b), tree.nodes["Principled BSDF"].inputs["Base Color"])
        return worn(mat, rust=0.25, chips=0.4, chip_color=(0.25, 0.23, 0.2))

    def water_material():
        mat = material("water", (0.035, 0.15, 0.28), 0.0, 0.05)
        tree = mat.node_tree
        bsdf = tree.nodes["Principled BSDF"]
        ripple = n_noise(tree, n_drift(tree, n_coords(tree), 0.22), 11, 4)
        tree.links.new(n_mix(tree, n_remap(tree, ripple, 0.0, 0.3, 0.52, 0.75), (0.035, 0.15, 0.28), (0.3, 0.5, 0.6)),
                       bsdf.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.6
        tree.links.new(ripple, bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    def glass_material():
        """See-through without refraction, which keeps the render clean at low sample counts."""
        mat = material("glass", (0.55, 0.75, 0.8), 0.0, 0.03)
        mat.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.28
        return mat

    def hot_lit(color, strength=1.0):
        """Emissive version of the hot parts, with a slow churn in the brightness."""
        mat = material("hot-lit", (0, 0, 0), 0.0, 0.5, emission=color, strength=strength)
        tree = mat.node_tree
        churn = n_noise(tree, n_drift(tree, n_coords(tree), 0.3), 5, 3)
        tree.links.new(n_remap(tree, churn, strength * 0.55, strength * 1.35, 0.3, 0.7),
                       tree.nodes["Principled BSDF"].inputs["Emission Strength"])
        return mat

    def led_lit(name, color, pattern, strength=3.0):
        """Emissive status light that follows an on/off pattern over the loop."""
        mat = material(name, (0, 0, 0), 0.0, 0.5, emission=color, strength=strength)
        socket = mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        for frame in range(1, FRAMES + 1):
            socket.default_value = strength if pattern(frame - 1) else strength * 0.08
            socket.keyframe_insert("default_value", frame=frame)
        return mat

    # ---------------------------------------------------------------- primitives
    def link(obj):
        bpy.context.scene.collection.objects.link(obj)
        return obj

    def smooth(obj):
        try:
            bpy.ops.object.shade_auto_smooth(angle=rad(40))
        except Exception:
            bpy.ops.object.shade_smooth()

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
        smooth(obj)
        obj.data.materials.append(mat)
        # a cylinder lying on its side must stay round when the model is lowered (see lower())
        obj["round"] = abs(rotation[0]) > 1e-3 or abs(rotation[1]) > 1e-3
        return obj

    def rod(name, a, b, radius, mat, vertices=12):
        """A cylinder from point a to point b."""
        a, b = Vector(a), Vector(b)
        span = b - a
        obj = cylinder(name, radius, span.length, (a + b) / 2, mat, vertices=vertices,
                       rotation=UP.rotation_difference(span.normalized()).to_euler())
        obj["round"] = False   # thin, and it has to keep reaching both ends
        return obj

    def torus(name, major, minor, location, mat, rotation=(0, 0, 0)):
        bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=location, rotation=rotation,
                                         major_segments=40, minor_segments=12)
        obj = bpy.context.active_object
        obj.name = name
        bpy.ops.object.shade_smooth()
        obj.data.materials.append(mat)
        obj["round"] = abs(rotation[0]) > 1e-3 or abs(rotation[1]) > 1e-3
        return obj

    def sphere(name, radius, location, mat, scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=32, ring_count=16)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        bpy.ops.object.shade_smooth()
        obj.data.materials.append(mat)
        obj["round"] = True
        return obj

    def cone(name, radius, depth, location, mat, vertices=6, rotation=(0, 0, 0), top=0.0):
        bpy.ops.mesh.primitive_cone_add(radius1=radius, radius2=top, depth=depth, vertices=vertices, location=location,
                                        rotation=rotation)
        obj = bpy.context.active_object
        obj.name = name
        obj.data.materials.append(mat)
        return obj

    def rock(name, location, size, mat, rng):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=size, location=location,
                                              rotation=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)))
        obj = bpy.context.active_object
        obj.name = name
        for vertex in obj.data.vertices:
            vertex.co *= rng.uniform(0.7, 1.25)
        obj.data.materials.append(mat)
        return obj

    def _mesh_object(name, bm, mat):
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = link(bpy.data.objects.new(name, mesh))
        obj.data.materials.append(mat)
        return obj

    def bolts(name, points, mat, radius=0.03, height=0.03, axis=2):
        """Many bolt heads as one mesh; axis is the direction they stick out along."""
        turn = {0: Matrix.Rotation(math.pi / 2, 4, "Y"), 1: Matrix.Rotation(math.pi / 2, 4, "X"), 2: Matrix.Identity(4)}[axis]
        bm = bmesh.new()
        for point in points:
            bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=radius, radius2=radius * 0.85, depth=height,
                                  matrix=Matrix.Translation(point) @ turn)
        return _mesh_object(name, bm, mat)

    def cubes(name, items, mat):
        """Many small plain boxes as one mesh: items are (location, size)."""
        bm = bmesh.new()
        for location, size in items:
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(location) @ Matrix.Diagonal((*size, 1)))
        return _mesh_object(name, bm, mat)

    def ring_points(center, radius, count, axis=2, start=0.0):
        points = []
        for k in range(count):
            angle = start + 2 * math.pi * k / count
            c, s = math.cos(angle) * radius, math.sin(angle) * radius
            offset = {0: (0, c, s), 1: (c, 0, s), 2: (c, s, 0)}[axis]
            points.append(tuple(center[i] + offset[i] for i in range(3)))
        return points

    def rounded(points, bend):
        points = [Vector(p) for p in points]
        path = [points[0]]
        for i in range(1, len(points) - 1):
            corner, before, after = points[i], points[i - 1] - points[i], points[i + 1] - points[i]
            reach = min(bend, before.length / 2, after.length / 2)
            start, end = corner + before.normalized() * reach, corner + after.normalized() * reach
            for k in range(7):
                t = k / 6
                path.append((1 - t) ** 2 * start + 2 * t * (1 - t) * corner + t * t * end)
        path.append(points[-1])
        return path

    def pipe(name, points, radius, mat, bend=0.12, flange=None):
        """A round pipe through the points with curved corners and optional end flanges."""
        path = rounded(points, bend)
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = radius
        curve.bevel_resolution = 4
        curve.use_fill_caps = True
        spline = curve.splines.new("POLY")
        spline.points.add(len(path) - 1)
        for point, co in zip(spline.points, path):
            point.co = (*co, 1)
        obj = link(bpy.data.objects.new(name, curve))
        obj.data.materials.append(mat)
        if flange:
            for end, toward in ((path[0], path[1]), (path[-1], path[-2])):
                rod(name + "-flange", end, end + (toward - end).normalized() * 0.05, radius * 1.55, flange)
        return obj

    def cable(name, a, b, mat, sag=0.15, radius=0.018):
        a, b = Vector(a), Vector(b)
        middle = (a + b) / 2 - Vector((0, 0, sag * 2))
        return pipe(name, [a, middle, b], radius, mat, bend=(b - a).length)

    def world_matrix(obj):
        if obj.parent:
            return world_matrix(obj.parent) @ obj.matrix_parent_inverse @ obj.matrix_basis
        return obj.matrix_basis.copy()

    def parent(child, to):
        child.parent = to
        child.matrix_parent_inverse = world_matrix(to).inverted()

    def pivot(name, location):
        obj = link(bpy.data.objects.new(name, None))
        obj.location = location
        return obj

    # ---------------------------------------------------------------- motion
    def spin(obj, axis, turn):
        """Rotate by `turn` (fraction of a full turn) over the loop; pick k/n for n-fold symmetric parts."""
        for frame in (1, FRAMES + 1):
            rotation = list(obj.rotation_euler)
            rotation[axis] += (frame - 1) / FRAMES * turn * 2 * math.pi
            obj.rotation_euler = rotation
            obj.keyframe_insert("rotation_euler", frame=frame)
            rotation[axis] -= (frame - 1) / FRAMES * turn * 2 * math.pi
            obj.rotation_euler = rotation

    def bob(obj, axis, amplitude, phase=0.0, power=1.0, beats=1):
        """Move out and back `beats` times per loop."""
        start = obj.location[axis]
        for frame in range(1, FRAMES + 2):
            travel = 0.5 * (1 - math.cos(((frame - 1) / FRAMES * beats + phase) * 2 * math.pi))
            obj.location[axis] = start + amplitude * travel ** power
            obj.keyframe_insert("location", frame=frame)
        obj.location[axis] = start

    def sway(obj, axis, degrees, phase=0.0, beats=1):
        """Rock back and forth `beats` times per loop."""
        start = obj.rotation_euler[axis]
        for frame in range(1, FRAMES + 2):
            obj.rotation_euler[axis] = start + rad(degrees) * math.sin(((frame - 1) / FRAMES * beats + phase) * 2 * math.pi)
            obj.keyframe_insert("rotation_euler", frame=frame)
        obj.rotation_euler[axis] = start

    def flash(obj, pattern):
        """Show the object only on the frames where pattern(frame) is true; frames count from 0."""
        for frame in range(1, FRAMES + 1):
            size = 1.0 if pattern(frame - 1) else 0.0
            obj.scale = (size, size, size)
            obj.keyframe_insert("scale", frame=frame)

    def orbit(name, centre, radius, size, mat, turn=1.0, start=0.0):
        """A small ball circling a point, `turn` times per loop."""
        hub = pivot(name, centre)
        ball = sphere(name + "-ball", size, (centre[0] + math.cos(start) * radius, centre[1] + math.sin(start) * radius, centre[2]), mat)
        parent(ball, hub)
        spin(hub, 2, turn)
        return hub

    # ---------------------------------------------------------------- detail kit
    def fan(name, radius, location, m, blades=4, steps=2):
        hub = cylinder(name, radius * 0.25, 0.1, location, m["steel"])
        for k in range(blades):
            angle = 2 * math.pi * k / blades
            blade = box("blade", (radius * 0.8, radius * 0.3, 0.03),
                        (location[0] + math.cos(angle) * radius * 0.55, location[1] + math.sin(angle) * radius * 0.55, location[2]),
                        m["tooth"], 0.01, rotation=(rad(18), 0, angle))
            parent(blade, hub)
        spin(hub, 2, steps / blades)
        return hub

    def grille(name, center, radius, m, bars=5):
        """Round guard over a fan: a rim and parallel bars."""
        x, y, z = center
        torus(name, radius, 0.03, center, m["dark"])
        for k in range(bars):
            offset = (k - (bars - 1) / 2) * 2 * radius / bars
            half = math.sqrt(max(0.0, radius ** 2 - offset ** 2))
            rod(name + "-bar", (x - half, y + offset, z), (x + half, y + offset, z), 0.014, m["steel"], 8)
        rod(name + "-bar", (x, y - radius, z + 0.012), (x, y + radius, z + 0.012), 0.016, m["steel"], 8)

    def wheel(name, location, radius, m, rim=0.04, bars=2, steps=1, rim_mat="steel", axis=1):
        """A spoked wheel facing the camera (axis 1) or lying flat (axis 2). steps = 0 keeps it still."""
        ring = torus(name, radius, rim, location, m[rim_mat], rotation=(rad(90), 0, 0) if axis == 1 else (0, 0, 0))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        for k in range(bars):
            angle = math.pi * k / bars
            if axis == 1:
                bar = box("spoke", (radius * 2, 0.035, 0.05), location, m["steel"], 0.008, rotation=(0, angle, 0))
            else:
                bar = box("spoke", (radius * 2, 0.05, 0.035), location, m["steel"], 0.008, rotation=(0, 0, angle))
            parent(bar, ring)
        direction = Vector((0, 1, 0)) if axis == 1 else UP
        hub = rod("hub", Vector(location) - direction * 0.05, Vector(location) + direction * 0.05, radius * 0.24, m["dark"])
        parent(hub, ring)
        if steps:
            spin(ring, axis, steps / (2 * bars))
        return ring

    def gear(name, location, radius, teeth, depth, m, steps=1, mat="steel"):
        """A toothed wheel facing the camera, turning about Y."""
        body = cylinder(name, radius, depth, location, m[mat], rotation=(rad(90), 0, 0), bevel=0.01)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        for k in range(teeth):
            angle = 2 * math.pi * k / teeth
            tooth = box("tooth", (radius * 0.3, depth * 0.9, radius * 0.32),
                        (location[0] + math.cos(angle) * radius, location[1], location[2] + math.sin(angle) * radius),
                        m[mat], 0.008, rotation=(0, -angle, 0))
            parent(tooth, body)
        parent(rod("hub", (location[0], location[1] - depth * 0.7, location[2]), (location[0], location[1] + depth * 0.5, location[2]),
                   radius * 0.3, m["dark"]), body)
        if steps:
            spin(body, 1, steps / teeth)
        return body

    def motor(name, a, b, radius, m):
        """An electric motor lying between a and b: finned barrel, end bells and a junction box."""
        a, b = Vector(a), Vector(b)
        span = b - a
        rod(name, a, b, radius * 0.8, m["steel"], 20)
        count = max(4, int(span.length / 0.07))
        for k in range(count):
            at = a + span * (0.14 + 0.72 * k / (count - 1))
            rod(name + "-fin", at - span.normalized() * 0.012, at + span.normalized() * 0.012, radius, m["dark"], 20)
        for end, sign in ((a, 1), (b, -1)):
            rod(name + "-bell", end, end + span.normalized() * 0.07 * sign, radius * 0.92, m["casing"], 20)
        middle = (a + b) / 2
        box(name + "-junction", (0.16, 0.14, 0.08), (middle.x, middle.y, middle.z + radius), m["dark"], 0.02)

    def gauge(m, location, radius=0.08, axis=1, needle=0.6):
        """A dial facing the camera (axis 1) or facing up (axis 2)."""
        point = Vector(location)
        out = Vector((0, -1, 0)) if axis == 1 else UP
        rod("gauge", point, point + out * 0.045, radius, m["brass"], 16)
        rod("gauge-face", point + out * 0.04, point + out * 0.052, radius * 0.8, m["dial"], 16)
        centre = point + out * 0.056
        if axis == 1:
            hand = box("gauge-needle", (radius * 1.1, 0.008, 0.016), centre, m["red"], 0, rotation=(0, needle, 0))
        else:
            hand = box("gauge-needle", (radius * 1.1, 0.016, 0.008), centre, m["red"], 0, rotation=(0, 0, needle))
        if FRAMES > 4:
            sway(hand, axis, 9.0, needle, beats=2)   # the needle trembles while the machine runs

    def lamp(m, location, mat="lamp"):
        x, y, z = location
        cylinder("lamp-base", 0.04, 0.05, (x, y, z + 0.025), m["dark"], vertices=12)
        sphere("lamp", 0.042, (x, y, z + 0.065), m[mat])

    def louvres(m, x, z, width, height, y, count=5):
        """A slatted vent on a front face."""
        box("vent-back", (width, 0.03, height), (x, y - 0.004, z), m["black"], 0)
        for k in range(count):
            box("slat", (width, 0.05, height / count * 0.5), (x, y - 0.03, z - height / 2 + (k + 0.5) * height / count),
                m["steel"], 0.006, rotation=(rad(-35), 0, 0))
        for sx in (-1, 1):
            box("vent-frame", (0.03, 0.06, height + 0.06), (x + sx * (width / 2 + 0.015), y - 0.025, z), m["dark"], 0.008)
        for sz in (-1, 1):
            box("vent-frame", (width + 0.06, 0.06, 0.03), (x, y - 0.025, z + sz * (height / 2 + 0.015)), m["dark"], 0.008)

    def grate(name, center, size, m, bars=6):
        """A rectangular floor grate: dark pit with bars across."""
        x, y, z = center
        box(name, (size[0], size[1], 0.02), (x, y, z), m["black"], 0)
        for k in range(bars):
            offset = (k + 0.5) / bars * size[1] - size[1] / 2
            box(name + "-bar", (size[0], size[1] / bars * 0.4, 0.03), (x, y + offset, z + 0.01), m["steel"], 0.005)
        for sx in (-1, 1):
            box(name + "-edge", (0.04, size[1] + 0.04, 0.04), (x + sx * size[0] / 2, y, z + 0.01), m["dark"], 0.008)

    def plates(m, x0, x1, y0, y1, z, nx, ny, mat="casing", gap=0.025):
        """Deck plating: raised tiles with seams between them and a bolt in each corner."""
        w, d = (x1 - x0) / nx, (y1 - y0) / ny
        heads = []
        for i in range(nx):
            for j in range(ny):
                cx, cy = x0 + (i + 0.5) * w, y0 + (j + 0.5) * d
                box("plate", (w - gap, d - gap, 0.03), (cx, cy, z + 0.01), m[mat], 0.008)
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        heads.append((cx + sx * (w / 2 - 0.06), cy + sy * (d / 2 - 0.06), z + 0.03))
        bolts("plate-bolts", heads, m["steel"], 0.016, 0.015)

    def tank(name, x, y, z, radius, height, m, mat="steel", bands=(0.75,), band_mat="accent", valve=True):
        """An upright tank with a domed top, coloured bands, feet and a valve on top."""
        cylinder(name, radius, height, (x, y, z + height / 2), m[mat], bevel=0.02)
        sphere(name + "-top", radius, (x, y, z + height), m[mat], scale=(1, 1, 0.45))
        for band in bands:
            torus(name + "-band", radius + 0.01, 0.035, (x, y, z + height * band), m[band_mat])
        torus(name + "-foot", radius + 0.015, 0.04, (x, y, z + 0.04), m["dark"])
        if valve:
            top = z + height + radius * 0.45
            cylinder(name + "-neck", radius * 0.22, 0.1, (x, y, top + 0.02), m["brass"], vertices=12)
            torus(name + "-valve", radius * 0.34, 0.016, (x, y, top + 0.09), m["red"])

    def ladder(m, bottom, top, width=0.24):
        bottom, top = Vector(bottom), Vector(top)
        side = Vector((width / 2, 0, 0))
        for sign in (-1, 1):
            rod("ladder-rail", bottom + side * sign, top + side * sign, 0.018, m["steel"], 8)
        count = int((top - bottom).length / 0.12)
        for k in range(1, count):
            at = bottom + (top - bottom) * k / count
            rod("ladder-rung", at - side, at + side, 0.013, m["steel"], 8)

    def handrail(m, points, height=0.3):
        points = [Vector(p) for p in points]
        for point in points:
            rod("rail-post", point, point + UP * height, 0.016, m["steel"], 8)
        for level in (height, height * 0.5):
            pipe("rail", [p + UP * level for p in points], 0.014, m["hazard-plain"], bend=0.04)

    def splat(name, location, radius, mat, turn=0.0):
        """A flat puddle or stain."""
        obj = sphere(name, radius, location, mat, scale=(1, 0.7, 0.04))
        obj.rotation_euler = (0, 0, turn)
        return obj

    def drum(m, x, y, z, mat="casing", radius=0.14, height=0.36, band="hazard-plain"):
        cylinder("drum", radius, height, (x, y, z + height / 2), m[mat], vertices=20, bevel=0.012)
        for level in (0.3, 0.7):
            torus("drum-rib", radius + 0.003, 0.012, (x, y, z + height * level), m[mat])
        torus("drum-band", radius + 0.004, 0.02, (x, y, z + height * 0.5), m[band])
        cylinder("drum-bung", radius * 0.2, 0.02, (x + radius * 0.5, y, z + height + 0.008), m["dark"], vertices=8)

    def crate(m, x, y, z, size=0.34, height=0.2):
        box("crate", (size, size, height), (x, y, z + height / 2), m["wood"], 0.012)
        box("crate-inside", (size - 0.07, size - 0.07, 0.02), (x, y, z + height), m["black"], 0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("crate-post", (0.05, 0.05, height + 0.03), (x + sx * size / 2, y + sy * size / 2, z + height / 2 + 0.01),
                    m["wood"], 0.008)
            box("crate-slat", (0.04, size, 0.04), (x + sx * size / 2, y, z + height * 0.5), m["wood"], 0.006)

    def sign(m, location, size=0.16, axis=1):
        """A warning plate facing the camera (axis 1) or lying face up (axis 2): yellow with a black mark."""
        x, y, z = location
        if axis == 1:
            box("sign", (size, 0.02, size), (x, y - 0.01, z), m["hazard-plain"], 0.006)
            box("sign-mark", (size * 0.16, 0.02, size * 0.4), (x, y - 0.016, z + size * 0.12), m["black"], 0)
            box("sign-mark", (size * 0.16, 0.02, size * 0.14), (x, y - 0.016, z - size * 0.28), m["black"], 0)
        else:
            box("sign", (size, size, 0.02), (x, y, z + 0.01), m["hazard-plain"], 0.006)
            box("sign-mark", (size * 0.16, size * 0.4, 0.02), (x, y + size * 0.12, z + 0.016), m["black"], 0)
            box("sign-mark", (size * 0.16, size * 0.14, 0.02), (x, y - size * 0.28, z + 0.016), m["black"], 0)

    def nameplate(m, location, width=0.2, axis=1):
        """A small brass maker's plate, facing the camera (axis 1) or lying face up (axis 2)."""
        x, y, z = location
        if axis == 1:
            box("nameplate", (width, 0.015, width * 0.42), (x, y - 0.008, z), m["brass"], 0.004)
            bolts("nameplate-bolts", [(x + sx * width * 0.4, y - 0.016, z) for sx in (-1, 1)], m["steel"], 0.012, 0.012, axis=1)
        else:
            box("nameplate", (width, width * 0.42, 0.015), (x, y, z + 0.008), m["brass"], 0.004)
            bolts("nameplate-bolts", [(x + sx * width * 0.4, y, z + 0.016) for sx in (-1, 1)], m["steel"], 0.012, 0.012)

    def beacon(m, location, mat="led3"):
        """A warning light that blinks in the glow sheet."""
        x, y, z = location
        cylinder("beacon-base", 0.055, 0.04, (x, y, z + 0.02), m["dark"], vertices=12)
        cylinder("beacon", 0.042, 0.08, (x, y, z + 0.08), m[mat], vertices=12)
        cylinder("beacon-cap", 0.05, 0.016, (x, y, z + 0.126), m["dark"], vertices=12)

    def valve(m, location, radius=0.07, mat="red"):
        """A valve body with a hand wheel lying flat on top."""
        x, y, z = location
        sphere("valve-body", radius * 0.9, (x, y, z), m["brass"])
        cylinder("valve-stem", radius * 0.25, radius * 1.6, (x, y, z + radius * 0.9), m["steel"], vertices=8)
        wheel("valve-wheel", (x, y, z + radius * 1.7), radius, m, rim=radius * 0.2, bars=2, steps=0, rim_mat=mat, axis=2)

    def eye(m, location, radius=0.05):
        """A lifting eye standing on a surface."""
        x, y, z = location
        torus("eye", radius, radius * 0.3, (x, y, z + radius), m["steel"], rotation=(rad(90), 0, 0))

    def conduit(m, points, radius=0.018, mat="steel", every=0.3):
        """A thin pipe held down by clamps."""
        pipe("conduit", points, radius, m[mat], bend=0.05)
        clamps = []
        for a, b in zip(points, points[1:]):
            a, b = Vector(a), Vector(b)
            count = int((b - a).length / every)
            for k in range(1, count + 1):
                clamps.append((tuple(a + (b - a) * k / (count + 1)), (radius * 3.2,) * 3))
        if clamps:
            cubes("conduit-clamps", clamps, m["dark"])

    def junction(m, location, size=(0.16, 0.12, 0.14), led=None):
        """A junction box standing on a surface, with an optional status light on its front."""
        x, y, z = location
        box("junction", size, (x, y, z + size[2] / 2), m["dark"], 0.015)
        box("junction-lid", (size[0] * 0.8, size[1] * 0.8, 0.015), (x, y, z + size[2] + 0.004), m["casing"], 0.004)
        if led:
            cubes("junction-light", [((x, y - size[1] / 2 - 0.005, z + size[2] * 0.6), (0.045, 0.02, 0.045))], m[led])

    def base_block(m, height, size=2.62, band=True):
        """Shared chassis: dark plinth, casing block with a seam and rivets, corner posts with accent caps,
        accent band."""
        half = size / 2
        top = 0.22 + height
        box("plinth", (size + 0.24, size + 0.24, 0.22), (0, 0, 0.11), m["dark"], 0.04)
        box("body", (size, size, height), (0, 0, 0.22 + height / 2), m["casing"], 0.06)
        box("seam", (size + 0.012, size + 0.012, 0.014), (0, 0, 0.22 + height * 0.64), m["black"], 0)
        caps = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = sx * (half - 0.06), sy * (half - 0.06)
                box("post", (0.26, 0.26, height + 0.12), (x, y, 0.22 + height / 2 + 0.04), m["dark"], 0.04)
                box("post-cap", (0.3, 0.3, 0.07), (x, y, top + 0.13), m["accent"], 0.02)
                caps.append((x, y, top + 0.17))
        bolts("cap-bolts", caps, m["steel"], 0.05, 0.03)
        if band:
            box("band-front", (size + 0.04, 0.04, 0.12), (0, -half, 0.34), m["accent"], 0.01)
            box("band-left", (0.04, size + 0.04, 0.12), (-half, 0, 0.34), m["accent"], 0.01)
            box("band-right", (0.04, size + 0.04, 0.12), (half, 0, 0.34), m["accent"], 0.01)
        for sx in (-1, 1):
            box("seam-upright", (0.014, 0.014, height - 0.1), (sx * size * 0.18, -half - 0.001, 0.22 + height / 2), m["black"], 0)
            box("foot", (0.34, 0.16, 0.09), (sx * (half - 0.4), -half - 0.17, 0.045), m["dark"], 0.02)
        bolts("foot-bolts", [(sx * (half - 0.4) + dx, -half - 0.2, 0.09) for sx in (-1, 1) for dx in (-0.1, 0.1)],
              m["steel"], 0.024, 0.02)
        count = int(size / 0.2)
        bolts("plinth-bolts", [(-half + 0.1 + k * (size - 0.2) / (count - 1), -half - 0.12, 0.12) for k in range(count)],
              m["steel"], 0.022, 0.02, axis=1)
        bolts("plinth-top-bolts", [(-half - 0.06 + k * (size + 0.12) / (count - 1), -half - 0.07, 0.22) for k in range(count)],
              m["steel"], 0.02, 0.015)
        bolts("body-rivets", [(-half + 0.28 + k * (size - 0.56) / (count - 1), -half - 0.004, top - 0.05) for k in range(count)],
              m["steel"], 0.017, 0.02, axis=1)
        return top

    def front_panel(m, x, z, y=-1.31, width=0.8):
        box("panel", (width, 0.06, 0.32), (x, y - 0.01, z), m["dark"], 0.02)
        box("screen-bezel", (width * 0.56, 0.03, 0.22), (x - width * 0.16, y - 0.035, z + 0.01), m["steel"], 0.01)
        box("screen", (width * 0.5, 0.03, 0.17), (x - width * 0.16, y - 0.045, z + 0.01), m["screen"], 0.01)
        for k, light in enumerate(("led1", "led2", "led3")):
            box("button", (0.06, 0.04, 0.06), (x + width * 0.32, y - 0.045, z - 0.09 + k * 0.09), m[light], 0.01)
        bolts("panel-bolts", [(x + sx * (width / 2 - 0.04), y - 0.04, z + sz * 0.125) for sx in (-1, 1) for sz in (-1, 1)],
              m["steel"], 0.016, 0.02, axis=1)

    # ---------------------------------------------------------------- crusher
    def build_crusher(m):
        """A squat block with a ribbed hopper, two toothed rollers chewing rubble, and a belt drive on the front."""
        top = base_block(m, 0.6)
        F, hy = -1.31, 0.2
        rng = random.Random(3)
        box("rim", (2.3, 2.0, 0.08), (0, hy, top + 0.03), m["dark"], 0.03)
        box("pit", (1.86, 1.56, 0.16), (0, hy, top + 0.02), m["black"], 0.0)
        for sy in (-1, 1):
            box("hopper-x", (2.2, 0.14, 0.38), (0, hy + sy * 0.86, top + 0.21), m["casing"], 0.03, rotation=(sy * rad(-18), 0, 0))
        for sx in (-1, 1):
            box("hopper-y", (0.14, 1.9, 0.38), (sx * 1.0, hy, top + 0.21), m["casing"], 0.03, rotation=(0, sx * rad(18), 0))
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("hopper-corner", (0.2, 0.2, 0.44), (sx * 1.03, hy + sy * 0.89, top + 0.24), m["accent"], 0.03)
        for k in range(6):
            box("rib", (0.05, 0.07, 0.34), (-0.75 + k * 0.3, hy - 0.95, top + 0.2), m["dark"], 0.01, rotation=(rad(18), 0, 0))
        box("lip", (1.84, 0.07, 0.05), (0, hy - 0.99, top + 0.41), m["hazard"], 0.01)
        box("lip", (1.84, 0.07, 0.05), (0, hy + 0.99, top + 0.41), m["hazard"], 0.01)
        teeth, z = 8, top + 0.12
        for index, y in enumerate((hy - 0.38, hy + 0.38)):
            roller = cylinder("roller", 0.24, 1.72, (0, y, z), m["steel"], rotation=(0, rad(90), 0), bevel=0.02)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
            for ring in range(6):
                x = -0.7 + ring * 0.28
                for tooth in range(teeth):
                    angle = 2 * math.pi * (tooth + 0.5 * (ring % 2)) / teeth
                    t = box("tooth", (0.19, 0.12, 0.15), (x, y + math.cos(angle) * 0.28, z + math.sin(angle) * 0.28),
                            m["tooth"], 0.02, rotation=(angle - math.pi / 2, 0, 0))
                    parent(t, roller)
            for sx in (-1, 1):
                cylinder("bearing", 0.14, 0.12, (sx * 0.92, y, z), m["accent"], rotation=(0, rad(90), 0))
            spin(roller, 0, (1 if index == 0 else -1) / teeth)
        for k in range(10):
            chunk = rock("rubble", (rng.uniform(-0.75, 0.75), hy + rng.uniform(-0.1, 0.1), z + 0.17 + rng.uniform(0, 0.08)),
                         rng.uniform(0.07, 0.12), m["rock"], rng)
            bob(chunk, 2, 0.05, rng.random())
        # drive on the front deck: motor, gearbox, shaft
        motor("motor", (-1.02, -1.04, top + 0.19), (-0.36, -1.04, top + 0.19), 0.17, m)
        box("gearbox", (0.42, 0.36, 0.3), (0.0, -1.04, top + 0.15), m["dark"], 0.04)
        bolts("gearbox-bolts", [(sx * 0.16, -1.04 + sy * 0.13, top + 0.31) for sx in (-1, 1) for sy in (-1, 1)], m["steel"], 0.025, 0.02)
        rod("drive-shaft", (0.2, -1.04, top + 0.17), (0.6, -1.04, top + 0.17), 0.05, m["tooth"])
        box("bearing-block", (0.16, 0.3, 0.26), (0.66, -1.04, top + 0.13), m["casing"], 0.03)
        pipe("oil-line", [(0.86, -1.08, top + 0.05), (1.13, -1.08, top + 0.05), (1.13, -0.86, top + 0.05)], 0.04, m["copper"], 0.08, m["steel"])
        cable("motor-cable", (-0.7, -1.04, top + 0.38), (-0.2, -1.04, top + 0.3), m["rubber"], 0.03)
        # front face: panel, gauges, belt drive, chute
        front_panel(m, -0.72, 0.6)
        gauge(m, (-0.17, F - 0.01, 0.68), 0.075, needle=0.5)
        gauge(m, (-0.17, F - 0.01, 0.5), 0.06, needle=2.2)
        wheel("flywheel", (0.74, F - 0.1, 0.58), 0.29, m, rim=0.05, bars=2)
        rod("pulley", (0.16, F - 0.06, 0.72), (0.16, F - 0.14, 0.72), 0.09, m["tooth"], 16)
        rod("belt", (0.16, F - 0.1, 0.81), (0.74, F - 0.1, 0.87), 0.018, m["rubber"], 8)
        rod("belt", (0.16, F - 0.1, 0.63), (0.74, F - 0.1, 0.29), 0.018, m["rubber"], 8)
        box("chute", (0.56, 0.3, 0.16), (-0.72, F - 0.1, 0.31), m["steel"], 0.03)
        box("chute-mouth", (0.46, 0.05, 0.09), (-0.72, F - 0.255, 0.31), m["black"], 0.0)
        box("chute-guard", (0.6, 0.06, 0.04), (-0.72, F - 0.25, 0.4), m["hazard"], 0.008)
        lamp(m, (-1.08, F - 0.1, top - 0.1))


        # vibrating feeder over the back of the hopper
        feeder = box("feeder", (0.7, 0.5, 0.05), (0.35, hy + 0.93, top + 0.42), m["dark"], 0.01, rotation=(rad(22), 0, 0))
        for sx in (-1, 1):
            parent(box("feeder-side", (0.06, 0.5, 0.16), (0.35 + sx * 0.35, hy + 0.93, top + 0.48), m["hazard-plain"], 0.012,
                       rotation=(rad(22), 0, 0)), feeder)
        for k in range(6):
            dy = rng.uniform(-0.18, 0.18)
            parent(rock("feed-rock", (0.35 + rng.uniform(-0.24, 0.24), hy + 0.93 + dy, top + 0.49 + dy * 0.4),
                        rng.uniform(0.06, 0.09), m["rock"], rng), feeder)
        bob(feeder, 1, -0.035, beats=4)
        for sx in (-1, 1):
            rod("feeder-leg", (0.35 + sx * 0.3, hy + 1.09, top), (0.35 + sx * 0.3, hy + 1.09, top + 0.48), 0.03, m["dark"], 8)
        # drive details
        coupling = cylinder("coupling", 0.085, 0.1, (0.4, -1.04, top + 0.17), m["dark"], rotation=(0, rad(90), 0), vertices=16)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        parent(bolts("coupling-bolts", ring_points((0.455, -1.04, top + 0.17), 0.055, 4, axis=0), m["tooth"], 0.018, 0.02, axis=0),
               coupling)
        spin(coupling, 0, 1 / 4)
        cylinder("grease-cup", 0.035, 0.07, (0.66, -1.04, top + 0.3), m["brass"], vertices=10)
        cylinder("grease-cap", 0.042, 0.02, (0.66, -1.04, top + 0.345), m["red"], vertices=10)
        beacon(m, (0.0, -1.04, top + 0.31))
        splat("oil", (0.1, -1.22, top + 0.012), 0.14, m["oil"], 0.4)
        splat("oil", (-0.3, -1.2, top + 0.012), 0.08, m["oil"], 1.2)
        nameplate(m, (-0.69, -1.215, top + 0.19), 0.2)
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            eye(m, (sx * 1.03, hy + sy * 0.89, top + 0.455))
        for k in range(8):   # crumbs on the deck and a spill under the chute
            rock("crumb", (rng.uniform(-1.05, 1.05), rng.uniform(-1.25, -0.85), top + 0.02), rng.uniform(0.02, 0.035), m["rock"], rng)
        for k in range(7):
            rock("spill", (-0.72 + rng.uniform(-0.26, 0.26), F - 0.22 - rng.uniform(0, 0.13), rng.uniform(0.03, 0.07)),
                 rng.uniform(0.04, 0.07), m["rock"], rng)
        bolts("hopper-bolts", [(-0.9 + k * 0.3, hy - 1.02, top + 0.33) for k in range(7)], m["steel"], 0.02, 0.02, axis=1)

    # ---------------------------------------------------------------- smelter
    def build_smelter(m):
        """A furnace: brick-lined mouth with glowing bars, two crucibles pouring into a mould, a stack and a fan."""
        top = base_block(m, 0.7)
        F = -1.31
        box("mouth-surround", (1.46, 0.08, 0.6), (-0.42, F - 0.01, 0.57), m["brick"], 0.02)
        box("mouth-frame", (1.3, 0.1, 0.48), (-0.42, F - 0.04, 0.57), m["dark"], 0.03)
        box("mouth", (1.1, 0.06, 0.34), (-0.42, F - 0.075, 0.57), m["black"], 0.0)
        for k in range(6):
            box("bar", (0.07, 0.05, 0.32), (-0.87 + k * 0.18, F - 0.1, 0.57), m["hot"], 0.01)
        bolts("mouth-bolts", [(-0.42 + sx * 0.6, F - 0.09, 0.57 + sz * 0.2) for sx in (-1, 0, 1) for sz in (-1, 1)]
              + [(-0.42 + sx * 0.6, F - 0.09, 0.57) for sx in (-1, 1)], m["steel"], 0.022, 0.02, axis=1)
        box("ash-tray", (1.1, 0.22, 0.07), (-0.42, F - 0.14, 0.27), m["steel"], 0.02)
        box("ash", (1.0, 0.16, 0.02), (-0.42, F - 0.14, 0.31), m["soil"], 0.0)
        front_panel(m, 0.74, 0.7, width=0.72)
        gauge(m, (0.52, F - 0.01, 0.42), 0.075, needle=0.9)
        gauge(m, (0.74, F - 0.01, 0.42), 0.06, needle=2.0)
        louvres(m, 0.99, 0.42, 0.22, 0.16, F, 3)
        plates(m, -1.12, 1.12, -1.12, 1.12, top, 4, 4, "dark")
        for x in (-0.58, 0.58):
            y = 0.42
            cylinder("crucible", 0.46, 0.34, (x, y, top + 0.2), m["rust"], bevel=0.03)
            cylinder("melt", 0.37, 0.04, (x, y, top + 0.365), m["hot"])
            torus("crucible-ring", 0.47, 0.05, (x, y, top + 0.13), m["accent"])
            torus("crucible-lip", 0.43, 0.035, (x, y, top + 0.375), m["steel"])
            bolts("crucible-bolts", ring_points((x, y, top + 0.045), 0.55, 8), m["steel"], 0.025, 0.02)
            side = 1 if x > 0 else -1
            box("trunnion", (0.1, 0.22, 0.3), (x + side * 0.53, y, top + 0.16), m["dark"], 0.02)
        rod("crucible-link", (-0.14, 0.42, top + 0.3), (0.14, 0.42, top + 0.3), 0.07, m["steel"])
        box("channel", (0.18, 0.74, 0.08), (0, 0.0, top + 0.07), m["dark"], 0.02)
        box("channel-melt", (0.08, 0.7, 0.02), (0, 0.0, top + 0.115), m["hot"], 0.0)
        box("mould", (0.52, 0.38, 0.12), (0, -0.5, top + 0.08), m["steel"], 0.02)
        box("mould-pit", (0.4, 0.26, 0.02), (0, -0.5, top + 0.145), m["hot"], 0.0)
        # stack with a rain cap
        cylinder("stack-foot", 0.26, 0.08, (0.92, -0.8, top + 0.06), m["dark"], bevel=0.02)
        cylinder("stack", 0.19, 1.0, (0.92, -0.8, top + 0.55), m["rust"], bevel=0.02)
        for z in (0.35, 0.9):
            torus("stack-ring", 0.2, 0.035, (0.92, -0.8, top + z), m["accent"])
        cylinder("stack-throat", 0.15, 0.02, (0.92, -0.8, top + 1.055), m["black"])
        for angle in (0.5, 2.6, 4.7):
            rod("cap-strut", (0.92 + math.cos(angle) * 0.17, -0.8 + math.sin(angle) * 0.17, top + 1.04),
                (0.92 + math.cos(angle) * 0.17, -0.8 + math.sin(angle) * 0.17, top + 1.16), 0.014, m["steel"], 8)
        cone("stack-cap", 0.27, 0.1, (0.92, -0.8, top + 1.2), m["dark"], vertices=20)
        cable("stay", (0.92, -0.62, top + 0.9), (0.62, 0.0, top + 0.04), m["steel"], 0.0, 0.01)
        cable("stay", (0.74, -0.8, top + 0.9), (0.2, -1.1, top + 0.04), m["steel"], 0.0, 0.01)
        # blower
        cylinder("fan-housing", 0.42, 0.14, (-0.62, -0.8, top + 0.08), m["dark"], bevel=0.02)
        cylinder("fan-well", 0.36, 0.02, (-0.62, -0.8, top + 0.155), m["black"])
        fan("fan", 0.34, (-0.62, -0.8, top + 0.18), m)
        grille("fan-grille", (-0.62, -0.8, top + 0.26), 0.4, m)
        bolts("fan-bolts", ring_points((-0.62, -0.8, top + 0.03), 0.5, 6, start=0.4), m["steel"], 0.025, 0.02)
        # cooling loop and heat sink
        pipe("coolant", [(-1.14, 1.08, top + 0.09), (-1.14, -0.3, top + 0.09), (-1.14, -0.36, top + 0.09), (-0.98, -0.6, top + 0.09)],
             0.05, m["copper"], 0.1, m["steel"])
        pipe("coolant", [(-1.0, 1.08, top + 0.07), (-1.0, 0.1, top + 0.07)], 0.035, m["copper"], 0.1, m["steel"])
        box("sink-base", (0.9, 0.3, 0.05), (0, 1.1, top + 0.04), m["dark"], 0.01)
        for k in range(8):
            box("sink-fin", (0.035, 0.28, 0.24), (-0.37 + k * 0.105, 1.1, top + 0.17), m["steel"], 0.005)
        # bellows piston
        rod("piston-sleeve", (1.24, 0.42, top + 0.28), (1.06, 0.42, top + 0.28), 0.085, m["dark"], 16)
        piston = rod("piston", (1.1, 0.42, top + 0.28), (0.98, 0.42, top + 0.28), 0.04, m["tooth"], 12)
        bob(piston, 0, -0.07)
        lamp(m, (0.36, -1.2, top + 0.02))


        # flyball governor between the blower and the stack
        governor = pivot("governor", (0.0, -1.0, top + 0.42))
        cylinder("governor-base", 0.09, 0.06, (0.0, -1.0, top + 0.05), m["dark"], vertices=16)
        parent(rod("governor-shaft", (0.0, -1.0, top + 0.06), (0.0, -1.0, top + 0.5), 0.02, m["tooth"], 8), governor)
        for side in (-1, 1):
            parent(rod("governor-arm", (0.0, -1.0, top + 0.47), (side * 0.13, -1.0, top + 0.31), 0.012, m["steel"], 6), governor)
            parent(sphere("governor-ball", 0.048, (side * 0.14, -1.0, top + 0.3), m["brass"]), governor)
        parent(cylinder("governor-cap", 0.035, 0.03, (0.0, -1.0, top + 0.5), m["brass"], vertices=10), governor)
        spin(governor, 2, 1.0)
        # cast ingots, a slag pot and spare bricks
        for dy in (-0.06, 0.06):
            box("ingot", (0.24, 0.1, 0.06), (0.52, -0.42 + dy, top + 0.055), m["tooth"], 0.015)
        box("ingot", (0.1, 0.24, 0.06), (0.52, -0.42, top + 0.115), m["tooth"], 0.015)
        cylinder("slag-pot", 0.12, 0.16, (-0.36, -0.2, top + 0.105), m["rust"], bevel=0.02, vertices=20)
        cylinder("slag", 0.09, 0.02, (-0.36, -0.2, top + 0.18), m["hot"], vertices=20)
        torus("slag-rim", 0.115, 0.018, (-0.36, -0.2, top + 0.185), m["dark"])
        for index, (x, y, z, turn) in enumerate(((0.6, -1.19, 0.055, 0.1), (0.78, -1.2, 0.055, -0.15), (0.69, -1.19, 0.115, 0.5))):
            box("brick", (0.16, 0.08, 0.06), (x, y, top + z), m["brick"], 0.008, rotation=(0, 0, turn))
        # jib crane with a hook over the pour channel
        rod("jib-post", (0, 0.88, top), (0, 0.88, top + 1.05), 0.04, m["dark"], 10)
        cylinder("jib-foot", 0.09, 0.05, (0, 0.88, top + 0.05), m["dark"], vertices=12)
        box("jib-arm", (0.07, 0.9, 0.08), (0, 0.5, top + 1.0), m["dark"], 0.01)
        box("jib-tip", (0.08, 0.12, 0.09), (0, 0.08, top + 1.0), m["hazard"], 0.01)
        rod("jib-brace", (0, 0.88, top + 0.68), (0, 0.5, top + 0.98), 0.016, m["steel"], 6)
        hook = pivot("hook", (0, 0.14, top + 1.0))
        parent(rod("hook-chain", (0, 0.14, top + 1.0), (0, 0.14, top + 0.66), 0.008, m["steel"], 6), hook)
        parent(box("hook-block", (0.07, 0.05, 0.08), (0, 0.14, top + 0.64), m["hazard-plain"], 0.01), hook)
        parent(torus("hook-eye", 0.035, 0.012, (0, 0.14, top + 0.57), m["tooth"], rotation=(rad(90), 0, 0)), hook)
        sway(hook, 0, 5.0)
        # stack: climbing rungs and soot
        cubes("stack-rungs", [((0.92, -0.995, top + 0.2 + k * 0.13), (0.12, 0.03, 0.02)) for k in range(6)], m["steel"])
        torus("stack-soot", 0.195, 0.032, (0.92, -0.8, top + 1.02), m["black"])
        rng = random.Random(4)
        for k in range(6):   # embers in the ash tray
            rock("ember", (-0.42 + rng.uniform(-0.45, 0.45), F - 0.14 + rng.uniform(-0.05, 0.05), 0.33), rng.uniform(0.02, 0.035),
                 m["hot"], rng)

    # ---------------------------------------------------------------- infuser
    def build_infuser(m):
        """A caged glass chamber between two open hoppers with augers, under a press that pumps."""
        top = base_block(m, 0.5)
        F = -1.31
        front_panel(m, 0, 0.52)
        gauge(m, (-0.62, F - 0.01, 0.55), 0.075, needle=1.1)
        gauge(m, (-0.84, F - 0.01, 0.55), 0.06, needle=2.4)
        louvres(m, 0.78, 0.55, 0.42, 0.16, F, 4)
        plates(m, -0.62, 0.62, -1.24, -0.72, top, 3, 1)
        plates(m, -0.62, 0.62, 0.72, 1.24, top, 3, 1)
        cylinder("chamber-base", 0.68, 0.12, (0, 0, top + 0.06), m["dark"], bevel=0.02)
        bolts("chamber-bolts", ring_points((0, 0, top + 0.125), 0.63, 10), m["steel"], 0.024, 0.02)
        cylinder("chamber", 0.54, 0.5, (0, 0, top + 0.36), m["glass"])
        cylinder("chamber-core", 0.3, 0.44, (0, 0, top + 0.36), m["hot"])
        torus("chamber-ring", 0.57, 0.05, (0, 0, top + 0.14), m["accent"])
        torus("chamber-ring", 0.57, 0.05, (0, 0, top + 0.6), m["accent"])
        for point in ring_points((0, 0, top + 0.12), 0.57, 8, start=0.39):
            rod("cage", point, (point[0], point[1], top + 0.62), 0.022, m["steel"], 8)
        for sx in (-1, 1):
            x = sx * 0.98
            box("hopper-floor", (0.5, 1.5, 0.1), (x, 0, top + 0.05), m["dark"], 0.02)
            for side in (-1, 1):
                box("hopper-wall", (0.06, 1.5, 0.36), (x + side * 0.24, 0, top + 0.2), m["casing"], 0.015)
                box("hopper-end", (0.5, 0.06, 0.36), (x, side * 0.73, top + 0.2), m["casing"], 0.015)
            box("hopper-trim", (0.07, 1.54, 0.05), (x + sx * 0.24, 0, top + 0.39), m["accent"], 0.01)
            box("hopper-fill", (0.4, 1.38, 0.04), (x, 0, top + 0.2), m["soil"], 0.0)
            auger = cylinder("auger", 0.045, 1.36, (x, 0, top + 0.27), m["tooth"], rotation=(rad(90), 0, 0), vertices=12)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
            for k in range(9):
                y = -0.6 + k * 0.15
                flight = cylinder("flight", 0.15, 0.02, (x, y, top + 0.27), m["steel"], rotation=(rad(90), rad(28) * (1 if k % 2 else -1), 0),
                                  vertices=16)
                parent(flight, auger)
            spin(auger, 1, sx * 0.5)
            pipe("feed", [(x - sx * 0.27, 0.3, top + 0.2), (sx * 0.5, 0.3, top + 0.2)], 0.06, m["copper"], 0.1, m["steel"])
            rod("hydraulic", (sx * 0.2, 0, top + 0.9), (sx * 0.2, 0, top + 0.72), 0.04, m["steel"], 12)
        for sy in (-1, 1):
            box("gantry-post", (0.16, 0.16, 0.86), (0, sy * 0.86, top + 0.43), m["dark"], 0.03)
            box("gantry-foot", (0.3, 0.26, 0.06), (0, sy * 0.86, top + 0.04), m["dark"], 0.015)
        box("gantry-beam", (0.24, 1.9, 0.14), (0, 0, top + 0.93), m["dark"], 0.03)
        for sy in (-1, 1):
            box("gantry-stripe", (0.26, 0.3, 0.03), (0, sy * 0.62, top + 1.0), m["hazard"], 0.008)
        box("gantry-head", (0.5, 0.44, 0.18), (0, 0, top + 0.95), m["casing"], 0.03)
        bolts("gantry-bolts", [(sx * 0.19, sy * 0.16, top + 1.045) for sx in (-1, 1) for sy in (-1, 1)], m["steel"], 0.028, 0.02)
        press = cylinder("press", 0.16, 0.34, (0, 0, top + 0.83), m["tooth"], bevel=0.02)
        head = cylinder("press-head", 0.32, 0.08, (0, 0, top + 0.7), m["brass"], bevel=0.02)
        parent(head, press)
        bob(press, 2, -0.12, power=2.0)
        motor("pump", (-0.32, 1.02, top + 0.2), (0.32, 1.02, top + 0.2), 0.16, m)
        cable("hose", (0.14, 0.95, top + 0.3), (0.14, 0.3, top + 0.98), m["rubber"], 0.02, 0.022)
        cable("hose", (-0.14, 0.95, top + 0.3), (-0.14, 0.3, top + 0.98), m["rubber"], 0.02, 0.022)
        pipe("manifold", [(-0.5, -0.98, top + 0.07), (0.5, -0.98, top + 0.07)], 0.045, m["copper"], 0.08, m["steel"])
        wheel("valve", (0.3, -0.98, top + 0.16), 0.09, m, rim=0.016, bars=2, steps=0, rim_mat="red", axis=2)
        lamp(m, (-0.5, -1.12, top + 0.02))


        # a brass ring wobbling round the chamber
        halo = pivot("halo", (0, 0, top + 0.37))
        parent(torus("halo-ring", 0.655, 0.022, (0, 0, top + 0.37), m["brass"], rotation=(rad(13), 0, 0)), halo)
        parent(sphere("halo-node", 0.05, (0.655, 0, top + 0.37), m["hot"]), halo)
        parent(sphere("halo-node", 0.05, (-0.655, 0, top + 0.37), m["hot"]), halo)
        spin(halo, 2, 1.0)
        rng = random.Random(9)
        for sx in (-1, 1):   # infusing dust lying in the hoppers
            for k in range(7):
                rock("dust", (sx * 0.98 + rng.choice((-1, 1)) * rng.uniform(0.15, 0.19), rng.uniform(-0.62, 0.62), top + 0.235),
                     rng.uniform(0.035, 0.055), m["hot"], rng)
            tank("accumulator", sx * 1.0, 1.04, top, 0.12, 0.34, m, "steel", bands=(0.7,), valve=False)
            pipe("accumulator-line", [(sx * 0.88, 1.04, top + 0.14), (sx * 0.4, 1.04, top + 0.14)], 0.03, m["copper"], 0.05)
        drum(m, -0.98, -0.93, top, "casing", 0.11, 0.28)
        drum(m, -0.8, -1.11, top, "rust", 0.11, 0.28, band="white")
        junction(m, (0.98, -1.0, top), led="led2")
        beacon(m, (0.98, -1.0, top + 0.15))
        cable("junction-lead", (0.9, -0.98, top + 0.14), (0.05, -0.86, top + 0.8), m["rubber"], 0.06, 0.016)
        sign(m, (-1.03, F - 0.005, 0.55), 0.13)
        splat("stain", (0.3, -1.14, top + 0.03), 0.09, m["oil"], 0.8)

    # ---------------------------------------------------------------- washer
    def build_washer(m):
        """An open tub of churning water with paddles, a spray bar, a pump and a filter."""
        top = base_block(m, 0.62)
        F, ty = -1.31, 0.2
        rng = random.Random(5)
        front_panel(m, -0.72, 0.6)
        gauge(m, (-0.17, F - 0.01, 0.62), 0.075, needle=0.8)
        louvres(m, 0.25, 0.62, 0.4, 0.16, F, 4)
        box("rim", (2.4, 2.0, 0.1), (0, ty, top + 0.03), m["dark"], 0.03)
        box("water", (2.0, 1.6, 0.06), (0, ty, top + 0.07), m["water"], 0.0)
        for sy in (-1, 1):
            box("wall-x", (2.3, 0.14, 0.22), (0, ty + sy * 0.88, top + 0.13), m["casing"], 0.03)
        for sx in (-1, 1):
            box("wall-y", (0.14, 1.9, 0.22), (sx * 1.08, ty, top + 0.13), m["casing"], 0.03)
        for k in range(7):
            rock("gravel", (-0.8 + rng.uniform(0, 0.35), ty + 0.5 + rng.uniform(-0.15, 0.15), top + 0.13), rng.uniform(0.05, 0.09), m["rock"], rng)
        shaft = cylinder("shaft", 0.09, 0.5, (0, ty, top + 0.3), m["steel"])
        for k in range(6):
            angle = math.pi / 3 * k
            paddle = box("paddle", (0.62, 0.1, 0.2), (math.cos(angle) * 0.4, ty + math.sin(angle) * 0.4, top + 0.17),
                         m["tooth"], 0.02, rotation=(0, 0, angle))
            parent(paddle, shaft)
        spin(shaft, 2, 1 / 6)
        box("bridge", (2.5, 0.26, 0.1), (0, ty, top + 0.56), m["dark"], 0.03)
        box("bridge-stripe", (0.5, 0.28, 0.03), (-0.75, ty, top + 0.61), m["hazard"], 0.006)
        box("bridge-stripe", (0.5, 0.28, 0.03), (0.75, ty, top + 0.61), m["hazard"], 0.006)
        for sx in (-1, 1):
            box("bridge-leg", (0.16, 0.26, 0.5), (sx * 1.17, ty, top + 0.3), m["dark"], 0.03)
        motor("stirrer", (0, ty, top + 0.6), (0, ty, top + 0.98), 0.2, m)
        cylinder("motor-cap", 0.14, 0.04, (0, ty, top + 1.0), m["accent"], vertices=20)
        # spray bar across the back
        pipe("spray-bar", [(1.2, ty + 0.95, top + 0.12), (1.2, ty + 0.95, top + 0.44), (1.0, ty + 0.62, top + 0.44), (-0.95, ty + 0.62, top + 0.44)],
             0.045, m["copper"], 0.1, m["steel"])
        for k in range(5):
            cone("nozzle", 0.04, 0.08, (-0.8 + k * 0.4, ty + 0.62, top + 0.38), m["brass"], vertices=10, rotation=(rad(180), 0, 0))
        # pump and filter on the front deck
        rod("pump-body", (0.3, -1.05, top + 0.16), (0.8, -1.05, top + 0.16), 0.13, m["steel"], 20)
        rod("pump-cap", (0.26, -1.05, top + 0.16), (0.32, -1.05, top + 0.16), 0.15, m["accent"], 20)
        plunger = rod("plunger", (0.8, -1.05, top + 0.16), (1.02, -1.05, top + 0.16), 0.05, m["tooth"], 12)
        bob(plunger, 0, -0.12)
        box("pump-foot", (0.6, 0.3, 0.04), (0.55, -1.05, top + 0.03), m["dark"], 0.01)
        tank("filter", -0.2, -1.05, top, 0.14, 0.26, m, "steel", bands=(0.6,))
        pipe("filter-line", [(-0.06, -1.05, top + 0.12), (0.28, -1.05, top + 0.12)], 0.035, m["copper"], 0.05)
        pipe("return-line", [(-0.34, -1.05, top + 0.12), (-0.75, -1.05, top + 0.12), (-0.75, -0.7, top + 0.12)], 0.035, m["copper"], 0.08, m["steel"])
        box("spout", (0.46, 0.3, 0.14), (0.86, F - 0.1, 0.36), m["steel"], 0.03)
        box("spout-water", (0.34, 0.26, 0.02), (0.86, F - 0.12, 0.435), m["water"], 0.0)
        lamp(m, (-1.08, F - 0.1, top - 0.1))


        # foam on the water, spray from the nozzles, a cooling fan on the stirrer
        for k in range(10):
            blob = sphere("foam", rng.uniform(0.04, 0.085), (rng.uniform(-0.9, 0.9), ty + rng.uniform(-0.7, 0.7), top + 0.1),
                          m["foam"], scale=(1, 0.8, 0.12))
            bob(blob, 2, 0.015, rng.random())
        for k in range(5):
            cone("spray", 0.1, 0.26, (-0.8 + k * 0.4, ty + 0.62, top + 0.22), m["spray"], vertices=12)
        fan("stirrer-fan", 0.15, (0, ty, top + 1.05), m, blades=4, steps=1)
        bolts("bridge-bolts", [(sx * (0.35 + k * 0.2), ty + sy * 0.09, top + 0.61) for sx in (-1, 1) for sy in (-1, 1) for k in range(2)],
              m["steel"], 0.02, 0.02)
        wheel("spray-valve", (1.2, ty + 0.95, top + 0.5), 0.085, m, rim=0.016, bars=2, steps=0, rim_mat="red", axis=2)
        # hose reel, pump gauge, mud and puddles
        torus("hose", 0.12, 0.045, (-1.0, -1.06, top + 0.19), m["rubber"], rotation=(rad(90), 0, 0))
        rod("hose-hub", (-1.0, -1.12, top + 0.19), (-1.0, -1.0, top + 0.19), 0.05, m["steel"], 12)
        box("hose-stand", (0.2, 0.14, 0.06), (-1.0, -1.06, top + 0.03), m["dark"], 0.01)
        gauge(m, (0.55, -1.05, top + 0.285), 0.055, axis=2, needle=0.7)
        splat("mud", (-0.5, -0.92, top + 0.03), 0.1, m["soil"], 0.3)
        splat("mud", (0.1, -0.86, top + 0.03), 0.07, m["soil"], 1.7)
        splat("mud", (-0.9, -0.7, top + 0.26), 0.07, m["soil"], 0.9)
        splat("puddle", (1.06, -1.2, top + 0.012), 0.12, m["water"], 0.5)
        for k in range(3):   # riffle bars in the spout
            box("riffle", (0.4, 0.03, 0.03), (0.86, F - 0.04 - k * 0.07, 0.445), m["dark"], 0.004)
        nameplate(m, (0.25, F - 0.005, 0.43), 0.2)

    # ---------------------------------------------------------------- crystallizer
    def build_crystallizer(m):
        """A tray of growing crystals under two counter-turning emitter rings carried on insulator posts."""
        top = base_block(m, 0.5)
        F = -1.31
        rng = random.Random(7)
        front_panel(m, 0.62, 0.52)
        gauge(m, (-0.3, F - 0.01, 0.55), 0.075, needle=0.4)
        gauge(m, (-0.52, F - 0.01, 0.55), 0.06, needle=1.9)
        louvres(m, -0.92, 0.55, 0.36, 0.16, F, 4)
        box("tray-rim", (2.2, 2.2, 0.12), (0, 0, top + 0.05), m["dark"], 0.03)
        box("tray", (1.9, 1.9, 0.04), (0, 0, top + 0.1), m["fluid"], 0.0)
        bolts("tray-bolts", [(sx * 1.02, -1.02 + k * 0.34, top + 0.115) for sx in (-1, 1) for k in range(7)]
              + [(-1.02 + k * 0.34, sy * 1.02, top + 0.115) for sy in (-1, 1) for k in range(1, 6)], m["steel"], 0.02, 0.02)
        for k in range(20):
            angle, radius = rng.uniform(0, 6.28), rng.uniform(0.0, 0.78)
            height = rng.uniform(0.16, 0.6) * (1.25 - radius * 0.8)
            cone("crystal", rng.uniform(0.07, 0.16), height, (math.cos(angle) * radius, math.sin(angle) * radius, top + 0.1 + height / 2),
                 m["hot"], vertices=6, rotation=(rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0, 1)))
        for k in range(3):
            angle = 2 * math.pi * k / 3 + 0.5
            x, y = math.cos(angle) * 1.02, math.sin(angle) * 1.02
            cylinder("post-foot", 0.13, 0.08, (x, y, top + 0.14), m["dark"], vertices=16)
            rod("post", (x, y, top + 0.1), (x, y, top + 0.84), 0.04, m["steel"], 10)
            for disc in range(5):
                cylinder("insulator", 0.1 - disc * 0.008, 0.035, (x, y, top + 0.26 + disc * 0.1), m["dial"], vertices=16, bevel=0.01)
            sphere("post-cap", 0.07, (x, y, top + 0.86), m["brass"])
            cable("lead", (x, y, top + 0.2), (x * 1.18, y * 1.18 - 0.05, top + 0.02), m["rubber"], 0.02, 0.02)
        ring = torus("ring", 0.98, 0.055, (0, 0, top + 0.82), m["steel"])
        for k in range(4):
            angle = math.pi / 2 * k
            x, y = math.cos(angle) * 0.98, math.sin(angle) * 0.98
            parent(box("emitter", (0.2, 0.2, 0.14), (x, y, top + 0.8), m["dark"], 0.03, rotation=(0, 0, angle)), ring)
            parent(cone("emitter-tip", 0.06, 0.14, (x * 0.9, y * 0.9, top + 0.7), m["hot"], vertices=8, rotation=(rad(180), 0, 0)), ring)
        spin(ring, 2, 1 / 4)
        inner = torus("inner-ring", 0.6, 0.035, (0, 0, top + 0.98), m["brass"])
        for k in range(3):
            angle = 2 * math.pi * k / 3
            parent(sphere("inner-node", 0.07, (math.cos(angle) * 0.6, math.sin(angle) * 0.6, top + 0.98), m["hot"]), inner)
            parent(rod("inner-arm", (0, 0, top + 0.98), (math.cos(angle) * 0.6, math.sin(angle) * 0.6, top + 0.98), 0.018, m["steel"], 8), inner)
        parent(cylinder("inner-hub", 0.08, 0.06, (0, 0, top + 0.98), m["dark"], vertices=16), inner)
        spin(inner, 2, -1 / 3)
        # transformers at the back corners
        for sx in (-1, 1):
            box("coil-base", (0.3, 0.2, 0.05), (sx * 0.62, 1.2, top + 0.04), m["dark"], 0.01)
            for k in range(4):
                torus("coil", 0.09, 0.03, (sx * 0.62 + (k - 1.5) * 0.06, 1.2, top + 0.15), m["copper"], rotation=(0, rad(90), 0))
        for k in range(6):
            box("sink-fin", (0.035, 0.16, 0.14), (-0.26 + k * 0.105, 1.2, top + 0.08), m["steel"], 0.005)
        lamp(m, (-1.08, F - 0.1, top - 0.1))


        # frame carrying the inner ring, and a lens under its hub
        for k in range(3):
            angle = 2 * math.pi * k / 3 + 0.5
            rod("frame-strut", (math.cos(angle) * 1.02, math.sin(angle) * 1.02, top + 0.9), (0, 0, top + 1.3), 0.02, m["steel"], 8)
        sphere("frame-apex", 0.065, (0, 0, top + 1.3), m["brass"])
        rod("spindle", (0, 0, top + 1.3), (0, 0, top + 0.98), 0.018, m["tooth"], 8)
        sphere("lens", 0.085, (0, 0, top + 0.9), m["glass"])
        # arcs that jump from the lens to the crystals, seen only in the glow sheet
        for index, (target, frames) in enumerate((((0.26, -0.2, 0.46), (5, 6)), ((-0.3, 0.14, 0.42), (14, 15, 16)),
                                                  ((0.04, 0.36, 0.45), (24, 25)), ((-0.1, -0.34, 0.4), (10,)))):
            start, end = Vector((0, 0, top + 0.84)), Vector((target[0], target[1], top + target[2]))
            points = [start] + [start.lerp(end, t) + Vector((rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07), 0))
                                for t in (0.25, 0.5, 0.75)] + [end]
            flash(pipe("arc", points, 0.014, m["spark"], bend=0.01), lambda f, frames=frames: f in frames)
        for sx in (-1, 1):   # small growth in the tray corners
            for sy in (-1, 1):
                for k in range(3):
                    height = rng.uniform(0.08, 0.2)
                    cone("crystal-small", rng.uniform(0.04, 0.07), height,
                         (sx * rng.uniform(0.62, 0.86), sy * rng.uniform(0.62, 0.86), top + 0.1 + height / 2), m["hot"], vertices=6,
                         rotation=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 1)))
        # coolant plumbing and sample jars along the edges
        pipe("coolant", [(-1.21, 1.08, top + 0.05), (-1.21, -1.08, top + 0.05)], 0.035, m["copper"], 0.05, m["steel"])
        pipe("coolant", [(-1.0, -1.21, top + 0.05), (0.25, -1.21, top + 0.05)], 0.035, m["copper"], 0.05, m["steel"])
        valve(m, (-0.4, -1.21, top + 0.06), 0.055)
        for x in (0.52, 0.7, 0.88):
            cylinder("jar", 0.05, 0.12, (x, -1.21, top + 0.06), m["glass"], vertices=12)
            cylinder("jar-sample", 0.035, 0.08, (x, -1.21, top + 0.05), m["hot"], vertices=12)
            cylinder("jar-lid", 0.052, 0.02, (x, -1.21, top + 0.13), m["dark"], vertices=12)
        beacon(m, (1.21, -0.9, top))

    # ---------------------------------------------------------------- injection chamber
    def build_injector(m):
        """A ribbed pressure capsule fed by three gas canisters with pumping valves, and a valve wheel in front."""
        top = base_block(m, 0.5)
        F = -1.31
        front_panel(m, -0.7, 0.52)
        gauge(m, (-0.14, F - 0.01, 0.56), 0.075, needle=1.3)
        gauge(m, (0.08, F - 0.01, 0.56), 0.06, needle=0.3)
        plates(m, -1.1, 1.1, -1.2, -0.72, top, 4, 1)
        for sx in (-1, 1):
            box("cradle", (0.2, 1.1, 0.3), (sx * 0.6, -0.15, top + 0.15), m["dark"], 0.03)
        cylinder("capsule", 0.52, 1.5, (0, -0.15, top + 0.62), m["casing"], rotation=(0, rad(90), 0))
        for sx in (-1, 1):
            sphere("capsule-end", 0.52, (sx * 0.75, -0.15, top + 0.62), m["casing"], scale=(0.6, 1, 1))
            torus("capsule-ring", 0.54, 0.05, (sx * 0.5, -0.15, top + 0.62), m["accent"], rotation=(0, rad(90), 0))
            bolts("capsule-bolts", ring_points((sx * 0.57, -0.15, top + 0.62), 0.5, 12, axis=0), m["steel"], 0.024, 0.03, axis=0)
        for x in (-0.25, 0.0, 0.25):
            torus("capsule-rib", 0.525, 0.018, (x, -0.15, top + 0.62), m["steel"], rotation=(0, rad(90), 0))
        cylinder("window", 0.2, 0.06, (0, -0.68, top + 0.62), m["hot"], rotation=(rad(90), 0, 0))
        torus("window-ring", 0.21, 0.04, (0, -0.68, top + 0.62), m["dark"], rotation=(rad(90), 0, 0))
        bolts("window-bolts", ring_points((0, -0.7, top + 0.62), 0.21, 8, axis=1), m["steel"], 0.018, 0.03, axis=1)
        gauge(m, (0.36, -0.15, top + 1.13), 0.085, axis=2, needle=0.9)
        cylinder("relief", 0.05, 0.14, (-0.36, -0.15, top + 1.17), m["brass"], vertices=12)
        cylinder("relief-cap", 0.07, 0.03, (-0.36, -0.15, top + 1.25), m["red"], vertices=12)
        for k in range(3):
            x = -0.7 + k * 0.7
            tank("canister", x, 0.88, top, 0.24, 0.78, m, "steel", bands=(0.78,), valve=False)
            cylinder("canister-neck", 0.07, 0.12, (x, 0.88, top + 0.92), m["brass"], vertices=12)
            plunger = cylinder("plunger", 0.045, 0.2, (x, 0.88, top + 1.04), m["tooth"], vertices=12)
            parent(cylinder("plunger-cap", 0.08, 0.03, (x, 0.88, top + 1.14), m["red"], vertices=12), plunger)
            bob(plunger, 2, -0.09, k / 3)
            pipe("canister-pipe", [(x, 0.8, top + 0.9), (x, 0.42, top + 0.98), (x, 0.2, top + 1.0)], 0.04, m["copper"], 0.1, m["steel"])
            box("canister-label", (0.2, 0.02, 0.14), (x, 0.635, top + 0.42), m["hazard"], 0.004)
        valve = wheel("valve", (0.78, F - 0.12, 0.54), 0.23, m, rim=0.035, bars=2, rim_mat="accent")
        rod("valve-stem", (0.78, F, 0.54), (0.78, F - 0.1, 0.54), 0.05, m["steel"], 12)
        pipe("manifold", [(0.78, -1.02, top + 0.06), (0.2, -1.02, top + 0.06), (0.2, -0.72, top + 0.06)], 0.05, m["copper"], 0.1, m["steel"])
        pipe("manifold", [(-0.3, -1.0, top + 0.06), (-1.0, -1.0, top + 0.06)], 0.04, m["copper"], 0.08, m["steel"])
        cable("sensor", (0.36, -0.2, top + 1.12), (1.05, -0.9, top + 0.05), m["rubber"], 0.1, 0.014)
        lamp(m, (-1.08, F - 0.1, top - 0.1))


        # labels on the capsule, a pumping injector head, straps, frost and a warning stripe
        box("label", (0.2, 0.02, 0.15), (-0.125, -0.525, top + 0.995), m["hazard"], 0.004, rotation=(rad(-45), 0, 0))
        box("label", (0.2, 0.02, 0.15), (0.125, -0.525, top + 0.995), m["white"], 0.004, rotation=(rad(-45), 0, 0))
        cylinder("inlet", 0.14, 0.08, (0, -0.15, top + 1.17), m["dark"], vertices=20, bevel=0.015)
        bolts("inlet-bolts", ring_points((0, -0.15, top + 1.21), 0.115, 6), m["steel"], 0.016, 0.015)
        head = cylinder("injector-head", 0.065, 0.18, (0, -0.15, top + 1.33), m["tooth"], vertices=12)
        parent(cylinder("injector-cap", 0.09, 0.03, (0, -0.15, top + 1.43), m["brass"], vertices=12), head)
        bob(head, 2, -0.08, beats=2)
        for k in range(3):
            x = -0.7 + k * 0.7
            torus("canister-strap", 0.248, 0.018, (x, 0.88, top + 0.24), m["dark"])
            torus("frost", 0.045, 0.022, (x, 0.55, top + 0.955), m["white"], rotation=(rad(78), 0, 0))
        box("deck-stripe", (2.2, 0.05, 0.02), (0, -1.27, top + 0.012), m["hazard"], 0.004)
        beacon(m, (-1.12, -0.78, top))
        junction(m, (1.14, -0.78, top), (0.14, 0.14, 0.12), led="led2")
        nameplate(m, (-0.7, F - 0.005, 0.32), 0.2)

    # ---------------------------------------------------------------- dissolution chamber (5x5)
    def build_dissolver(m):
        """A big ribbed vat of acid with four feed tanks, a mixer, a pump skid, a catwalk and a stack."""
        top = base_block(m, 0.5, size=4.62)
        F = -2.31
        front_panel(m, -1.55, 0.52, y=F, width=0.9)
        for k in range(3):
            gauge(m, (-0.82 + k * 0.22, F - 0.01, 0.56), 0.075, needle=0.5 + k * 0.8)
        louvres(m, 0.3, 0.55, 0.6, 0.16, F, 4)
        louvres(m, 1.1, 0.55, 0.6, 0.16, F, 4)
        box("kick-stripe", (4.5, 0.06, 0.03), (0, F - 0.1, 0.225), m["hazard"], 0.006)
        plates(m, -2.1, 2.1, -2.1, 2.1, top, 6, 6)
        cylinder("vat", 1.5, 1.1, (0, 0, top + 0.55), m["casing"], vertices=48)
        sphere("vat-dome", 1.5, (0, 0, top + 1.1), m["casing"], scale=(1, 1, 0.3))
        for z in (0.12, 0.62, 1.07):
            torus("vat-ring", 1.52, 0.06, (0, 0, top + z), m["accent"])
        for point in ring_points((0, 0, top + 0.37), 1.52, 20):
            rod("vat-rib", (point[0], point[1], top + 0.16), (point[0], point[1], top + 0.58), 0.03, m["steel"], 8)
        bolts("vat-bolts", ring_points((0, 0, top + 1.14), 1.4, 28), m["steel"], 0.03, 0.03)
        bolts("vat-foot-bolts", ring_points((0, 0, top + 0.03), 1.66, 24), m["steel"], 0.03, 0.03)
        cylinder("porthole", 0.4, 0.1, (0, -1.47, top + 0.72), m["hot"], rotation=(rad(90), 0, 0))
        torus("porthole-ring", 0.42, 0.07, (0, -1.51, top + 0.72), m["dark"], rotation=(rad(90), 0, 0))
        bolts("porthole-bolts", ring_points((0, -1.56, top + 0.72), 0.42, 10, axis=1), m["steel"], 0.025, 0.03, axis=1)
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = sx * 1.75, sy * 1.75
                tank("tank", x, y, top, 0.42, 1.0, m, "steel", bands=(0.3, 0.78))
                box("sight-glass", (0.07, 0.03, 0.5), (x, y - 0.42, top + 0.5), m["hot"], 0.01)
                box("sight-frame", (0.12, 0.02, 0.56), (x, y - 0.41, top + 0.5), m["dark"], 0.01)
                inward = Vector((-sx, -sy, 0)).normalized()
                pipe("tank-pipe", [(x, y, top + 1.2), (x, y, top + 1.56), (inward.x * -1.0, inward.y * -1.0, top + 1.56),
                                   (inward.x * -1.0, inward.y * -1.0, top + 1.36)], 0.075, m["copper"], 0.14, m["steel"])
        # mixer on the dome
        cylinder("mixer-mount", 0.5, 0.16, (0, 0, top + 1.6), m["dark"], bevel=0.03)
        cylinder("mixer-well", 0.42, 0.02, (0, 0, top + 1.69), m["black"])
        fan("mixer", 0.4, (0, 0, top + 1.72), m)
        grille("mixer-grille", (0, 0, top + 1.8), 0.46, m, 6)
        motor("mixer-motor", (0.5, 0.0, top + 1.56), (1.05, 0.0, top + 1.42), 0.17, m)
        bolts("mixer-bolts", ring_points((0, 0, top + 1.52), 0.6, 8), m["steel"], 0.03, 0.03)
        # stack at the back
        cylinder("stack", 0.16, 0.9, (-0.75, 0.75, top + 1.7), m["rust"], bevel=0.02)
        torus("stack-ring", 0.17, 0.03, (-0.75, 0.75, top + 2.05), m["accent"])
        cylinder("stack-throat", 0.12, 0.02, (-0.75, 0.75, top + 2.155), m["black"])
        # pump skid, front right
        box("skid", (1.3, 0.56, 0.06), (0.95, -1.9, top + 0.04), m["dark"], 0.015)
        for k in range(2):
            y = -2.03 + k * 0.26
            rod("pump-body", (0.5, y, top + 0.2), (1.05, y, top + 0.2), 0.11, m["steel"], 20)
            rod("pump-cap", (0.46, y, top + 0.2), (0.52, y, top + 0.2), 0.13, m["accent"], 20)
            plunger = rod("plunger", (1.05, y, top + 0.2), (1.32, y, top + 0.2), 0.045, m["tooth"], 12)
            bob(plunger, 0, -0.14, k * 0.5)
        box("crosshead", (0.1, 0.5, 0.2), (1.5, -1.9, top + 0.14), m["casing"], 0.02)
        pipe("pump-line", [(0.44, -1.9, top + 0.2), (0.0, -1.9, top + 0.2), (0.0, -1.62, top + 0.2)], 0.07, m["copper"], 0.12, m["steel"])
        # catwalk and ladder, front left
        grate("catwalk", (-1.2, -1.9, top + 0.52), (1.3, 0.4), m, 5)
        for x in (-1.8, -0.6):
            rod("catwalk-leg", (x, -1.75, top), (x, -1.75, top + 0.52), 0.025, m["steel"], 8)
            rod("catwalk-leg", (x, -2.05, top), (x, -2.05, top + 0.52), 0.025, m["steel"], 8)
        handrail(m, [(-1.84, -2.08, top + 0.53), (-1.2, -2.08, top + 0.53), (-0.56, -2.08, top + 0.53)])
        ladder(m, (-0.42, -2.0, top), (-0.42, -1.86, top + 0.56), 0.22)
        wheel("valve", (1.85, F - 0.1, 0.56), 0.2, m, rim=0.032, bars=2, rim_mat="accent")
        rod("valve-stem", (1.85, F, 0.56), (1.85, F - 0.08, 0.56), 0.045, m["steel"], 12)
        cable("power", (1.05, 0.0, top + 1.6), (2.0, -0.6, top + 0.05), m["rubber"], 0.25, 0.022)
        lamp(m, (-2.08, F - 0.1, top - 0.1))
        lamp(m, (2.08, F - 0.1, top - 0.1))


        # manhole on the dome
        cylinder("manhole", 0.26, 0.1, (-0.38, -0.92, top + 1.42), m["dark"], bevel=0.02)
        cylinder("manhole-lid", 0.21, 0.04, (-0.38, -0.92, top + 1.48), m["casing"], bevel=0.01)
        bolts("manhole-bolts", ring_points((-0.38, -0.92, top + 1.475), 0.235, 8), m["steel"], 0.02, 0.02)
        wheel("manhole-wheel", (-0.38, -0.92, top + 1.55), 0.12, m, rim=0.022, bars=2, steps=0, rim_mat="red", axis=2)
        # level tube with a float, and a mixing blade sweeping behind the porthole
        rod("level-tube", (0.6, -1.5, top + 0.2), (0.6, -1.5, top + 1.0), 0.04, m["glass"], 12)
        rod("level-fill", (0.6, -1.5, top + 0.2), (0.6, -1.5, top + 0.62), 0.026, m["hot"], 10)
        for z in (0.2, 0.6, 1.0):
            box("level-bracket", (0.12, 0.12, 0.04), (0.6, -1.48, top + z), m["dark"], 0.01)
        bob(sphere("level-float", 0.036, (0.6, -1.5, top + 0.62), m["brass"]), 2, 0.12)
        blade = box("porthole-blade", (0.7, 0.012, 0.1), (0, -1.526, top + 0.72), m["black"], 0)
        spin(blade, 1, 0.5)
        # pipe rack along the left edge
        for index, (x, mat) in enumerate(((-1.9, "copper"), (-2.02, "white"), (-2.14, "steel"))):
            pipe("rack-pipe", [(x, -1.2, top + 0.34), (x, 1.2, top + 0.34)], 0.045, m[mat], 0.05, m["dark"])
        for y in (-0.9, 0.0, 0.9):
            box("rack-beam", (0.42, 0.06, 0.05), (-2.02, y, top + 0.27), m["dark"], 0.01)
            for x in (-2.2, -1.84):
                box("rack-leg", (0.05, 0.05, 0.26), (x, y, top + 0.14), m["dark"], 0.008)
        valve(m, (-1.9, 0.45, top + 0.36), 0.06)
        valve(m, (-2.14, -0.45, top + 0.36), 0.06, mat="accent")
        # drums on the right, a leak under the pump, a valve on the pump line
        drum(m, 2.03, 0.2, top)
        drum(m, 2.03, 0.52, top, "rust", band="white")
        drum(m, 1.92, 0.86, top, "steel")
        splat("leak", (0.3, -1.74, top + 0.03), 0.15, m["hot"], 0.6)
        splat("oil", (1.75, -1.6, top + 0.03), 0.12, m["oil"], 2.0)
        valve(m, (0.0, -1.78, top + 0.2), 0.075)
        # stack cap and stays
        for angle in (0.5, 2.6, 4.7):
            rod("cap-strut", (-0.75 + math.cos(angle) * 0.14, 0.75 + math.sin(angle) * 0.14, top + 2.14),
                (-0.75 + math.cos(angle) * 0.14, 0.75 + math.sin(angle) * 0.14, top + 2.26), 0.013, m["steel"], 8)
        cone("stack-cap", 0.24, 0.09, (-0.75, 0.75, top + 2.29), m["dark"], vertices=20)
        cable("stay", (-0.75, 0.6, top + 2.0), (-0.3, 0.2, top + 1.55), m["steel"], 0.0, 0.009)
        cable("stay", (-0.9, 0.75, top + 2.0), (-1.15, 0.3, top + 1.4), m["steel"], 0.0, 0.009)
        # small fittings
        beacon(m, (-1.84, -2.08, top + 0.83))
        sign(m, (-0.17, F - 0.005, 0.55), 0.14)
        for sx in (-1, 1):
            gauge(m, (sx * 1.75 + 0.22, -1.75 - 0.365, top + 0.76), 0.06, needle=1.0 + sx)
        nameplate(m, (1.5, -1.9 - 0.255, top + 0.14), 0.22)
        conduit(m, [(1.6, -1.55, top + 0.04), (1.6, -1.1, top + 0.04), (2.15, -1.1, top + 0.04)], 0.02)

    # ---------------------------------------------------------------- essence farm
    def build_farm(m):
        """A raised wooden planter of swaying crops under grow lamps, with a sprinkler, drip lines and a barrel."""
        rng = random.Random(11)
        box("planter-core", (2.6, 2.6, 0.42), (0, 0, 0.21), m["soil"], 0.0)
        for k in range(9):
            x = -1.2 + k * 0.3
            for row, z in enumerate((0.12, 0.35)):
                offset = 0.15 if row else 0.0
                box("plank", (0.29, 0.06, 0.21), (x + offset * 0.0, -1.34, z), m["wood"], 0.012,
                    rotation=(0, rng.uniform(-0.015, 0.015), 0))
        for z in (0.12, 0.35):
            box("plank-back", (2.7, 0.06, 0.21), (0, 1.34, z), m["wood"], 0.012)
            for sx in (-1, 1):
                box("plank-side", (0.06, 2.7, 0.21), (sx * 1.34, 0, z), m["wood"], 0.012)
        bolts("plank-nails", [(-1.2 + k * 0.3 + side * 0.09, -1.375, z) for k in range(9) for side in (-1, 1) for z in (0.12, 0.35)],
              m["steel"], 0.012, 0.012, axis=1)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("post", (0.2, 0.2, 0.62), (sx * 1.3, sy * 1.3, 0.31), m["dark"], 0.03)
                box("post-cap", (0.24, 0.24, 0.06), (sx * 1.3, sy * 1.3, 0.65), m["accent"], 0.02)
        box("soil", (2.56, 2.56, 0.06), (0, 0, 0.44), m["soil"], 0.0)
        for k in range(26):
            rock("clod", (rng.uniform(-1.15, 1.15), rng.uniform(-1.15, 1.15), 0.47), rng.uniform(0.03, 0.06), m["soil"], rng)
        for row in range(4):
            y = -0.9 + row * 0.6
            box("furrow", (2.3, 0.3, 0.06), (0, y, 0.48), m["soil"], 0.025)
            pipe("drip-line", [(-1.12, y - 0.13, 0.52), (1.12, y - 0.13, 0.52)], 0.016, m["rubber"])
            for col in range(5):
                x = -0.96 + col * 0.48
                if (abs(x) < 0.2 and abs(y) < 0.4) or (col, row) in ((0, 3), (4, 3), (4, 0)):
                    continue   # the sprinkler, barrel, sacks and crate stand here
                height = 0.26 + 0.07 * ((row * 5 + col * 3) % 4)
                stalk = pivot("plant", (x, y, 0.5))
                if (row + col * 2) % 3 == 0:   # a low bush with berries
                    for k in range(4):
                        angle = rng.uniform(0, 6.28)
                        parent(sphere("bush", rng.uniform(0.08, 0.11), (x + math.cos(angle) * 0.07, y + math.sin(angle) * 0.07,
                                                                         0.56 + k * 0.035), m["leaf"], scale=(1, 1, 0.75)), stalk)
                    for k in range(3):
                        angle = rng.uniform(0, 6.28)
                        parent(sphere("berry", 0.04, (x + math.cos(angle) * 0.12, y + math.sin(angle) * 0.12, 0.66), m["hot"]), stalk)
                    sway(stalk, 1, 3.0, rng.random())
                    continue
                parent(cylinder("stem", 0.022, height, (x, y, 0.5 + height / 2), m["leaf"], vertices=8), stalk)
                for level, reach in ((0.4, 0.11), (0.72, 0.08)):
                    turn = rng.uniform(0, 3.1)
                    for side in (-1, 1):
                        leaf = sphere("leaf", 0.12 * reach / 0.1,
                                      (x + side * reach * math.cos(turn), y + side * reach * math.sin(turn), 0.5 + height * level),
                                      m["leaf"], scale=(1, 0.45, 0.22))
                        leaf.rotation_euler = (0, -side * 0.3, turn)
                        parent(leaf, stalk)
                parent(sphere("bud", 0.07, (x, y, 0.53 + height), m["hot"]), stalk)
                sway(stalk, 1, 5.0, rng.random())
        # hoops with grow lamps
        for y in (-0.6, 0.6):
            points = [(math.cos(a) * 1.22, y, 0.5 + math.sin(a) * 0.95) for a in [math.pi * k / 12 for k in range(13)]]
            pipe("hoop", points, 0.022, m["steel"], bend=0.3)
            for x in (-0.62, 0.62):
                z = 0.5 + math.sqrt(1 - (x / 1.22) ** 2) * 0.95
                rod("lamp-drop", (x, y, z), (x, y, z - 0.12), 0.01, m["steel"], 6)
                box("lamp-shade", (0.24, 0.1, 0.04), (x, y, z - 0.13), m["dark"], 0.01)
                box("grow-lamp", (0.2, 0.07, 0.02), (x, y, z - 0.16), m["lamp"], 0.0)
        pipe("ridge", [(0, -0.6, 1.45), (0, 0.6, 1.45)], 0.018, m["steel"])
        # sprinkler
        cylinder("sprinkler-post", 0.05, 0.8, (0, 0, 0.9), m["steel"], vertices=12)
        arm = cylinder("sprinkler-arm", 0.03, 1.7, (0, 0, 1.3), m["copper"], rotation=(0, rad(90), 0), vertices=10)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        for sx in (-1, 1):
            parent(box("nozzle", (0.1, 0.1, 0.1), (sx * 0.84, 0, 1.27), m["brass"], 0.02), arm)
        parent(cylinder("sprinkler-hub", 0.07, 0.08, (0, 0, 1.3), m["brass"], vertices=12), arm)
        spin(arm, 2, 1 / 2)
        # water barrel, bucket, spade and control box
        cylinder("barrel", 0.3, 0.6, (-0.95, 1.0, 0.8), m["wood"], bevel=0.03)
        cylinder("barrel-water", 0.25, 0.02, (-0.95, 1.0, 1.095), m["water"])
        for z in (0.62, 0.96):
            torus("barrel-hoop", 0.305, 0.025, (-0.95, 1.0, z), m["accent"])
        pipe("barrel-pipe", [(-0.7, 0.85, 0.62), (-0.3, 0.45, 0.62), (0, 0.1, 0.62)], 0.035, m["copper"], 0.1, m["steel"])
        cylinder("bucket", 0.11, 0.18, (0.98, 1.02, 0.56), m["steel"], vertices=16)
        cylinder("bucket-water", 0.09, 0.01, (0.98, 1.02, 0.655), m["water"], vertices=16)
        rod("spade-handle", (-1.12, -1.0, 0.5), (-1.2, -1.22, 1.05), 0.018, m["wood"], 8)
        box("spade-blade", (0.14, 0.03, 0.2), (-1.1, -0.97, 0.52), m["steel"], 0.01, rotation=(rad(-20), 0, 0))
        box("panel", (0.6, 0.05, 0.26), (0.8, -1.39, 0.25), m["dark"], 0.02)
        box("screen", (0.34, 0.03, 0.14), (0.72, -1.42, 0.26), m["screen"], 0.01)
        for k, light in enumerate(("led1", "led2")):
            box("button", (0.05, 0.04, 0.05), (1.0, -1.42, 0.2 + k * 0.1), m[light], 0.008)


        # water fanning out from the sprinkler
        for sx in (-1, 1):
            jet = cone("jet", 0.16, 0.42, (sx * 1.0, 0, 1.12), m["spray"], vertices=10, rotation=(0, sx * rad(-52), 0))
            parent(jet, arm)
        # a crate of harvested essence, seed sacks, lanterns and drifting wisps
        crate(m, 0.96, -0.9, 0.47, 0.36, 0.18)
        for k in range(6):
            sphere("essence", 0.055, (0.96 + rng.uniform(-0.11, 0.11), -0.9 + rng.uniform(-0.11, 0.11), 0.66 + rng.uniform(0, 0.03)), m["hot"])
        sphere("seed-sack", 0.17, (0.62, 1.1, 0.56), m["sack"], scale=(1, 0.75, 0.6))
        sphere("seed-sack", 0.15, (0.72, 1.05, 0.7), m["sack"], scale=(1, 0.8, 0.5))
        for sx in (-1, 1):
            lamp(m, (sx * 1.3, -1.3, 0.68))
        orbit("wisp", (0.1, 0.0, 1.05), 0.75, 0.035, m["hot"], 1.0, 0.6)
        orbit("wisp", (-0.1, 0.1, 0.85), 0.5, 0.03, m["hot"], -1.0, 3.5)
        orbit("wisp", (0.0, -0.2, 1.2), 0.3, 0.025, m["hot"], 2.0, 2.0)
        valve(m, (-0.5, 0.65, 0.64), 0.055)
        gauge(m, (-0.95, 0.7, 0.9), 0.06, needle=1.2)
        nameplate(m, (0.4, -1.375, 0.25), 0.16)

    # ---------------------------------------------------------------- storage controller (4x4)
    def build_controller(m):
        """A small data centre: four server racks with blinking units around a glowing core, raised floor
        tiles, cable trays, cooling fans and an air handler."""
        top = base_block(m, 0.3, size=3.62)
        F = -1.81
        rng = random.Random(2)
        plates(m, -1.62, 1.62, -1.62, 1.62, top, 6, 6, "dark")
        front_panel(m, -1.1, 0.38, y=F, width=0.8)
        louvres(m, 0.9, 0.38, 1.0, 0.16, F, 4)
        leds = {"led1": [], "led2": [], "led3": []}
        dark_bits, handles = [], []
        for sx in (-1, 1):
            for sy in (-1, 1):
                height = 1.25 if sy > 0 else 0.9
                x, y = sx * 0.95, sy * 0.95
                box("rack", (1.25, 1.25, height), (x, y, top + height / 2), m["dark"], 0.04)
                box("rack-top", (1.05, 1.05, 0.04), (x, y, top + height + 0.01), m["steel"], 0.01)
                bolts("rack-bolts", [(x + bx * 0.47, y + by * 0.47, top + height + 0.035) for bx in (-1, 1) for by in (-1, 1)],
                      m["tooth"], 0.025, 0.02)
                for k in range(int(height / 0.14) - 1):
                    z = top + 0.14 + k * 0.14
                    if sx < 0 and sy < 0 and k >= 3:
                        continue   # the tape unit sits here
                    dark_bits.append(((x, y - 0.63, z), (1.05, 0.03, 0.095)))
                    for led in range(4):
                        leds[rng.choice(("led1", "led2", "led2", "led3"))].append(((x - 0.42 + led * 0.09, y - 0.647, z), (0.045, 0.03, 0.04)))
                    handles.append(((x + 0.27, y - 0.647, z), (0.34, 0.03, 0.022)))
                    handles.append(((x + 0.48, y - 0.647, z), (0.03, 0.03, 0.07)))
                box("rack-strip", (0.05, 1.27, 0.05), (x + sx * 0.6, y, top + height - 0.1), m["accent"], 0.01)
                if sy > 0:
                    cylinder("fan-well", 0.38, 0.03, (x, y, top + height + 0.03), m["black"])
                    fan("fan", 0.36, (x, y, top + height + 0.07), m)
                    torus("fan-ring", 0.4, 0.04, (x, y, top + height + 0.05), m["accent"])
                    grille("fan-grille", (x, y, top + height + 0.13), 0.38, m, 5)
                else:
                    grate("rack-vent", (x - 0.12, y + 0.12, top + height + 0.035), (0.7, 0.66), m, 6)
                    box("patch-panel", (0.2, 0.7, 0.05), (x + 0.38, y + 0.1, top + height + 0.04), m["casing"], 0.01)
                    leds["led2"].append(((x + 0.38, y - 0.12, top + height + 0.07), (0.1, 0.06, 0.02)))
                    leds["led1"].append(((x + 0.38, y + 0.02, top + height + 0.07), (0.1, 0.06, 0.02)))
        cubes("rack-units", dark_bits, m["black"])
        cubes("rack-handles", handles, m["steel"])
        for name, items in leds.items():
            cubes(name, items, m[name])
        # the core
        cylinder("core-base", 0.36, 0.1, (0, 0, top + 0.05), m["dark"], bevel=0.02)
        cylinder("core", 0.24, 1.5, (0, 0, top + 0.75), m["glass"])
        cylinder("core-light", 0.12, 1.44, (0, 0, top + 0.75), m["hot"])
        for z in (0.2, 0.6, 1.0, 1.4):
            torus("core-ring", 0.26, 0.04, (0, 0, top + z), m["accent"])
        sphere("core-cap", 0.2, (0, 0, top + 1.55), m["accent"])
        shuttle = torus("core-shuttle", 0.3, 0.035, (0, 0, top + 0.3), m["brass"])
        bob(shuttle, 2, 1.0)
        # cable trays with bundled cables, running between the racks
        for sx in (-1, 1):
            box("cable-tray", (0.2, 3.0, 0.05), (sx * 0.2, 0, top + 0.05), m["steel"], 0.01)
            for k, colour in enumerate(("cable-blue", "cable-yellow", "rubber")):
                pipe("cable", [(sx * (0.14 + k * 0.06), -1.45, top + 0.1), (sx * (0.14 + k * 0.06), 1.45, top + 0.1)], 0.022, m[colour])
        box("cable-tray", (3.0, 0.2, 0.05), (0, 0, top + 0.06), m["steel"], 0.01)
        for k, colour in enumerate(("cable-yellow", "cable-blue")):
            pipe("cable", [(-1.45, -0.05 + k * 0.1, top + 0.11), (1.45, -0.05 + k * 0.1, top + 0.11)], 0.022, m[colour])
        for sx in (-1, 1):
            cable("patch", (sx * 0.4, 0.5, top + 1.2), (sx * 0.4, -0.5, top + 0.86), m["cable-blue"], 0.08, 0.018)
            cable("patch", (sx * 0.5, 0.45, top + 1.2), (sx * 0.55, -0.45, top + 0.86), m["cable-yellow"], 0.12, 0.018)
        # air handler on the front edge
        box("air-handler", (0.9, 0.3, 0.3), (0.9, -1.62, top + 0.16), m["casing"], 0.03)
        for k in range(7):
            box("air-fin", (0.03, 0.26, 0.04), (0.6 + k * 0.1, -1.62, top + 0.32), m["dark"], 0.004)
        pipe("coolant", [(0.4, -1.62, top + 0.12), (0.05, -1.62, top + 0.12), (0.05, -1.5, top + 0.12)], 0.035, m["copper"], 0.08, m["steel"])
        lamp(m, (-1.58, F - 0.1, top - 0.08))
        lamp(m, (1.58, F - 0.1, top - 0.08))


        # tape unit: two reels turning on the front left rack
        box("tape-panel", (1.05, 0.03, 0.27), (-0.95, -1.58, top + 0.63), m["casing"], 0.008)
        for index, x in enumerate((-1.2, -0.7)):
            wheel("reel", (x, -1.61, top + 0.63), 0.105, m, rim=0.022, bars=3, steps=(1 if index else -1), rim_mat="white")
        box("tape-head", (0.12, 0.04, 0.08), (-0.95, -1.6, top + 0.55), m["dark"], 0.008)
        cubes("tape-lights", [((-0.95 + dx, -1.6, top + 0.71), (0.04, 0.03, 0.03)) for dx in (-0.06, 0.0, 0.06)], m["led2"])
        # overhead cable ladders between the back and front racks
        for sx in (-1, 1):
            for x in (0.34, 0.62):
                rod("ladder-rail", (sx * x, 0.42, top + 1.27), (sx * x, -0.42, top + 0.93), 0.014, m["steel"], 6)
            for k in range(6):
                t = (k + 0.5) / 6
                rod("ladder-rung", (sx * 0.34, 0.42 - 0.84 * t, top + 1.27 - 0.34 * t), (sx * 0.62, 0.42 - 0.84 * t, top + 1.27 - 0.34 * t),
                    0.01, m["steel"], 6)
        # motes circling the core, a coolant ring at its foot
        orbit("mote", (0, 0, top + 0.65), 0.4, 0.04, m["hot"], 1.0)
        orbit("mote", (0, 0, top + 1.15), 0.36, 0.035, m["hot"], -1.0, 2.0)
        torus("core-coolant", 0.46, 0.03, (0, 0, top + 0.05), m["copper"])
        # aerial mast at the back, operator console at the front
        rod("mast", (0, 1.66, top), (0, 1.66, top + 1.65), 0.025, m["steel"], 8)
        for z, width in ((1.2, 0.36), (1.4, 0.26), (1.55, 0.16)):
            rod("mast-bar", (-width / 2, 1.66, top + z), (width / 2, 1.66, top + z), 0.012, m["steel"], 6)
        sphere("mast-light", 0.035, (0, 1.66, top + 1.68), m["led3"])
        box("desk", (0.6, 0.2, 0.14), (-1.0, -1.69, top + 0.07), m["dark"], 0.02)
        box("desk-screen", (0.3, 0.16, 0.02), (-1.1, -1.69, top + 0.155), m["screen"], 0.004, rotation=(rad(20), 0, 0))
        cubes("desk-keys", [((-0.86 + k * 0.045, -1.71 + row * 0.045, top + 0.148), (0.03, 0.03, 0.012)) for k in range(4) for row in range(2)],
              m["casing"])
        box("deck-stripe", (1.2, 0.05, 0.02), (-0.1, -1.775, top + 0.012), m["hazard"], 0.004)
        cubes("unit-tags", [((sx * 0.95 + 0.02, sy * 0.95 - 0.647, top + 0.14 + k * 0.14), (0.07, 0.03, 0.035))
                            for sx in (-1, 1) for sy in (-1, 1) for k in range(3)], m["white"])

    # ---------------------------------------------------------------- storage interface (1x1)
    def build_interface(m):
        """A terminal: a bolted pedestal with a tilted screen, a keyboard and an aerial."""
        box("base", (0.8, 0.8, 0.14), (0, 0, 0.07), m["dark"], 0.03)
        bolts("base-bolts", [(sx * 0.33, sy * 0.33, 0.145) for sx in (-1, 1) for sy in (-1, 1)], m["steel"], 0.03, 0.02)
        box("pedestal", (0.5, 0.4, 0.4), (0, 0.1, 0.33), m["casing"], 0.04)
        box("console", (0.74, 0.5, 0.1), (0, -0.05, 0.6), m["dark"], 0.02, rotation=(rad(35), 0, 0))
        box("screen-rim", (0.64, 0.42, 0.03), (0, -0.08, 0.645), m["accent"], 0.01, rotation=(rad(35), 0, 0))
        box("screen", (0.56, 0.34, 0.03), (0, -0.09, 0.66), m["screen"], 0.01, rotation=(rad(35), 0, 0))
        for k, width in enumerate((0.42, 0.3, 0.36)):   # rows of readout on the screen
            box("readout", (width, 0.035, 0.006), (-0.24 + width / 2, -0.1 + (k - 1) * 0.074, 0.676 + (k - 1) * 0.052), m["black"], 0.0,
                rotation=(rad(35), 0, 0))
        box("keys", (0.5, 0.12, 0.03), (0, -0.33, 0.44), m["steel"], 0.01, rotation=(rad(35), 0, 0))
        cubes("key-caps", [((-0.2 + k * 0.08, -0.34, 0.455), (0.05, 0.03, 0.02)) for k in range(6)], m["black"])
        for sx in (-1, 1):
            box("side-light", (0.04, 0.3, 0.2), (sx * 0.27, 0.1, 0.33), m["accent"], 0.01)
        rod("aerial", (0.28, 0.28, 0.5), (0.28, 0.28, 0.98), 0.012, m["steel"], 6)
        sphere("aerial-tip", 0.03, (0.28, 0.28, 0.99), m["led1"])
        cable("lead", (-0.2, 0.3, 0.3), (-0.34, 0.34, 0.14), m["rubber"], 0.02, 0.018)


        cubes("key-caps", [((-0.2 + k * 0.08, -0.377, 0.429), (0.05, 0.03, 0.02)) for k in range(6)], m["black"])
        cubes("base-lights", [((0.24, -0.405, 0.08), (0.05, 0.02, 0.04))], m["led2"])
        cubes("base-lights", [((0.32, -0.405, 0.08), (0.05, 0.02, 0.04))], m["led3"])
        box("card-slot", (0.22, 0.02, 0.025), (-0.18, -0.405, 0.08), m["black"], 0)
        rod("aerial", (0.2, 0.3, 0.5), (0.2, 0.3, 0.78), 0.01, m["steel"], 6)
        cylinder("dish", 0.06, 0.015, (0.2, 0.3, 0.79), m["white"], vertices=12, rotation=(rad(35), 0, 0))
        for sx in (-1, 1):
            rod("grip", (sx * 0.39, -0.2, 0.52), (sx * 0.39, 0.06, 0.7), 0.014, m["steel"], 6)

    # ---------------------------------------------------------------- request monitor (1x1)
    def build_request_monitor(m):
        """An upright display on a post: a list of missing items, each flagged by a warning light,
        under a blinking beacon."""
        tilt = (rad(-12), 0, 0)
        box("base", (0.8, 0.8, 0.12), (0, 0, 0.06), m["dark"], 0.03)
        bolts("base-bolts", [(sx * 0.33, sy * 0.33, 0.125) for sx in (-1, 1) for sy in (-1, 1)], m["steel"], 0.03, 0.02)
        box("plinth", (0.46, 0.36, 0.14), (0, 0.06, 0.19), m["casing"], 0.03)
        box("post", (0.16, 0.14, 0.36), (0, 0.1, 0.42), m["dark"], 0.02)
        box("housing", (0.76, 0.16, 0.56), (0, 0.04, 0.84), m["casing"], 0.04, rotation=tilt)
        box("bezel", (0.7, 0.03, 0.5), (0, -0.045, 0.84), m["accent"], 0.012, rotation=tilt)
        box("screen", (0.62, 0.03, 0.42), (0, -0.055, 0.845), m["screen"], 0.01, rotation=tilt)
        # rows of the list: an item square, a bar of text and a warning light each
        rows = 4
        for k in range(rows):
            z = 0.99 - k * 0.095
            y = -0.075 + (z - 0.84) * math.tan(rad(12))   # the screen leans back
            box("row-icon", (0.06, 0.008, 0.06), (-0.24, y, z), m["black"], 0.0, rotation=tilt)
            box("row-text", (0.26 - (k % 2) * 0.07, 0.008, 0.028), (-0.04 - (k % 2) * 0.035, y, z), m["black"], 0.0, rotation=tilt)
            box("row-flag", (0.05, 0.012, 0.05), (0.23, y, z), m["led1"], 0.0, rotation=tilt)
        box("title-bar", (0.56, 0.008, 0.03), (0, -0.075 + 0.2 * math.tan(rad(12)), 1.04), m["led2"], 0.0, rotation=tilt)
        for sx in (-1, 1):
            box("side-rail", (0.04, 0.12, 0.5), (sx * 0.38, 0.05, 0.84), m["steel"], 0.01, rotation=tilt)
        beacon(m, (0.26, 0.1, 1.12))
        cable("lead", (0.0, 0.17, 0.3), (0.3, 0.4, 0.12), m["rubber"], 0.02, 0.018)

    # ---------------------------------------------------------------- disk drive (1x1)
    def build_disk_drive(m):
        """A rack cabinet with four disk bays, each with a handle and status lights, and a vented top."""
        box("base", (0.84, 0.8, 0.1), (0, 0, 0.05), m["dark"], 0.02)
        box("cabinet", (0.78, 0.72, 0.84), (0, 0, 0.5), m["casing"], 0.04)
        for k in range(4):
            z = 0.2 + k * 0.19
            box("bay", (0.6, 0.03, 0.13), (-0.04, -0.365, z), m["black"], 0.005)
            box("bay-handle", (0.2, 0.03, 0.03), (-0.14, -0.38, z), m["steel"], 0.0)
            box("bay-led", (0.05, 0.03, 0.05), (0.32, -0.375, z + 0.03), m["led1" if k != 1 else "led2"], 0.0)
            box("bay-tag", (0.05, 0.03, 0.04), (0.32, -0.375, z - 0.035), m["accent"], 0.0)
        box("top-strip", (0.7, 0.06, 0.03), (0, -0.28, 0.93), m["accent"], 0.01)
        for k in range(4):
            box("vent", (0.5, 0.05, 0.02), (0, -0.1 + k * 0.11, 0.925), m["black"], 0.0)
        bolts("top-bolts", [(sx * 0.33, sy * 0.3, 0.925) for sx in (-1, 1) for sy in (-1, 1)], m["steel"], 0.022, 0.02)
        bolts("front-bolts", [(sx * 0.35, -0.365, 0.1 + sz * 0.78) for sx in (-1, 1) for sz in (0, 1)], m["steel"], 0.016, 0.02, axis=1)


        box("disk", (0.56, 0.1, 0.09), (-0.04, -0.4, 0.58), m["steel"], 0.01)
        box("disk-label", (0.2, 0.02, 0.05), (-0.14, -0.452, 0.58), m["white"], 0)
        cubes("bay-activity", [((0.25, -0.375, 0.23 + k * 0.19), (0.04, 0.03, 0.04)) for k in range(4)], m["led3"])
        box("label-strip", (0.3, 0.02, 0.04), (-0.12, -0.365, 0.885), m["white"], 0)
        for sx in (-1, 1):
            rod("handle", (sx * 0.4, -0.2, 0.55), (sx * 0.4, 0.2, 0.55), 0.014, m["steel"], 6)
        cable("lead", (0.2, 0.37, 0.3), (0.34, 0.41, 0.0), m["rubber"], 0.02, 0.018)

    # ---------------------------------------------------------------- importer / exporter (1x1, four facings)
    def build_port(m, outward):
        """A low bolted block with a ribbed nozzle on the side it faces (+Y here); chevrons show the flow."""
        box("block", (0.8, 0.8, 0.28), (0, -0.04, 0.14), m["casing"], 0.05)
        box("plate", (0.6, 0.6, 0.03), (0, -0.04, 0.285), m["black"], 0.01)
        bolts("plate-bolts", [(sx * 0.34, -0.04 + sy * 0.34, 0.29) for sx in (-1, 1) for sy in (-1, 1)], m["steel"], 0.028, 0.02)
        box("nozzle", (0.34, 0.26, 0.2), (0, 0.42, 0.14), m["steel"], 0.03)
        for k in range(2):
            box("nozzle-rib", (0.37, 0.03, 0.23), (0, 0.36 + k * 0.07, 0.14), m["dark"], 0.008)
        box("flange", (0.42, 0.06, 0.26), (0, 0.5, 0.14), m["accent"], 0.02)
        for k in range(2):
            y = -0.2 + k * 0.24
            for sx in (-1, 1):
                angle = rad(45) * sx * (-1 if outward else 1)
                box("chevron", (0.26, 0.07, 0.04), (sx * 0.085, y + 0.04, 0.31), m["accent"], 0.01, rotation=(0, 0, angle))
        box("status", (0.08, 0.08, 0.03), (0.26, -0.3, 0.3), m["led1"], 0.008)


        bolts("flange-bolts", [(sx * 0.16, 0.535, 0.14 + sz * 0.09) for sx in (-1, 1) for sz in (-1, 1)], m["steel"], 0.018, 0.015, axis=1)
        box("nozzle-band", (0.36, 0.035, 0.22), (0, 0.3, 0.14), m["hazard-plain"], 0.006)
        box("status", (0.08, 0.08, 0.03), (0.26, -0.18, 0.3), m["led2"], 0.008)
        rod("grip", (-0.34, -0.32, 0.31), (-0.34, 0.2, 0.31), 0.014, m["steel"], 6)

    # ---------------------------------------------------------------- energizing orb (Powah, 3x3)
    def build_energizing_orb(m):
        """A glass sphere held up by four claws over an octagonal plinth. Inside, a crystal core spins in two
        gimbal rings and throws arcs at the glass; a copper-wound emitter under the sphere feeds it."""
        rng = random.Random(7)
        eighth = math.pi / 8
        cylinder("plinth", 1.4, 0.2, (0, 0, 0.1), m["dark"], vertices=8, rotation=(0, 0, eighth), bevel=0.03)
        cylinder("plinth-top", 1.18, 0.16, (0, 0, 0.28), m["casing"], vertices=8, rotation=(0, 0, eighth), bevel=0.03)
        torus("trim", 1.02, 0.035, (0, 0, 0.37), m["accent"])
        bolts("plinth-bolts", ring_points((0, 0, 0.205), 1.3, 16, start=eighth), m["steel"], 0.03, 0.02)
        for k in range(8):   # vents round the plinth's sides
            angle = 2 * math.pi * k / 8 + 2 * eighth
            box("vent", (0.36, 0.04, 0.07), (math.cos(angle) * 1.31, math.sin(angle) * 1.31, 0.1), m["black"], 0.0,
                rotation=(0, 0, angle + math.pi / 2))
        # emitter: a steel drum wound with copper, a lens on top
        cylinder("emitter", 0.42, 0.34, (0, 0, 0.52), m["steel"], bevel=0.02)
        for k in range(3):
            torus("coil", 0.44, 0.032, (0, 0, 0.42 + k * 0.08), m["copper"])
        cylinder("emitter-cap", 0.34, 0.06, (0, 0, 0.72), m["dark"], bevel=0.015)
        cylinder("lens", 0.24, 0.04, (0, 0, 0.76), m["hot"])
        bolts("emitter-bolts", ring_points((0, 0, 0.755), 0.3, 8), m["brass"], 0.02, 0.015)
        # the sphere and the claws that hold it at its widest. The game's view stretches height, so the
        # glass is a little flattened to read as round on screen.
        centre, radius, flat = Vector((0, 0, 1.5)), 0.86, 0.8

        def on_glass(direction, gap=0.02):
            d = direction.normalized()
            return centre + d * (1 / math.sqrt((d.x ** 2 + d.y ** 2) / radius ** 2 + d.z ** 2 / (radius * flat) ** 2) + gap)

        glass = material("glass-orb", (0.75, 0.7, 0.95), 0.0, 0.03)
        # clear where you look straight through it, more solid towards the rim so the outline reads
        facing = glass.node_tree.nodes.new("ShaderNodeLayerWeight")
        facing.inputs["Blend"].default_value = 0.35
        glass.node_tree.links.new(n_remap(glass.node_tree, facing.outputs["Facing"], 0.1, 0.55, 0.2, 1.0),
                                  glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"])
        for k in range(4):
            angle = math.pi / 4 + math.pi / 2 * k
            out = Vector((math.cos(angle), math.sin(angle), 0))
            foot = out * 1.0 + Vector((0, 0, 0.36))
            tip = on_glass(out * 0.88 + Vector((0, 0, 0.42)))
            pipe("claw", [foot, out * 1.22 + Vector((0, 0, 0.95)), out * 1.02 + Vector((0, 0, 1.6)), tip], 0.06, m["steel"],
                 bend=0.25)
            cylinder("claw-foot", 0.13, 0.1, tuple(foot + Vector((0, 0, 0.03))), m["dark"], vertices=6, bevel=0.01)
            sphere("claw-knuckle", 0.085, tuple(out * 1.17 + Vector((0, 0, 1.1))), m["brass"])
            sphere("claw-tip", 0.06, tuple(tip), m["brass"])
            box("claw-gem", (0.09, 0.09, 0.09), tuple(foot + Vector((0, 0, 0.12))), m["accent"], 0.01, rotation=(rad(45), rad(35), angle))
        sphere("glass", radius, tuple(centre), glass, scale=(1, 1, flat))
        band = on_glass(Vector((1, 0, -1.1)), 0.0)
        torus("glass-band", band.x, 0.022, (0, 0, band.z), m["brass"])
        # core: a faceted crystal turning inside two gimbal rings, all seen through the glass
        core = pivot("core", tuple(centre))
        top_half = cone("core-top", 0.22, 0.28, tuple(centre + Vector((0, 0, 0.14))), m["hot"], vertices=6)
        bottom_half = cone("core-bottom", 0.22, 0.28, tuple(centre - Vector((0, 0, 0.14))), m["hot"], vertices=6,
                           rotation=(math.pi, 0, 0))
        for part in (top_half, bottom_half):
            parent(part, core)
        spin(core, 2, 1 / 6)
        outer = pivot("ring-outer", tuple(centre))
        parent(torus("gimbal", 0.6, 0.022, tuple(centre), m["brass"], rotation=(rad(90), 0, 0)), outer)
        spin(outer, 2, 1 / 2)
        inner = pivot("ring-inner", tuple(centre))
        parent(torus("gimbal", 0.46, 0.018, tuple(centre), m["tooth"], rotation=(0, rad(90), 0)), inner)
        spin(inner, 2, -1 / 2)
        rod("spindle", tuple(centre - Vector((0, 0, radius * flat))), tuple(centre - Vector((0, 0, 0.32))), 0.022, m["steel"], 8)
        # arcs from the core to the inside of the glass, seen only in the glow sheet
        for k, frames in enumerate(((2, 3), (7,), (11, 12), (16, 17), (21,), (25, 26), (29, 30))):
            direction = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 0.8))).normalized()
            start, end = centre + direction * 0.24, on_glass(direction, -0.04)
            points = [start] + [start.lerp(end, t) + Vector([rng.uniform(-0.06, 0.06) for _ in range(3)]) for t in (0.3, 0.6)] + [end]
            flash(pipe("arc", points, 0.012, m["spark"], bend=0.01), lambda f, frames=frames: f in frames)
        pivot("anchor", tuple(centre))   # where the rods' beams land (printed after lowering)

    # ---------------------------------------------------------------- energizing rod (Powah, 1x1)
    def build_energizing_rod(m):
        """A coil housing on a bolted plate, a dielectric shaft through ceramic insulators, and a faceted
        crystal held in a three-pronged claw. The crystal is the accent part: tinted per tier in Lua."""
        box("plate", (0.66, 0.66, 0.07), (0, 0, 0.035), m["dark"], 0.02)
        bolts("plate-bolts", [(sx * 0.26, sy * 0.26, 0.075) for sx in (-1, 1) for sy in (-1, 1)], m["steel"], 0.025, 0.02)
        cylinder("housing", 0.19, 0.26, (0, 0, 0.2), m["casing"], bevel=0.015)
        for k in range(3):
            torus("coil", 0.2, 0.022, (0, 0, 0.12 + k * 0.06), m["copper"])
        torus("housing-band", 0.18, 0.02, (0, 0, 0.33), m["accent"])
        cylinder("shaft", 0.05, 0.92, (0, 0, 0.78), m["dark"], vertices=16)
        for k in range(4):
            z = 0.46 + k * 0.16
            cylinder("insulator", 0.12 - k * 0.012, 0.035, (0, 0, z), m["white"], bevel=0.012)
            cylinder("insulator-neck", 0.07, 0.05, (0, 0, z + 0.04), m["white"], vertices=16)
        cylinder("collar", 0.085, 0.08, (0, 0, 1.25), m["steel"], bevel=0.01)
        top = Vector((0, 0, 1.55))
        for k in range(3):
            angle = 2 * math.pi * k / 3 + 0.3
            out = Vector((math.cos(angle), math.sin(angle), 0))
            pipe("prong", [out * 0.07 + Vector((0, 0, 1.26)), out * 0.2 + Vector((0, 0, 1.4)), out * 0.13 + Vector((0, 0, 1.56))],
                 0.02, m["brass"], bend=0.07)
        cone("crystal-top", 0.17, 0.3, tuple(top + Vector((0, 0, 0.15))), m["accent"], vertices=4, rotation=(0, 0, rad(20)))
        cone("crystal-bottom", 0.17, 0.22, tuple(top - Vector((0, 0, 0.11))), m["accent"], vertices=4, rotation=(math.pi, 0, rad(-20)))
        pivot("anchor", tuple(top))   # where the beam leaves (printed after lowering)

    BUILDERS = {"energizing-orb": build_energizing_orb, "energizing-rod": build_energizing_rod,
                "farm": build_farm, "controller": build_controller, "interface": build_interface,
                "disk-drive": build_disk_drive, "request-monitor": build_request_monitor, "importer": lambda m: build_port(m, False),
                "exporter": lambda m: build_port(m, True),
                "crusher": build_crusher, "smelter": build_smelter, "infuser": build_infuser, "washer": build_washer,
                "crystallizer": build_crystallizer, "injector": build_injector, "dissolver": build_dissolver}

    # ---------------------------------------------------------------- scene
    # ---------------------------------------------------------------- lowering
    def fcurves_of(obj):
        data = obj.animation_data
        action = data and data.action
        if not action:
            return []
        try:
            from bpy_extras import anim_utils
            bag = anim_utils.action_get_channelbag_for_slot(action, data.action_slot)
            return list(bag.fcurves) if bag else []
        except Exception:
            return list(getattr(action, "fcurves", []))

    def lower(name, spec, scene, camera):
        """Squash the finished model vertically so its sprite rises only a little above the tiles it
        stands on, as the game's own machines do. Static parts are squashed in place. Parts that turn
        or must stay round (wheels, gears, balls, anything animated) are moved down and shrunk evenly
        instead, so they keep their shape."""
        half = spec.get("tiles", 3) / 2
        limit = half + spec.get("rise", 0.45)   # how far up the screen the sprite may reach, in tiles
        scene.frame_set(1)
        factor = 1.0
        for obj in scene.objects:
            if obj.type != "MESH":
                continue
            matrix = world_matrix(obj)
            for vertex in obj.data.vertices:
                point = matrix @ vertex.co
                if point.z > 0.15 and point.y + point.z > limit:
                    factor = min(factor, max(0.0, limit - point.y) / point.z)
        factor = max(spec.get("min_squash", 0.4), factor)
        print(f"IMF lower {name}: height x{factor:.2f}")
        if factor > 0.98:
            return
        even = factor ** 0.5
        identity = Matrix.Identity(4)
        for obj in list(scene.objects):
            if obj.parent is not None or obj.type in ("CAMERA",) or obj is camera:
                continue
            if obj.type == "LIGHT":
                if obj.data.type != "SUN":
                    obj.location.z *= factor
                continue
            curves = fcurves_of(obj)
            rigid = obj.type == "EMPTY" or bool(obj.children) or bool(curves) or bool(obj.get("round"))
            if obj.type == "MESH" and not rigid:
                obj.data = obj.data.copy()
                obj.data.transform(obj.matrix_basis)
                obj.matrix_basis = identity
                for vertex in obj.data.vertices:
                    vertex.co.z *= factor
                obj.data.update()
            elif obj.type == "CURVE" and not rigid:
                matrix = obj.matrix_basis.copy()
                obj.data = obj.data.copy()
                for spline in obj.data.splines:
                    for point in spline.points:
                        world = matrix @ Vector(point.co[:3])
                        point.co = (world.x, world.y, world.z * factor, point.co[3])
                    for point in spline.bezier_points:
                        for attribute in ("co", "handle_left", "handle_right"):
                            world = matrix @ getattr(point, attribute)
                            setattr(point, attribute, (world.x, world.y, world.z * factor))
                obj.matrix_basis = identity
            else:
                obj.location.z *= factor
                obj.scale = [value * even for value in obj.scale]
                for curve in curves:
                    scale = factor if (curve.data_path == "location" and curve.array_index == 2) else \
                        even if curve.data_path in ("scale", "location") else None
                    if scale is None:
                        continue
                    for key in curve.keyframe_points:
                        key.co.y *= scale
                        key.handle_left.y *= scale
                        key.handle_right.y *= scale
                    curve.update()
        camera.location = Vector((0, 0, spec["target_z"] * factor)) + Vector((0, -20, 20))

    def setup_scene(spec, preview):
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
            gpus = [d for d in prefs.devices if d.type == device_type]
            if gpus:
                for device in prefs.devices:
                    device.use = device.type == device_type
                scene.cycles.device = "GPU"
                break
        print("IMF render device:", scene.cycles.device,
              ", ".join(d.name for d in prefs.devices if d.use) if scene.cycles.device == "GPU" else "")
        scene.cycles.samples = 24 if preview else BODY_SAMPLES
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
        FRAMES = spec.get("frames", DEFAULT_FRAMES)
        scene.frame_start, scene.frame_end = 1, FRAMES
        bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
        bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backups next to the models

        world = bpy.data.worlds.new("world")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.72, 0.8, 0.95, 1)
        world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.42
        scene.world = world

        camera_data = bpy.data.cameras.new("camera")
        camera_data.type = "ORTHO"
        camera_data.ortho_scale = width
        camera = bpy.data.objects.new("camera", camera_data)
        scene.collection.objects.link(camera)
        target = Vector((0, 0, spec["target_z"]))
        camera.location = target + Vector((0, -20, 20))
        camera.rotation_euler = (rad(45), 0, 0)
        scene.camera = camera

        sun_data = bpy.data.lights.new("sun", "SUN")
        sun_data.energy = 3.0
        sun_data.color = (1.0, 0.95, 0.86)
        sun_data.angle = rad(8)
        sun = bpy.data.objects.new("sun", sun_data)
        scene.collection.objects.link(sun)
        # light from the upper left front, so shadows fall to the right like the base game's
        sun.rotation_euler = (rad(14), rad(-46), 0)
        return scene

    def render_machine(name, frames_dir, preview):
        spec = MACHINES[name]
        scene = setup_scene(spec, preview)
        hot = spec.get("hot")
        led = spec.get("led", (0.35, 1.0, 0.45))
        screen = (0.25, 0.9, 1.0)

        def accent(material_name, color):
            if spec.get("clean_accent"):
                return material(material_name, color, 0.0, 0.12)
            return worn(material(material_name, color, 0.2, 0.5), grime=0.3, rust=0.12, chips=0.5, chip_color=(0.3, 0.3, 0.3))

        m = {
            "casing": worn(material("casing", (0.46, 0.46, 0.45), 0.4, 0.5), rust=0.32, chips=0.45),
            "dark": worn(material("dark", (0.12, 0.125, 0.14), 0.6, 0.6), rust=0.3, chip_color=(0.42, 0.41, 0.4)),
            "steel": worn(material("steel", (0.34, 0.35, 0.37), 0.9, 0.42), 30, rust=0.25),
            "tooth": worn(material("tooth", (0.55, 0.54, 0.5), 0.95, 0.36), 40, grime=0.25, rust=0.12),
            "rust": worn(material("rust", (0.24, 0.17, 0.13), 0.5, 0.7), 24, grime=0.5, rust=0.75),
            "copper": worn(material("copper", (0.62, 0.3, 0.14), 0.95, 0.38), 30, grime=0.35, rust=0.0, chips=0.3,
                           chip_color=(0.85, 0.5, 0.3)),
            "brass": worn(material("brass", (0.62, 0.46, 0.18), 0.95, 0.4), 30, grime=0.3, rust=0.0, chips=0.3,
                          chip_color=(0.85, 0.7, 0.4)),
            "brick": worn(material("brick", (0.32, 0.14, 0.09), 0.0, 0.9), 30, grime=0.55, rust=0.0, chips=0.2),
            "rock": worn(material("rock", (0.2, 0.18, 0.16), 0.1, 0.85), 30, grime=0.3, rust=0.1, chips=0.0),
            "rubber": material("rubber", (0.025, 0.025, 0.03), 0.0, 0.6),
            "cable-blue": material("cable-blue", (0.05, 0.16, 0.42), 0.0, 0.5),
            "cable-yellow": material("cable-yellow", (0.55, 0.38, 0.04), 0.0, 0.5),
            "hazard": striped("hazard", (0.75, 0.52, 0.04), (0.03, 0.03, 0.03)),
            "hazard-plain": worn(material("hazard-plain", (0.7, 0.5, 0.05), 0.2, 0.5), rust=0.2),
            "dial": material("dial", (0.75, 0.73, 0.66), 0.0, 0.4),
            "red": worn(material("red", (0.5, 0.05, 0.03), 0.2, 0.45), grime=0.3, rust=0.1, chips=0.4),
            "black": material("black", (0.015, 0.015, 0.02), 0.0, 0.9),
            "glass": glass_material(),
            "fluid": material("fluid", (0.012, 0.03, 0.035), 0.0, 0.08),
            "water": water_material(),
            "accent": accent("accent", (0.5, 0.5, 0.5)),
            "oil": material("oil", (0.012, 0.01, 0.008), 0.0, 0.08),
            "white": worn(material("white", (0.68, 0.68, 0.65), 0.0, 0.55), grime=0.35, rust=0.15, chips=0.3),
            "foam": material("foam", (0.8, 0.86, 0.88), 0.0, 0.9),
            "spray": material("spray", (0.75, 0.9, 0.95), 0.0, 0.2),
            "sack": worn(material("sack", (0.4, 0.31, 0.19), 0.0, 0.95), 40, grime=0.4, rust=0.0, chips=0.0),
            # sparks are invisible in the body render and only show in the glow sheet
            "spark": material("spark", (0, 0, 0), 0.0, 0.5),
            "wood": worn(material("wood", (0.3, 0.18, 0.09), 0.0, 0.75), 20, grime=0.5, rust=0.0, chips=0.25, chip_color=(0.5, 0.36, 0.2)),
            "soil": worn(material("soil", (0.085, 0.052, 0.033), 0.0, 0.95), 50, grime=0.5, rust=0.0, chips=0.0),
            "leaf": worn(material("leaf", (0.055, 0.17, 0.04), 0.0, 0.6), 40, grime=0.2, rust=0.0, chips=0.0),
            # Lit parts are dull in the body render; the glow sheet adds their light while the machine works.
            "hot": material("hot", tuple(0.14 + 0.2 * c for c in hot) if hot else (0.2, 0.2, 0.2), 0.2, 0.4),
            "screen": material("screen", (0.02, 0.06, 0.07), 0.0, 0.25, emission=screen, strength=0.12),
            "lamp": material("lamp", (0.5, 0.46, 0.36), 0.0, 0.3),
        }
        for index in (1, 2, 3):
            m[f"led{index}"] = material(f"led{index}", tuple(0.05 + 0.2 * c for c in led), 0.0, 0.35, emission=led, strength=0.1)
        m["spray"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.16
        m["spark"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.0
        BUILDERS[name](m)
        lower(name, spec, scene, scene.camera)
        anchor = scene.objects.get("anchor")
        if anchor:
            # in game, a point at height z over the entity's centre is drawn z tiles up the screen
            print(f"IMF anchor {name}: x {anchor.location.x:.3f} screen offset {anchor.location.y - anchor.location.z:.3f}")
        machine_objects = [o for o in scene.objects if o.type in ("MESH", "CURVE")]

        if not preview:
            # Keep the model itself, so it can be opened and inspected in Blender later.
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

        def render_frames(kind, animated):
            """One still per facing for turntable models; otherwise the animation or just frame 1."""
            if turntable:
                for index, degrees in enumerate(turntable):
                    if preview and index != 2:
                        continue
                    root.rotation_euler = (0, 0, rad(degrees))
                    scene.render.filepath = os.path.join(frames_dir, f"{name}-{kind}-{index + 1:04d}.png")
                    bpy.ops.render.render(write_still=True)
                root.rotation_euler = (0, 0, 0)
            elif animated and not preview:
                scene.render.filepath = os.path.join(frames_dir, f"{name}-{kind}-")
                bpy.ops.render.render(animation=True)
            else:
                scene.frame_set(1)
                scene.render.filepath = os.path.join(frames_dir, f"{name}-{kind}-0001.png")
                bpy.ops.render.render(write_still=True)

        # 1. body
        render_frames("body", True)

        holdout = bpy.data.materials.new("holdout")
        holdout.use_nodes = True
        tree = holdout.node_tree
        tree.nodes.clear()
        out = tree.nodes.new("ShaderNodeOutputMaterial")
        tree.links.new(tree.nodes.new("ShaderNodeHoldout").outputs[0], out.inputs["Surface"])
        original = {(obj.name, index): slot.material for obj in machine_objects for index, slot in enumerate(obj.material_slots)}

        def swap(replacements, others=None):
            """Replace materials by name; the rest become `others`, or stay as they are when it is None."""
            for obj in machine_objects:
                for index, slot in enumerate(obj.material_slots):
                    was = original[(obj.name, index)]
                    slot.material = replacements.get(was.name, others or was)

        sun = bpy.data.objects["sun"]
        background = scene.world.node_tree.nodes["Background"].inputs["Strength"]
        energy, ambient = sun.data.energy, background.default_value

        # 2. glow: the lit parts emitting, and the light they throw on the rest of the machine, with the
        #    sun and sky off. Shown on top of the body while the machine works.
        swap({
            "hot": hot_lit(hot) if hot else m["hot"],
            "screen": material("screen-lit", (0, 0, 0), 0.0, 0.5, emission=screen, strength=1.3),
            "lamp": material("lamp-lit", (0, 0, 0), 0.0, 0.5, emission=(1.0, 0.82, 0.5), strength=5.0),
            "spark": material("spark-lit", (0, 0, 0), 0.0, 0.5, emission=hot or (1, 1, 1), strength=9.0),
            "led1": led_lit("led1-lit", led, lambda f: True),
            "led2": led_lit("led2-lit", led, lambda f: (f // 4) % 2 == 0),
            "led3": led_lit("led3-lit", (1.0, 0.55, 0.1), lambda f: f % 16 < 10),
        })
        sun.data.energy = 0
        background.default_value = 0
        scene.cycles.samples = GLOW_SAMPLES
        render_frames("glow", spec.get("glow") == "anim")
        scene.cycles.samples = BODY_SAMPLES
        sun.data.energy = energy
        background.default_value = ambient
        if preview:
            return

        # 3. accent mask: accent parts lit in white, everything else a holdout (still occludes)
        swap({"accent": accent("accent-white", (0.9, 0.9, 0.9))}, holdout)
        render_frames("mask", False)
        swap({})

        # 4. shadow: only what the machine casts onto the ground
        for obj in machine_objects:
            obj.visible_camera = False
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
        bpy.context.active_object.is_shadow_catcher = True
        scene.frame_set(1)
        scene.render.filepath = os.path.join(frames_dir, f"{name}-shadow.png")
        bpy.ops.render.render(write_still=True)

    if __name__ == "__main__":
        arguments = sys.argv[sys.argv.index("--") + 1:]
        frames_dir, is_preview, names = arguments[0], arguments[1] == "preview", arguments[2:]
        for machine in names:
            render_machine(machine, frames_dir, is_preview)


# ======================================================================================
# Outside Blender: launch the render, then pack sprite sheets
# ======================================================================================
def stretch(image, size):
    from PIL import Image
    return image.convert("RGBA").resize(size, Image.LANCZOS)


def light_layer(image):
    """Turn a render of the machine lit only by its own lamps (on black) into a see-through layer:
    colour at full strength, opacity from brightness, plus a soft halo."""
    import numpy as np
    from PIL import Image, ImageFilter

    data = np.asarray(image.convert("RGBA")).astype(np.float32) / 255
    rgb = data[..., :3] * data[..., 3:4]
    halo = Image.fromarray((rgb * 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(4))
    rgb = np.clip(rgb + 0.35 * np.asarray(halo).astype(np.float32) / 255, 0, 1)
    level = rgb.max(axis=2)
    alpha = np.clip((level - 0.03) / 0.97, 0, 1) ** 0.85
    colour = np.where(level[..., None] > 0, rgb / np.maximum(level[..., None], 1e-4), 0)
    return Image.fromarray((np.dstack([colour, alpha]) * 255).astype(np.uint8), "RGBA")


def pack(name, frames_dir):
    from PIL import Image, ImageFilter

    spec = MACHINES[name]
    width, height = (int(v * PX_PER_TILE) for v in spec["view"])

    def load(path):
        return stretch(Image.open(path), (width, height))

    count = spec.get("frames", DEFAULT_FRAMES)
    frames = [load(frames_dir / f"{name}-body-{index:04d}.png") for index in range(1, count + 1)]
    masks = [load(path) for path in sorted(frames_dir.glob(f"{name}-mask-*.png"))]
    glows = [light_layer(load(path)) for path in sorted(frames_dir.glob(f"{name}-glow-*.png"))]
    shadow = load(frames_dir / f"{name}-shadow.png")

    # crop every sheet to the same box so one shift serves all layers
    box = None
    for image in frames + masks:
        b = image.getbbox()
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    box = (box[0] // 2 * 2, box[1] // 2 * 2, -(-box[2] // 2) * 2, -(-box[3] // 2) * 2)
    w, h = box[2] - box[0], box[3] - box[1]
    columns = spec["columns"]

    def sheet(images, per_row):
        rows = -(-len(images) // per_row)
        result = Image.new("RGBA", (w * min(per_row, len(images)), h * rows))
        for index, image in enumerate(images):
            result.paste(image.crop(box), ((index % per_row) * w, (index // per_row) * h))
        return result

    OUT = out_dir(name)
    OUT.mkdir(parents=True, exist_ok=True)
    sheet(frames, columns).save(OUT / f"{name}.png", optimize=True)
    sheet(masks, len(masks)).save(OUT / f"{name}-mask.png", optimize=True)
    sheet(glows, columns).save(OUT / f"{name}-glow.png", optimize=True)

    alpha = shadow.getchannel("A").point(lambda a: max(0, min(255, int((a - 14) * 1.7))))
    shadow.putalpha(alpha)
    # bounding box of the solid shadow: a min filter drops stray single pixels the denoiser can leave far away
    sbox = alpha.filter(ImageFilter.MinFilter(3)).getbbox() or alpha.getbbox()
    sbox = (max(0, sbox[0] - 2), max(0, sbox[1] - 2), min(alpha.width, sbox[2] + 2), min(alpha.height, sbox[3] + 2))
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
        icons = mod_root(name) / "graphics" / "icons" / "rendered"
        icons.mkdir(parents=True, exist_ok=True)
        square.resize((64, 64), Image.LANCZOS).save(icons / f"{name}{suffix}.png")

    def shift(b):
        # offset of the crop centre from the entity origin, in tiles
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        return round((cx - width / 2) / PX_PER_TILE, 4), round((cy - height / 2) / PX_PER_TILE - spec["target_z"], 4)

    return {"width": w, "height": h, "shift": shift(box), "frames": count, "columns": columns,
            "glow_frames": len(glows), "light": spec.get("hot"),
            "shadow_width": sbox[2] - sbox[0], "shadow_height": sbox[3] - sbox[1], "shadow_shift": shift(sbox)}


def contact_sheet(names, frames_dir):
    """Preview: each machine idle (top) and working (bottom) on a ground-coloured background."""
    from PIL import Image

    tiles = []
    for name in names:
        spec = MACHINES[name]
        index = 3 if spec.get("turntable") else 1
        size = tuple(int(v * PX_PER_TILE * SUPERSAMPLE) for v in spec["view"])
        body = stretch(Image.open(frames_dir / f"{name}-body-{index:04d}.png"), size)
        glow = light_layer(stretch(Image.open(frames_dir / f"{name}-glow-{index:04d}.png"), size))
        box = body.getbbox()
        tiles.append((body.crop(box), Image.alpha_composite(body, glow).crop(box)))
    sheet = Image.new("RGBA", (sum(t[0].width + 16 for t in tiles), max(t[0].height for t in tiles) * 2 + 48), (78, 66, 38, 255))
    x = 8
    for idle, working in tiles:
        sheet.alpha_composite(idle, (x, 16))
        sheet.alpha_composite(working, (x, sheet.height // 2 + 8))
        x += idle.width + 16
    sheet.convert("RGB").save(frames_dir / "preview.png")
    print(frames_dir / "preview.png")


def find_blender():
    """IMF_BLENDER if set, else the newest official build unpacked under ~/.local/opt, else `blender` on the path.

    Distribution packages of Blender usually cannot render on the GPU (no prebuilt Cycles kernels, no OptiX), so an
    official build from blender.org is preferred when one is there."""
    if os.environ.get("IMF_BLENDER"):
        return os.environ["IMF_BLENDER"]
    local = sorted((Path.home() / ".local" / "opt").glob("blender-*/blender"))
    return str(local[-1]) if local else "blender"


def main():
    arguments = sys.argv[1:]
    preview = "--preview" in arguments
    names = [a for a in arguments if a != "--preview"] or list(MACHINES)
    frames_dir = Path(os.environ.get("IMF_FRAMES", "/tmp/imf-frames"))
    frames_dir.mkdir(parents=True, exist_ok=True)
    blender = find_blender()
    print("Blender:", blender)
    subprocess.run([blender, "-b", "--factory-startup", "-P", __file__, "--", str(frames_dir),
                    "preview" if preview else "full", *names], check=True, stdout=open(frames_dir / "blender.log", "w"))
    if preview:
        contact_sheet(names, frames_dir)
        return
    # each mod has its own manifest; machines that were not rendered this run keep the entry they already have
    for out in sorted({out_dir(name) for name in names}):
        manifest = out / "manifest.lua"
        entries = {}
        if manifest.exists():
            for line in manifest.read_text().splitlines():
                if line.startswith('  ["'):
                    entries[line.split('"')[1]] = line
        for name in (n for n in names if out_dir(n) == out):
            info = pack(name, frames_dir)
            light = "{%s, %s, %s}" % info["light"] if info["light"] else "nil"
            entries[name] = (f'  ["{name}"] = {{width = {info["width"]}, height = {info["height"]}, '
                         f'shift = {{{info["shift"][0]}, {info["shift"][1]}}}, frame_count = {info["frames"]}, '
                         f'line_length = {info["columns"]}, glow_frames = {info["glow_frames"]}, light = {light}, '
                         f'shadow_width = {info["shadow_width"]}, shadow_height = {info["shadow_height"]}, '
                         f'shadow_shift = {{{info["shadow_shift"][0]}, {info["shadow_shift"][1]}}}}},')
            print(name, info)
        lines = ["-- Generated by tools/render_machines.py. Sizes and shifts of the rendered machine sprites.", "return", "{"]
        lines += [entries[name] for name in MACHINES if name in entries] + ["}"]
        manifest.write_text("\n".join(lines) + "\n")


if __name__ == "__main__" and not bpy:
    main()

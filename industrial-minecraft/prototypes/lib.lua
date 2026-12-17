-- Shared helpers for building prototypes out of tinted base-game graphics.
local lib = {}

lib.tints =
{
  generator  = {r = 1.00, g = 0.62, b = 0.35},
  macerator  = {r = 0.72, g = 0.78, b = 0.95},
  furnace    = {r = 1.00, g = 0.80, b = 0.55},
  quarry     = {r = 1.00, g = 0.85, b = 0.25},
  solar      = {r = 0.70, g = 0.85, b = 1.00},
  batbox     = {r = 0.85, g = 0.62, b = 0.38},
  washer     = {r = 0.55, g = 0.80, b = 1.00},
  lava_pump  = {r = 0.95, g = 0.50, b = 0.40},
  geothermal = {r = 1.00, g = 0.42, b = 0.30},
  lava       = {r = 1.00, g = 0.45, b = 0.10}
}

local function is_png(name)
  return type(name) == "string" and name:sub(-4) == ".png"
end

-- Recursively tint every sprite definition inside a graphics table, leaving
-- shadows, lights and glow layers alone.
function lib.tint_graphics(t, tint)
  if type(t) ~= "table" then return end
  local is_sprite = is_png(t.filename) or (type(t.filenames) == "table" and is_png(t.filenames[1]))
  if is_sprite and not (t.draw_as_shadow or t.draw_as_light or t.draw_as_glow) then
    t.tint = tint
  end
  for _, v in pairs(t) do
    if type(v) == "table" then lib.tint_graphics(v, tint) end
  end
end

function lib.tinted_icon(path, tint, size)
  return {{icon = path, icon_size = size or 64, tint = tint}}
end

function lib.icon(name)
  return "__industrial-minecraft__/graphics/icons/" .. name .. ".png"
end

---------------------------------------------------------------------------
-- Reworked sprites. tools/reskin.py turns a base sprite sheet into a neutral
-- grey body plus a "-mask" sheet holding the painted parts. Here the body is
-- tinted with a material colour and the mask with an accent (tier) colour.
---------------------------------------------------------------------------
local manifest = require("graphics.manifest")
local OUT = "__industrial-minecraft__/graphics/entity/"

-- Body materials.
lib.material =
{
  iron = {r = 0.80, g = 0.82, b = 0.86},
  dark = {r = 0.38, g = 0.40, b = 0.48},
  mek = {r = 0.94, g = 0.96, b = 1.0},
  wood = {r = 0.80, g = 0.56, b = 0.34},
  basalt = {r = 0.46, g = 0.38, b = 0.36},
  hazard = {r = 1.0, g = 0.80, b = 0.20},
  cells = {r = 0.22, g = 0.36, b = 0.72}
}

local function reskin_sprite(sprite, set_name, set, body_tint, mask_tint, glow)
  if sprite.draw_as_shadow or sprite.draw_as_light or sprite.draw_as_glow then return nil end
  local function relative(path)
    if type(path) ~= "string" or path:sub(1, #set.src) ~= set.src then return nil end
    local rel = path:sub(#set.src + 1)
    return set.files[rel] and rel or nil
  end
  local has_mask = true
  if sprite.filename then
    local rel = relative(sprite.filename)
    if not rel then return nil end
    has_mask = set.files[rel].mask
    sprite.filename = OUT .. set_name .. "/" .. rel
  elseif sprite.filenames then
    local swapped = {}
    for index, path in ipairs(sprite.filenames) do
      local rel = relative(path)
      if not rel then return nil end
      has_mask = has_mask and set.files[rel].mask
      swapped[index] = OUT .. set_name .. "/" .. rel
    end
    sprite.filenames = swapped
  else
    return nil
  end
  sprite.tint = body_tint
  sprite.imf_body = true
  if not (has_mask and mask_tint) then return nil end
  local mask = table.deepcopy(sprite)
  if mask.filename then
    mask.filename = mask.filename:gsub("%.png$", "-mask.png")
  else
    for index, path in ipairs(mask.filenames) do mask.filenames[index] = path:gsub("%.png$", "-mask.png") end
  end
  mask.imf_body = nil
  mask.imf_mask = true
  mask.tint = mask_tint
  mask.draw_as_glow = glow or nil
  return mask
end

-- Swap every sprite of the given set inside a graphics table for its reworked
-- body, and add the tinted mask as an extra layer right above it.
function lib.reskin(t, set_name, body_tint, mask_tint, glow)
  local set = manifest[set_name]
  local function walk(node)
    if type(node) ~= "table" then return end
    if node.layers then
      local layers = {}
      for _, layer in ipairs(node.layers) do
        layers[#layers + 1] = layer
        if layer.filename or layer.filenames then
          local mask = reskin_sprite(layer, set_name, set, body_tint, mask_tint, glow)
          if mask then layers[#layers + 1] = mask end
        else
          walk(layer)
        end
      end
      node.layers = layers
      return
    end
    if node.filename or node.filenames then
      local mask = reskin_sprite(node, set_name, set, body_tint, mask_tint, glow)
      if mask then
        local body = {}
        for k, v in pairs(node) do
          body[k] = v
          node[k] = nil
        end
        node.layers = {body, mask}
      end
      return
    end
    for _, child in pairs(node) do walk(child) end
  end
  walk(t)
end

-- Recolour graphics that were already reskinned (used for tiers derived from a starter machine).
function lib.restyle(t, body_tint, mask_tint, glow)
  if type(t) ~= "table" then return end
  if t.imf_body and body_tint then t.tint = body_tint end
  if t.imf_mask then
    t.tint = mask_tint
    t.draw_as_glow = glow or nil
  end
  for _, child in pairs(t) do
    if type(child) == "table" then lib.restyle(child, body_tint, mask_tint, glow) end
  end
end

-- Item icon matching a reskinned machine.
function lib.skin_icons(set_name, body_tint, mask_tint)
  local path = "__industrial-minecraft__/graphics/icons/base/" .. set_name
  return
  {
    {icon = path .. ".png", icon_size = 64, tint = body_tint},
    {icon = path .. "-mask.png", icon_size = 64, tint = mask_tint}
  }
end

---------------------------------------------------------------------------
-- Machines rendered from 3D models (tools/render_machines.py): an animated body, a mask of the
-- accent-coloured parts and a shadow. Marked like reskinned sprites so lib.restyle can recolour tiers.
---------------------------------------------------------------------------
local rendered = require("graphics.entity.rendered.manifest")

local RENDERED = "__industrial-minecraft__/graphics/entity/rendered/"

-- The light sheet: lamps, screens, status lights and hot parts, with the light they throw on the machine.
-- `match_frames` repeats a single frame so it can sit in the same animation as the body.
local function light_sheet(name, match_frames)
  local info = rendered[name]
  local animated = info.glow_frames > 1
  return
  {
    filename = RENDERED .. name .. "-glow.png",
    width = info.width,
    height = info.height,
    shift = info.shift,
    scale = 0.5,
    frame_count = animated and info.glow_frames or nil,
    line_length = animated and info.line_length or nil,
    repeat_count = (match_frames and not animated and info.frame_count > 1) and info.frame_count or nil,
    draw_as_glow = true
  }
end

-- glow: the accent parts shine at night. lit: the light sheet is always on (for machines that have no
-- working state of their own, such as the storage buildings).
function lib.rendered(name, body_tint, mask_tint, glow, lit)
  local info = rendered[name]
  local path = RENDERED .. name
  local animated = info.frame_count > 1
  local layers =
  {
    {
      filename = path .. "-shadow.png",
      width = info.shadow_width,
      height = info.shadow_height,
      shift = info.shadow_shift,
      scale = 0.5,
      repeat_count = animated and info.frame_count or nil,
      draw_as_shadow = true
    },
    {
      filename = path .. ".png",
      width = info.width,
      height = info.height,
      shift = info.shift,
      scale = 0.5,
      frame_count = animated and info.frame_count or nil,
      line_length = animated and info.line_length or nil,
      tint = body_tint,
      imf_body = true
    },
    {
      filename = path .. "-mask.png",
      width = info.width,
      height = info.height,
      shift = info.shift,
      scale = 0.5,
      repeat_count = animated and info.frame_count or nil,
      tint = mask_tint,
      draw_as_glow = glow or nil,
      imf_mask = true
    }
  }
  if lit then layers[#layers + 1] = light_sheet(name, true) end
  return {layers = layers}
end

-- Four-facing sheets (body, tinted mask and status light) for a rendered 1x1 machine that rotates.
function lib.rendered_4way(name, mask_tint, glow)
  local info = rendered[name]
  local function sheet(suffix, extra)
    local s = {filename = RENDERED .. name .. suffix .. ".png", width = info.width, height = info.height, shift = info.shift, scale = 0.5, frames = 4}
    for k, v in pairs(extra or {}) do s[k] = v end
    return s
  end
  return {sheets = {sheet(""), sheet("-mask", {tint = mask_tint, draw_as_glow = glow or nil}), sheet("-glow", {draw_as_glow = true})}}
end

-- Whole graphics set for a rendered crafting machine: the animation, plus the light sheet fading in
-- while it works and, for machines with hot parts, light cast on the ground around it.
-- options: flicker = true for firelight; smoke = {shift = {x, y}, tint = colour} for a stack.
function lib.rendered_set(name, body_tint, mask_tint, glow, options)
  local info = rendered[name]
  options = options or {}
  local effect = options.flicker and "flicker" or nil
  local set = {animation = lib.rendered(name, body_tint, mask_tint, glow)}
  set.working_visualisations = {{fadeout = true, effect = effect, animation = light_sheet(name)}}
  if info.light then
    table.insert(set.working_visualisations,
    {
      fadeout = true,
      effect = effect,
      light = {intensity = 0.5, size = info.width / 28, shift = {0, -0.5}, color = {r = info.light[1], g = info.light[2], b = info.light[3]}}
    })
  end
  if options.smoke then
    table.insert(set.working_visualisations,
    {
      fadeout = true,
      constant_speed = true,
      render_layer = "wires",
      animation =
      {
        filename = "__base__/graphics/entity/chemical-plant/chemical-plant-smoke-outer.png",
        frame_count = 47,
        line_length = 16,
        width = 90,
        height = 188,
        animation_speed = 0.5,
        shift = options.smoke.shift,
        tint = options.smoke.tint,
        scale = 0.5
      }
    })
  end
  return set
end

-- Rendered machines have one sprite for every rotation, so give fluid connections the
-- assembling machine's pipe stubs and covers.
function lib.add_pipes(entity)
  local template = data.raw["assembling-machine"]["assembling-machine-2"].fluid_boxes[1]
  for _, fluid_box in pairs(entity.fluid_boxes or {}) do
    if type(fluid_box) == "table" then
      fluid_box.pipe_picture = fluid_box.pipe_picture or table.deepcopy(template.pipe_picture)
      fluid_box.pipe_covers = fluid_box.pipe_covers or table.deepcopy(template.pipe_covers)
      fluid_box.secondary_draw_orders = fluid_box.secondary_draw_orders or {north = -1}
    end
  end
end

function lib.rendered_icons(name, body_tint, mask_tint)
  local path = "__industrial-minecraft__/graphics/icons/rendered/" .. name
  return
  {
    {icon = path .. ".png", icon_size = 64, tint = body_tint},
    {icon = path .. "-mask.png", icon_size = 64, tint = mask_tint}
  }
end

function lib.custom(name)
  return "__industrial-minecraft__/graphics/entity/custom/" .. name .. ".png"
end

-- Deep copy a base entity and give it a new identity.
function lib.derive(type_name, base_name, new_name, icons)
  local e = table.deepcopy(data.raw[type_name][base_name])
  e.name = new_name
  e.icon = nil
  e.icons = icons
  e.minable = e.minable or {mining_time = 0.3}
  e.minable.result = new_name
  e.minable.results = nil
  e.next_upgrade = nil
  e.fast_replaceable_group = nil
  e.factoriopedia_simulation = nil
  e.factoriopedia_description = nil
  e.localised_name = nil
  e.localised_description = nil
  return e
end

return lib

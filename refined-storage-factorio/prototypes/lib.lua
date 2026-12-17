-- Helpers for building the storage prototypes out of rendered sprites and base-game entities.
local lib = {}

local MOD = "__refined-storage-factorio__/graphics/"

function lib.icon(name)
  return MOD .. "icons/" .. name .. ".png"
end

---------------------------------------------------------------------------
-- Machines rendered from 3D models (render_machines.py in the industrial-minecraft folder of this
-- repository): an animated body, a mask of the accent-coloured parts, a shadow and a light sheet.
---------------------------------------------------------------------------
local rendered = require("graphics.entity.rendered.manifest")

local RENDERED = MOD .. "entity/rendered/"

-- The light sheet: lamps, screens and status lights, with the light they throw on the machine.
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

-- glow: the accent parts shine at night. lit: the light sheet is always on (the storage buildings have
-- no working state of their own).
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
      tint = body_tint
    },
    {
      filename = path .. "-mask.png",
      width = info.width,
      height = info.height,
      shift = info.shift,
      scale = 0.5,
      repeat_count = animated and info.frame_count or nil,
      tint = mask_tint,
      draw_as_glow = glow or nil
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

function lib.rendered_icons(name, body_tint, mask_tint)
  local path = MOD .. "icons/rendered/" .. name
  return
  {
    {icon = path .. ".png", icon_size = 64, tint = body_tint},
    {icon = path .. "-mask.png", icon_size = 64, tint = mask_tint}
  }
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

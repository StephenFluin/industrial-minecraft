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

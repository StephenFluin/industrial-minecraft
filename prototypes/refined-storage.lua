-- Refined Storage-style content: one shared item network per surface.
-- A powered controller brings every storage interface in range online, and
-- the storage disks inside disk drives in range set how many slots the network holds.
local lib = require("prototypes.lib")
local shared = require("shared")

local function i(name, amount) return {type = "item", name = name, amount = amount} end

local RS_TINT = {r = 0.3, g = 0.85, b = 1.0}

local new =
{
  {type = "item-subgroup", name = "imf-storage", group = "logistics", order = "z-imf"},
  {type = "item-subgroup", name = "imf-storage-components", group = "intermediate-products", order = "b-imf-g"}
}

local function component(name, order)
  new[#new + 1] =
  {
    type = "item",
    name = name,
    icon = lib.icon(name:sub(5)),
    icon_size = 64,
    subgroup = "imf-storage-components",
    order = order,
    stack_size = 100
  }
end

local function recipe(name, category, time, ingredients, amount)
  new[#new + 1] =
  {
    type = "recipe",
    name = name,
    categories = category and {category} or nil,
    enabled = false,
    energy_required = time,
    ingredients = ingredients,
    results = {i(name, amount or 1)}
  }
end

local function placeable(name, order, icons, stack)
  new[#new + 1] =
  {
    type = "item",
    name = name,
    icons = icons,
    subgroup = "imf-storage",
    order = order,
    place_result = name,
    stack_size = stack or 50
  }
end

component("imf-quartz-enriched-iron", "a")
component("imf-basic-processor", "b")
component("imf-advanced-processor", "c")
recipe("imf-quartz-enriched-iron", "imf-infusing", 2, {i("iron-plate", 3), i("imf-glass", 1)}, 4)
recipe("imf-basic-processor", nil, 2, {i("imf-quartz-enriched-iron", 1), i("imf-glass", 1), i("electronic-circuit", 1)})
recipe("imf-advanced-processor", nil, 4, {i("imf-basic-processor", 1), i("imf-quartz-enriched-iron", 2), i("advanced-circuit", 1)})

---------------------------------------------------------------------------
-- Controller
---------------------------------------------------------------------------
do
  local roboport = data.raw.roboport.roboport
  local icons = lib.skin_icons("roboport", lib.material.dark, RS_TINT)
  local picture = table.deepcopy(roboport.base)
  lib.reskin(picture, "roboport", lib.material.dark, RS_TINT, true)
  new[#new + 1] =
  {
    type = "electric-energy-interface",
    name = "imf-storage-controller",
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.5, result = "imf-storage-controller"},
    max_health = 500,
    corpse = roboport.corpse,
    dying_explosion = roboport.dying_explosion,
    collision_box = table.deepcopy(roboport.collision_box),
    selection_box = table.deepcopy(roboport.selection_box),
    gui_mode = "none",
    allow_copy_paste = false,
    energy_usage = shared.rs.base_kw .. "kW",
    energy_production = "0W",
    energy_source =
    {
      type = "electric",
      usage_priority = "secondary-input",
      buffer_capacity = "2MJ",
      input_flow_limit = "10MW"
    },
    picture = picture,
    radius_visualisation_specification =
    {
      sprite = {filename = "__core__/graphics/arrows/underground-lines.png", width = 64, height = 64, tint = RS_TINT},
      distance = shared.rs.range
    },
    impact_category = "metal"
  }
  placeable("imf-storage-controller", "a", icons, 10)
  recipe("imf-storage-controller", nil, 10,
    {i("imf-machine-casing", 4), i("imf-quartz-enriched-iron", 20), i("imf-advanced-processor", 4), i("imf-glass", 10)})
end

---------------------------------------------------------------------------
-- Storage interface: every online interface on a surface opens the same inventory.
---------------------------------------------------------------------------
do
  local icons = lib.skin_icons("linked-chest", lib.material.dark, RS_TINT)
  local e = lib.derive("linked-container", "linked-chest", "imf-storage-interface", icons)
  e.hidden = nil
  e.hidden_in_factoriopedia = nil
  e.gui_mode = "none"
  e.inventory_size = shared.rs.max_slots
  e.inventory_type = "with_bar"
  lib.reskin(e.picture, "linked-chest", lib.material.dark, RS_TINT, true)
  new[#new + 1] = e
  placeable("imf-storage-interface", "b", icons)
  recipe("imf-storage-interface", nil, 3, {i("iron-chest", 1), i("imf-quartz-enriched-iron", 4), i("imf-basic-processor", 1)})
end

---------------------------------------------------------------------------
-- Disk drive: a cabinet that holds storage disks. The disks inside set the network's capacity.
---------------------------------------------------------------------------
local chest = data.raw.container["steel-chest"]
do
  local icons = {{icon = lib.icon("disk-drive"), icon_size = 64}}
  local e = lib.derive("container", "steel-chest", "imf-disk-drive", icons)
  e.inventory_size = shared.rs.drive_slots
  e.inventory_type = "normal"
  e.fast_replaceable_group = nil
  e.next_upgrade = nil
  e.picture =
  {
    layers =
    {
      {filename = lib.custom("storage-drive-shadow"), width = 128, height = 96, scale = 0.5, shift = {0.375, -0.31}, draw_as_shadow = true},
      {filename = lib.custom("storage-drive"), width = 80, height = 96, scale = 0.5, shift = {0, -0.31}},
      {filename = lib.custom("storage-drive-mask"), width = 80, height = 96, scale = 0.5, shift = {0, -0.31}, tint = RS_TINT, draw_as_glow = true}
    }
  }
  new[#new + 1] = e
  placeable("imf-disk-drive", "c", icons)
  recipe("imf-disk-drive", nil, 3, {i("iron-chest", 1), i("imf-quartz-enriched-iron", 4), i("imf-basic-processor", 1)})
end

---------------------------------------------------------------------------
-- Storage disks: items that go inside a disk drive.
---------------------------------------------------------------------------
local previous
for index, disk in ipairs(shared.rs.disks) do
  local name = "imf-storage-disk-" .. disk.id
  new[#new + 1] =
  {
    type = "item",
    name = name,
    icon = lib.icon("storage-disk-" .. disk.id),
    icon_size = 64,
    subgroup = "imf-storage",
    order = "d" .. index,
    stack_size = 10,
    localised_description = {"imf.disk-description", tostring(disk.slots)}
  }
  if index == 1 then
    recipe(name, nil, 3, {i("imf-quartz-enriched-iron", 4), i("imf-glass", 2), i("imf-basic-processor", 1)})
  else
    recipe(name, nil, 3, {i(previous, 3), i(index > 2 and "imf-advanced-processor" or "imf-basic-processor", index > 3 and 2 or 1)})
  end
  previous = name
end

---------------------------------------------------------------------------
-- Importer and exporter: face a machine or chest and move items between it and the network.
-- They are inserters whose arm never moves (it reaches for its own tile), which gives the player
-- the standard inserter controls: rotation, filter slots, power use and circuit conditions. The
-- script does the actual transfer.
---------------------------------------------------------------------------
local function port(name, order, tint, ingredients)
  local icons = {{icon = lib.icon(name:sub(5)), icon_size = 64}}
  local e = lib.derive("inserter", "fast-inserter", name, icons)
  local function sheet(file, extra)
    local s = {filename = lib.custom(file), width = 80, height = 80, scale = 0.5, frames = 4}
    for k, v in pairs(extra or {}) do s[k] = v end
    return s
  end
  e.platform_picture = {sheets = {sheet(name:sub(5)), sheet(name:sub(5) .. "-mask", {tint = tint, draw_as_glow = true})}}
  for _, key in ipairs({"hand_base_picture", "hand_closed_picture", "hand_open_picture", "hand_base_shadow",
    "hand_closed_shadow", "hand_open_shadow"}) do
    e[key] = util.empty_sprite()
  end
  e.pickup_position = {0, 0.2}
  e.insert_position = {0, -0.2}
  e.allow_custom_vectors = false
  e.draw_inserter_arrow = false
  e.draw_held_item = false
  e.filter_count = 5
  e.energy_per_movement = "1J"
  e.energy_per_rotation = "1J"
  e.energy_source = {type = "electric", usage_priority = "secondary-input", drain = shared.rs.port_kw .. "kW"}
  e.fast_replaceable_group = nil
  e.next_upgrade = nil
  e.max_health = 150
  e.working_sound = nil
  new[#new + 1] = e
  placeable(name, order, icons)
  recipe(name, nil, 2, ingredients)
end
port("imf-storage-importer", "e1", {r = 0.35, g = 0.67, b = 1.0},
  {i("fast-inserter", 1), i("imf-quartz-enriched-iron", 2), i("imf-basic-processor", 1)})
port("imf-storage-exporter", "e2", {r = 1.0, g = 0.63, b = 0.24},
  {i("fast-inserter", 1), i("imf-quartz-enriched-iron", 2), i("imf-basic-processor", 1)})

data:extend(new)

local function unlock(...)
  local effects = {}
  for _, name in ipairs({...}) do effects[#effects + 1] = {type = "unlock-recipe", recipe = name} end
  return effects
end

data:extend({
  {
    type = "technology",
    name = "imf-refined-storage-1",
    icons = {{icon = "__base__/graphics/technology/logistic-system.png", icon_size = 256, tint = RS_TINT}},
    effects = unlock("imf-quartz-enriched-iron", "imf-basic-processor", "imf-advanced-processor", "imf-storage-controller",
      "imf-storage-interface", "imf-disk-drive", "imf-storage-disk-1k", "imf-storage-disk-4k", "imf-storage-importer",
      "imf-storage-exporter"),
    prerequisites = {"imf-factories-1", "advanced-circuit"},
    unit = {count = 150, ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}, time = 30}
  },
  {
    type = "technology",
    name = "imf-refined-storage-2",
    icons = {{icon = "__base__/graphics/technology/logistic-system.png", icon_size = 256, tint = {r = 0.75, g = 0.55, b = 1.0}}},
    effects = unlock("imf-storage-disk-16k", "imf-storage-disk-64k"),
    prerequisites = {"imf-refined-storage-1", "chemical-science-pack"},
    unit =
    {
      count = 250,
      ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}},
      time = 30
    }
  }
})

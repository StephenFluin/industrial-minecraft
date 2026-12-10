-- Refined Storage-style content: one shared item network per surface.
-- A powered controller brings every storage interface in range online, and
-- storage drives in range set how many slots the network holds.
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
-- Storage drives
---------------------------------------------------------------------------
local chest = data.raw.container["steel-chest"]
local previous
for index, drive in ipairs(shared.rs.drives) do
  local name = "imf-storage-drive-" .. drive.id
  -- Original art: a cabinet of disk bays whose status lights show the tier.
  local icons = {{icon = lib.icon("storage-drive-" .. drive.id), icon_size = 64}}
  local picture =
  {
    layers =
    {
      {filename = lib.custom("storage-drive-shadow"), width = 128, height = 96, scale = 0.5, shift = {0.375, -0.31}, draw_as_shadow = true},
      {filename = lib.custom("storage-drive"), width = 80, height = 96, scale = 0.5, shift = {0, -0.31}},
      {filename = lib.custom("storage-drive-mask"), width = 80, height = 96, scale = 0.5, shift = {0, -0.31}, tint = drive.tint, draw_as_glow = true}
    }
  }
  new[#new + 1] =
  {
    type = "simple-entity-with-owner",
    name = name,
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.2, result = name},
    max_health = 200,
    corpse = chest.corpse,
    dying_explosion = chest.dying_explosion,
    collision_box = table.deepcopy(chest.collision_box),
    selection_box = table.deepcopy(chest.selection_box),
    fast_replaceable_group = "imf-storage-drive",
    picture = picture,
    impact_category = "metal",
    localised_description = {"imf.drive-description", tostring(drive.slots)}
  }
  placeable(name, "c" .. index, icons)
  if index == 1 then
    recipe(name, nil, 3, {i("iron-chest", 1), i("imf-quartz-enriched-iron", 4), i("imf-glass", 2), i("imf-basic-processor", 1)})
  else
    recipe(name, nil, 3, {i(previous, 3), i(index > 2 and "imf-advanced-processor" or "imf-basic-processor", index > 3 and 2 or 1)})
  end
  previous = name
end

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
      "imf-storage-interface", "imf-storage-drive-1k", "imf-storage-drive-4k"),
    prerequisites = {"imf-factories-1", "advanced-circuit"},
    unit = {count = 150, ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}, time = 30}
  },
  {
    type = "technology",
    name = "imf-refined-storage-2",
    icons = {{icon = "__base__/graphics/technology/logistic-system.png", icon_size = 256, tint = {r = 0.75, g = 0.55, b = 1.0}}},
    effects = unlock("imf-storage-drive-16k", "imf-storage-drive-64k"),
    prerequisites = {"imf-refined-storage-1", "chemical-science-pack"},
    unit =
    {
      count = 250,
      ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}},
      time = 30
    }
  }
})

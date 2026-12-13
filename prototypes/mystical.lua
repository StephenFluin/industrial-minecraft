-- Mystical Agriculture-style content: grow essences from seeds and water,
-- and turn the essences into raw resources.
local lib = require("prototypes.lib")

local function i(name, amount) return {type = "item", name = name, amount = amount} end
local function f(name, amount) return {type = "fluid", name = name, amount = amount} end

local new =
{
  {type = "recipe-category", name = "imf-farming"},
  {type = "item-subgroup", name = "imf-mystical-seeds", group = "intermediate-products", order = "b-imf-d"},
  {type = "item-subgroup", name = "imf-mystical-essence", group = "intermediate-products", order = "b-imf-e"},
  {type = "item-subgroup", name = "imf-mystical-resources", group = "intermediate-products", order = "b-imf-f"}
}

local function item(name, subgroup, order)
  new[#new + 1] =
  {
    type = "item",
    name = name,
    icon = lib.icon(name:sub(5)),
    icon_size = 64,
    subgroup = subgroup,
    order = order,
    stack_size = 100
  }
end

local function recipe(name, category, time, ingredients, results, extra)
  local r =
  {
    type = "recipe",
    name = name,
    categories = category and {category} or nil,
    enabled = false,
    energy_required = time,
    ingredients = ingredients,
    results = results
  }
  for k, v in pairs(extra or {}) do r[k] = v end
  new[#new + 1] = r
end

---------------------------------------------------------------------------
-- Essence farm
---------------------------------------------------------------------------
do
  local tint = {r = 0.75, g = 1.0, b = 0.45}
  local lab = data.raw.lab.lab
  local icons = {{icon = lib.icon("essence-farm"), icon_size = 64}}
  -- Original art: a raised planter whose crop buds glow.
  local function layer(name, extra)
    local l = {filename = lib.custom(name), width = 224, height = 224, scale = 0.5, shift = {0, -0.34}}
    for k, v in pairs(extra or {}) do l[k] = v end
    return l
  end
  local animation =
  {
    layers =
    {
      {filename = lib.custom("essence-farm-shadow"), width = 288, height = 224, scale = 0.5, shift = {0.5, -0.34}, draw_as_shadow = true},
      layer("essence-farm"),
      layer("essence-farm-mask", {tint = tint, draw_as_glow = true})
    }
  }
  local working = layer("essence-farm-working",
    {frame_count = 16, line_length = 8, animation_speed = 0.25, tint = {r = 0.8, g = 1.0, b = 0.5}, draw_as_glow = true})
  local water_box = table.deepcopy(data.raw["assembling-machine"]["assembling-machine-2"].fluid_boxes[1])
  water_box.filter = "water"
  new[#new + 1] =
  {
    type = "assembling-machine",
    name = "imf-essence-farm",
    icons = icons,
    flags = {"placeable-neutral", "placeable-player", "player-creation"},
    minable = {mining_time = 0.2, result = "imf-essence-farm"},
    max_health = 200,
    corpse = lab.corpse,
    dying_explosion = lab.dying_explosion,
    collision_box = table.deepcopy(lab.collision_box),
    selection_box = table.deepcopy(lab.selection_box),
    damaged_trigger_effect = table.deepcopy(lab.damaged_trigger_effect),
    impact_category = lab.impact_category,
    open_sound = table.deepcopy(lab.open_sound),
    close_sound = table.deepcopy(lab.close_sound),
    crafting_categories = {"imf-farming"},
    crafting_speed = 1,
    energy_usage = "100kW",
    energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = -2}},
    module_slots = 2,
    circuit_connector = table.deepcopy(data.raw["assembling-machine"]["assembling-machine-2"].circuit_connector),
    circuit_wire_max_distance = default_circuit_wire_max_distance,
    allowed_effects = {"consumption", "speed", "productivity", "pollution", "quality"},
    fluid_boxes = {water_box},
    graphics_set = {animation = animation, working_visualisations = {{fadeout = true, animation = working}}}
  }
  new[#new + 1] =
  {
    type = "item",
    name = "imf-essence-farm",
    icons = icons,
    subgroup = "imf-machines",
    order = "e[essence-farm]",
    place_result = "imf-essence-farm",
    stack_size = 50
  }
  recipe("imf-essence-farm", nil, 4,
    {i("imf-machine-casing", 1), i("imf-glass", 10), i("pipe", 5), i("electronic-circuit", 5), i("wood", 10)},
    {i("imf-essence-farm", 1)})
end

---------------------------------------------------------------------------
-- Essence tiers
---------------------------------------------------------------------------
local tiers = {"inferium", "prudentium", "tertium", "imperium", "supremium"}
for index, tier in ipairs(tiers) do
  item("imf-" .. tier .. "-essence", "imf-mystical-essence", "a" .. index)
  if index > 1 then
    recipe("imf-" .. tier .. "-essence", nil, 1, {i("imf-" .. tiers[index - 1] .. "-essence", 4)},
      {i("imf-" .. tier .. "-essence", 1)})
  end
end

local GROW_TIME, GROW_WATER, GROW_YIELD, REPLANT_COST = 60, 100, 16, 4

-- Inferium: the base crop.
item("imf-inferium-seeds", "imf-mystical-seeds", "a0")
recipe("imf-inferium-seeds", nil, 2, {i("wood", 10), i("imf-sand", 10)}, {i("imf-inferium-seeds", 1)})
recipe("imf-inferium-seeds-replant", nil, 1, {i("imf-inferium-essence", REPLANT_COST)}, {i("imf-inferium-seeds", 1)},
  {order = "a0-b"})
recipe("imf-inferium-essence", "imf-farming", GROW_TIME, {i("imf-inferium-seeds", 1), f("water", GROW_WATER)},
  {i("imf-inferium-essence", GROW_YIELD)}, {allow_productivity = true, order = "a1"})

---------------------------------------------------------------------------
-- Resource crops
---------------------------------------------------------------------------
-- tier: which essence the first seed is infused with; infuse: the resource
-- that seed is made from; result: what 8 essence turn into.
local crops =
{
  {id = "stone", tier = "inferium", infuse = i("stone", 20), result = i("stone", 8)},
  {id = "wood", tier = "inferium", infuse = i("wood", 20), result = i("wood", 16)},
  {id = "coal", tier = "prudentium", infuse = i("coal", 20), result = i("coal", 8)},
  {id = "copper", tier = "prudentium", infuse = i("copper-plate", 20), result = i("copper-ore", 8)},
  {id = "iron", tier = "tertium", infuse = i("iron-plate", 20), result = i("iron-ore", 8)},
  {id = "sulfur", tier = "imperium", infuse = i("sulfur", 20), result = i("sulfur", 8)},
  {id = "uranium", tier = "supremium", infuse = i("uranium-ore", 20), result = i("uranium-ore", 2)}
}

for index, crop in ipairs(crops) do
  local seeds, essence = "imf-" .. crop.id .. "-seeds", "imf-" .. crop.id .. "-essence"
  item(seeds, "imf-mystical-seeds", "b" .. index)
  item(essence, "imf-mystical-essence", "b" .. index)
  recipe(seeds, nil, 5, {i("imf-inferium-seeds", 1), i("imf-" .. crop.tier .. "-essence", 8), crop.infuse}, {i(seeds, 1)})
  recipe(seeds .. "-replant", nil, 1, {i("imf-inferium-seeds", 1), i(essence, REPLANT_COST)}, {i(seeds, 1)},
    {order = "b" .. index .. "-b"})
  recipe(essence, "imf-farming", GROW_TIME, {i(seeds, 1), f("water", GROW_WATER)}, {i(essence, GROW_YIELD)},
    {allow_productivity = true})
  recipe("imf-" .. crop.id .. "-from-essence", nil, 1, {i(essence, 8)}, {crop.result},
    {
      subgroup = "imf-mystical-resources",
      order = "b" .. index,
      icons =
      {
        {icon = lib.icon(crop.id .. "-essence"), icon_size = 64},
        {icon = "__base__/graphics/icons/" .. crop.result.name .. ".png", icon_size = 64, scale = 0.3, shift = {8, 8}}
      },
      localised_name = {"imf.from-essence", {"item-name." .. crop.result.name}}
    })
end

data:extend(new)

---------------------------------------------------------------------------
-- Technologies
---------------------------------------------------------------------------
local function unlock(names)
  local effects = {}
  for _, name in ipairs(names) do effects[#effects + 1] = {type = "unlock-recipe", recipe = name} end
  return effects
end

local function crop_recipes(list, ids)
  for _, id in ipairs(ids) do
    for _, suffix in ipairs({"-seeds", "-seeds-replant", "-essence", "-from-essence"}) do
      list[#list + 1] = "imf-" .. id .. suffix
    end
  end
  return list
end

local function tech_icon(tint)
  return {{icon = "__base__/graphics/technology/research-speed.png", icon_size = 256, tint = tint}}
end

local rg = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}
local rgb = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}}

data:extend({
  {
    type = "technology",
    name = "imf-mystical-agriculture-1",
    icons = tech_icon({r = 0.55, g = 0.85, b = 0.2}),
    effects = unlock(crop_recipes({"pipe", "pipe-to-ground", "offshore-pump", "imf-essence-farm", "imf-inferium-seeds",
      "imf-inferium-seeds-replant", "imf-inferium-essence", "imf-prudentium-essence"}, {"stone", "wood", "coal", "copper"})),
    prerequisites = {"imf-solar-power", "logistic-science-pack"},
    unit = {count = 100, ingredients = rg, time = 15}
  },
  {
    type = "technology",
    name = "imf-mystical-agriculture-2",
    icons = tech_icon({r = 0.95, g = 0.55, b = 0.2}),
    effects = unlock(crop_recipes({"imf-tertium-essence", "imf-imperium-essence"}, {"iron", "sulfur"})),
    prerequisites = {"imf-mystical-agriculture-1", "sulfur-processing", "chemical-science-pack"},
    unit = {count = 200, ingredients = rgb, time = 30}
  },
  {
    type = "technology",
    name = "imf-mystical-agriculture-3",
    icons = tech_icon({r = 0.9, g = 0.25, b = 0.25}),
    effects = unlock(crop_recipes({"imf-supremium-essence"}, {"uranium"})),
    prerequisites = {"imf-mystical-agriculture-2", "uranium-processing"},
    unit = {count = 400, ingredients = rgb, time = 45}
  }
})

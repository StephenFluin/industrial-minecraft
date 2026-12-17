-- Flux Networks-style content: wireless power. Flux plugs take surplus power
-- off a grid, flux points hand it out anywhere, including other surfaces.
local lib = require("prototypes.lib")
local shared = require("shared")

local function i(name, amount) return {type = "item", name = name, amount = amount} end

local FLUX = {r = 0.75, g = 0.4, b = 1.0}
local new =
{
  {type = "item-subgroup", name = "imf-flux", group = "production", order = "b-imf-z"}
}

local function material(name, order)
  new[#new + 1] =
  {
    type = "item",
    name = name,
    icon = lib.icon(name:sub(5)),
    icon_size = 64,
    subgroup = "imf-materials",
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

material("imf-flux-dust", "h[flux]-a")
material("imf-flux-core", "h[flux]-b")
recipe("imf-flux-dust", "imf-infusing", 2, {i("imf-obsidian", 1), i("imf-copper-dust", 4)}, 4)
recipe("imf-flux-core", nil, 4, {i("imf-flux-dust", 4), i("imf-obsidian", 1), i("advanced-circuit", 1)})

local substation = data.raw["electric-pole"].substation

-- Original art: a black monolith with a glowing plate.
local function block_picture(name, tint)
  return
  {
    layers =
    {
      {filename = lib.custom("flux-block-shadow"), width = 224, height = 176, scale = 0.5, shift = {0.5, -0.44}, draw_as_shadow = true},
      {filename = lib.custom(name), width = 160, height = 176, scale = 0.5, shift = {0, -0.44}},
      {filename = lib.custom(name .. "-mask"), width = 160, height = 176, scale = 0.5, shift = {0, -0.44}, tint = tint, draw_as_glow = true}
    }
  }
end

local function flux_device(name, order, tint, source, ingredients)
  local icons = {{icon = lib.icon(name:sub(5)), icon_size = 64}}
  new[#new + 1] =
  {
    type = "electric-energy-interface",
    name = name,
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.3, result = name},
    max_health = 250,
    corpse = substation.corpse,
    dying_explosion = substation.dying_explosion,
    collision_box = table.deepcopy(substation.collision_box),
    selection_box = table.deepcopy(substation.selection_box),
    gui_mode = "none",
    allow_copy_paste = false,
    energy_usage = "0W",
    energy_production = "0W",
    energy_source = source,
    picture = block_picture(name:sub(5), tint),
    impact_category = "metal"
  }
  new[#new + 1] =
  {
    type = "item",
    name = name,
    icons = icons,
    subgroup = "imf-flux",
    order = order,
    place_result = name,
    stack_size = 20
  }
  recipe(name, nil, 5, ingredients)
end

-- Buffers hold one transfer interval (10 ticks) at the rated power.
local flow = shared.flux.transfer_mw .. "MW"
local buffer = math.floor(shared.flux.transfer_mw * 1e6 / 6) .. "J"

flux_device("imf-flux-plug", "a", {r = 1.0, g = 0.43, b = 0.43},
  {type = "electric", usage_priority = "tertiary", buffer_capacity = buffer, input_flow_limit = flow, output_flow_limit = "0W"},
  {i("imf-flux-core", 2), i("imf-dielectric-casing", 1), i("battery", 4)})
flux_device("imf-flux-point", "b", {r = 0.43, g = 1.0, b = 0.55},
  {type = "electric", usage_priority = "tertiary", buffer_capacity = buffer, input_flow_limit = "0W", output_flow_limit = flow},
  {i("imf-flux-core", 2), i("imf-dielectric-casing", 1), i("battery", 4)})

do
  local accumulator = data.raw.accumulator.accumulator
  local icons = {{icon = lib.icon("flux-storage"), icon_size = 64}}
  local picture = block_picture("flux-storage", FLUX)
  new[#new + 1] =
  {
    type = "simple-entity-with-owner",
    name = "imf-flux-storage",
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.3, result = "imf-flux-storage"},
    max_health = 250,
    corpse = accumulator.corpse,
    dying_explosion = accumulator.dying_explosion,
    collision_box = table.deepcopy(accumulator.collision_box),
    selection_box = table.deepcopy(accumulator.selection_box),
    picture = picture,
    impact_category = "metal"
  }
  new[#new + 1] =
  {
    type = "item",
    name = "imf-flux-storage",
    icons = icons,
    subgroup = "imf-flux",
    order = "c",
    place_result = "imf-flux-storage",
    stack_size = 20
  }
  recipe("imf-flux-storage", nil, 5, {i("imf-flux-core", 4), i("imf-niotic-energy-cell", 1), i("imf-dielectric-casing", 1)})
end

data:extend(new)

data:extend({
  {
    type = "technology",
    name = "imf-flux-networks",
    icons = {{icon = "__base__/graphics/technology/electric-energy-distribution-2.png", icon_size = 256, tint = FLUX}},
    effects =
    {
      {type = "unlock-recipe", recipe = "imf-flux-dust"},
      {type = "unlock-recipe", recipe = "imf-flux-core"},
      {type = "unlock-recipe", recipe = "imf-flux-plug"},
      {type = "unlock-recipe", recipe = "imf-flux-point"},
      {type = "unlock-recipe", recipe = "imf-flux-storage"}
    },
    prerequisites = {"imf-powah-niotic", "imf-factories-1", "battery"},
    unit =
    {
      count = 300,
      ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}},
      time = 30
    }
  }
})

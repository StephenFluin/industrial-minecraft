-- Mekanism-style content: tiered factories and the 4x / 5x ore processing chain.
local lib = require("prototypes.lib")

local function i(name, amount) return {type = "item", name = name, amount = amount} end
local function f(name, amount) return {type = "fluid", name = name, amount = amount} end

local function material(name, order, subgroup)
  return
  {
    type = "item",
    name = name,
    icon = lib.icon(name:sub(5)),
    icon_size = 64,
    subgroup = subgroup or "imf-materials",
    order = order,
    stack_size = 100
  }
end

local function machine_item(name, subgroup, order, icons)
  return
  {
    type = "item",
    name = name,
    icons = icons,
    subgroup = subgroup,
    order = order,
    place_result = name,
    stack_size = 50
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
  return r
end

local new =
{
  {type = "recipe-category", name = "imf-injecting"},
  {type = "recipe-category", name = "imf-dissolving"},
  {type = "recipe-category", name = "imf-crystallizing"},
  {type = "item-subgroup", name = "imf-factories", group = "production", order = "a-imf-e"},

  material("imf-infused-alloy", "a[alloy]-a", "imf-alloys-circuits"),
  material("imf-reinforced-alloy", "a[alloy]-b", "imf-alloys-circuits"),
  material("imf-atomic-alloy", "a[alloy]-c", "imf-alloys-circuits"),
  material("imf-obsidian", "e[obsidian]"),
  material("imf-iron-shard", "c[shard]", "imf-ore-iron"),
  material("imf-copper-shard", "c[shard]", "imf-ore-copper"),
  material("imf-iron-crystal", "d[crystal]-b", "imf-ore-iron"),
  material("imf-copper-crystal", "d[crystal]-b", "imf-ore-copper"),

  {type = "recipe-category", name = "imf-infusing"},
  material("imf-basic-control-circuit", "b[circuit]-a", "imf-alloys-circuits"),
  material("imf-advanced-control-circuit", "b[circuit]-b", "imf-alloys-circuits"),
  material("imf-elite-control-circuit", "b[circuit]-c", "imf-alloys-circuits"),
  material("imf-ultimate-control-circuit", "b[circuit]-d", "imf-alloys-circuits"),
  recipe("imf-basic-control-circuit", "imf-infusing", 2,
    {i("electronic-circuit", 1), i("imf-copper-dust", 1)}, {i("imf-basic-control-circuit", 1)}),
  recipe("imf-advanced-control-circuit", "imf-infusing", 4,
    {i("imf-basic-control-circuit", 1), i("imf-infused-alloy", 2), i("advanced-circuit", 1)}, {i("imf-advanced-control-circuit", 1)}),
  recipe("imf-elite-control-circuit", "imf-infusing", 6,
    {i("imf-advanced-control-circuit", 1), i("imf-reinforced-alloy", 2)}, {i("imf-elite-control-circuit", 1)}),
  recipe("imf-ultimate-control-circuit", "imf-infusing", 8,
    {i("imf-elite-control-circuit", 1), i("imf-atomic-alloy", 2), i("processing-unit", 1)}, {i("imf-ultimate-control-circuit", 1)}),
  recipe("imf-metallurgic-infuser", nil, 4,
    {i("imf-machine-casing", 1), i("imf-electric-furnace", 1), i("iron-gear-wheel", 4), i("electronic-circuit", 4)},
    {i("imf-metallurgic-infuser", 1)}),

  recipe("imf-infused-alloy", "imf-infusing", 2, {i("iron-plate", 1), i("imf-copper-dust", 2)}, {i("imf-infused-alloy", 1)}),
  recipe("imf-reinforced-alloy", "imf-infusing", 4, {i("imf-infused-alloy", 1), i("plastic-bar", 2)}, {i("imf-reinforced-alloy", 1)}),
  recipe("imf-atomic-alloy", "imf-infusing", 6, {i("imf-reinforced-alloy", 1), i("imf-obsidian", 2)}, {i("imf-atomic-alloy", 1)}),
  recipe("imf-obsidian", "imf-washing", 2, {f("imf-lava", 20), f("water", 20)}, {i("imf-obsidian", 1)})
}

---------------------------------------------------------------------------
-- Ore processing: shards (4x) and slurry -> crystals (5x)
---------------------------------------------------------------------------
local slurry_colors =
{
  iron = {base = {r = 0.45, g = 0.55, b = 0.68}, flow = {r = 0.75, g = 0.83, b = 0.92}},
  copper = {base = {r = 0.75, g = 0.42, b = 0.25}, flow = {r = 0.95, g = 0.7, b = 0.55}}
}

for index, metal in ipairs({"iron", "copper"}) do
  local ore = metal .. "-ore"
  local shard, crystal, clump, slurry =
    "imf-" .. metal .. "-shard", "imf-" .. metal .. "-crystal", "imf-" .. metal .. "-clump", "imf-" .. metal .. "-slurry"
  new[#new + 1] =
  {
    type = "fluid",
    name = slurry,
    icon = lib.icon(metal .. "-slurry"),
    icon_size = 64,
    subgroup = "fluid",
    order = "a[fluid]-z[imf-slurry]-" .. index,
    default_temperature = 25,
    base_color = slurry_colors[metal].base,
    flow_color = slurry_colors[metal].flow,
    auto_barrel = false
  }
  new[#new + 1] = recipe(shard, "imf-injecting", 2, {i(ore, 1), f("sulfuric-acid", 5)}, {i(shard, 4)}, {allow_productivity = true})
  new[#new + 1] = recipe(clump .. "-from-shard", "imf-washing", 1, {i(shard, 1), f("water", 10)}, {i(clump, 1)},
    {allow_productivity = true, order = "c[shard]-b"})
  new[#new + 1] = recipe(slurry, "imf-dissolving", 2, {i(ore, 1), f("sulfuric-acid", 10)}, {f(slurry, 50)},
    {allow_productivity = true, subgroup = "imf-ore-" .. metal, order = "d[crystal]-a"})
  new[#new + 1] = recipe(crystal, "imf-crystallizing", 1, {f(slurry, 10)}, {i(crystal, 1)}, {allow_productivity = true})
  new[#new + 1] = recipe(shard .. "-from-crystal", "imf-injecting", 1, {i(crystal, 1), f("sulfuric-acid", 2)}, {i(shard, 1)},
    {allow_productivity = true, order = "d[crystal]-c"})
end

local function chem_machine(base, name, order, tint, category, energy, model, options)
  -- Mekanism look: a pale casing with one bright accent colour per machine, rendered from a 3D model.
  local icons = lib.rendered_icons(model, lib.material.mek, tint)
  local e = lib.derive("assembling-machine", base, name, icons)
  e.crafting_categories = {category}
  e.crafting_speed = 1
  e.energy_usage = energy
  e.module_slots = 2
  e.allowed_effects = {"consumption", "speed", "productivity", "pollution", "quality"}
  e.energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 4}}
  e.graphics_set = lib.rendered_set(model, lib.material.mek, tint, nil, options)
  lib.add_pipes(e)
  new[#new + 1] = e
  new[#new + 1] = machine_item(name, "imf-factories", order, icons)
end

chem_machine("assembling-machine-3", "imf-metallurgic-infuser", "x[infuser]", {r = 1.0, g = 0.8, b = 0.45}, "imf-infusing", "120kW", "infuser")
chem_machine("chemical-plant", "imf-injection-chamber", "y[ore]-a", {r = 0.85, g = 1.0, b = 0.35}, "imf-injecting", "250kW", "injector")
chem_machine("oil-refinery", "imf-dissolution-chamber", "y[ore]-b", {r = 1.0, g = 0.6, b = 0.9}, "imf-dissolving", "500kW", "dissolver",
  {smoke = {shift = {-0.75, -4.9}, tint = {r = 0.75, g = 1.0, b = 0.7, a = 0.8}}})
chem_machine("assembling-machine-2", "imf-crystallizer", "y[ore]-c", {r = 0.5, g = 1.0, b = 0.95}, "imf-crystallizing", "150kW", "crystallizer")

new[#new + 1] = recipe("imf-injection-chamber", nil, 5,
  {i("imf-ore-washer", 1), i("imf-infused-alloy", 4), i("imf-advanced-control-circuit", 2), i("steel-plate", 5)}, {i("imf-injection-chamber", 1)})
new[#new + 1] = recipe("imf-dissolution-chamber", nil, 8,
  {i("imf-machine-casing", 4), i("imf-reinforced-alloy", 6), i("imf-elite-control-circuit", 2), i("steel-plate", 15), i("pipe", 10)},
  {i("imf-dissolution-chamber", 1)})
new[#new + 1] = recipe("imf-crystallizer", nil, 5,
  {i("imf-machine-casing", 2), i("imf-reinforced-alloy", 4), i("imf-elite-control-circuit", 1), i("imf-glass", 5)}, {i("imf-crystallizer", 1)})

---------------------------------------------------------------------------
-- Factory tiers
---------------------------------------------------------------------------
-- Mekanism's own tier colours.
local MEK =
{
  basic = {r = 95 / 255, g = 255 / 255, b = 184 / 255},
  advanced = {r = 255 / 255, g = 128 / 255, b = 106 / 255},
  elite = {r = 75 / 255, g = 248 / 255, b = 255 / 255},
  ultimate = {r = 247 / 255, g = 135 / 255, b = 255 / 255}
}

local tiers =
{
  {id = "basic", speed = 3, slots = 2, crusher = "140kW", smelter = "170kW", washer = "280kW", tint = MEK.basic,
    alloy = {"imf-infused-alloy", 2}, circuit = {"imf-basic-control-circuit", 2}},
  {id = "advanced", speed = 5, slots = 3, crusher = "200kW", smelter = "250kW", washer = "400kW", tint = MEK.advanced,
    alloy = {"imf-infused-alloy", 4}, circuit = {"imf-advanced-control-circuit", 2}},
  {id = "elite", speed = 7, slots = 4, crusher = "260kW", smelter = "320kW", washer = "520kW", tint = MEK.elite,
    alloy = {"imf-reinforced-alloy", 4}, circuit = {"imf-elite-control-circuit", 2}},
  {id = "ultimate", speed = 9, slots = 6, crusher = "380kW", smelter = "460kW", washer = "760kW", tint = MEK.ultimate,
    alloy = {"imf-atomic-alloy", 4}, circuit = {"imf-ultimate-control-circuit", 2}}
}

local kinds =
{
  {id = "crusher", type = "furnace", start = "imf-macerator", group = "imf-macerator", rendered = "crusher", subgroup = "imf-crushers",
    effects = {"consumption", "speed", "productivity", "pollution", "quality"}},
  {id = "smelter", type = "furnace", start = "imf-electric-furnace", group = "furnace", rendered = "smelter", subgroup = "imf-smelters"},
  {id = "washer", type = "assembling-machine", start = "imf-ore-washer", group = "imf-ore-washer", rendered = "washer", subgroup = "imf-washers"}
}

for _, kind in ipairs(kinds) do
  local previous = kind.start
  data.raw[kind.type][kind.start].fast_replaceable_group = kind.group
  for index, tier in ipairs(tiers) do
    local name = "imf-" .. tier.id .. "-" .. kind.id
    local icons = lib.rendered_icons(kind.rendered, lib.material.mek, tier.tint)
    local e = lib.derive(kind.type, kind.start, name, icons)
    e.crafting_speed = tier.speed
    e.energy_usage = tier[kind.id]
    e.module_slots = tier.slots
    if kind.effects then
      e.allowed_effects = kind.effects
      e.effect_receiver = nil -- the assembler-1 base ignores modules and beacons
    end
    e.fast_replaceable_group = kind.group
    e.max_health = 300 + index * 50
    lib.restyle(e.graphics_set, lib.material.mek, tier.tint)
    new[#new + 1] = e
    new[#new + 1] = machine_item(name, kind.subgroup, "t" .. index, icons)
    new[#new + 1] = recipe(name, nil, 3,
      {i(previous, 1), i(tier.alloy[1], tier.alloy[2]), i(tier.circuit[1], tier.circuit[2])}, {i(name, 1)})
    previous = name
  end
end

data:extend(new)

-- Upgrade planner chain (set after the prototypes exist).
for _, kind in ipairs(kinds) do
  local previous = kind.start
  for _, tier in ipairs(tiers) do
    local name = "imf-" .. tier.id .. "-" .. kind.id
    data.raw[kind.type][previous].next_upgrade = name
    previous = name
  end
end

---------------------------------------------------------------------------
-- Technologies
---------------------------------------------------------------------------
local function unlock(...)
  local effects = {}
  for _, name in ipairs({...}) do effects[#effects + 1] = {type = "unlock-recipe", recipe = name} end
  return effects
end

local function tech_icon(file, tint)
  return {{icon = "__base__/graphics/technology/" .. file .. ".png", icon_size = 256, tint = tint}}
end

local rg = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}
local rgb = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}}
local rgbp = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}, {"production-science-pack", 1}}

data:extend({
  {
    type = "technology",
    name = "imf-factories-1",
    icons = tech_icon("automation-2", tiers[1].tint),
    effects = unlock("imf-metallurgic-infuser", "imf-infused-alloy", "imf-basic-control-circuit", "imf-basic-crusher", "imf-basic-smelter",
      "imf-basic-washer"),
    prerequisites = {"imf-electric-smelting", "logistic-science-pack"},
    unit = {count = 75, ingredients = rg, time = 15}
  },
  {
    type = "technology",
    name = "imf-factories-2",
    icons = tech_icon("automation-2", tiers[2].tint),
    effects = unlock("imf-advanced-control-circuit", "imf-advanced-crusher", "imf-advanced-smelter",
      "imf-advanced-washer"),
    prerequisites = {"imf-factories-1", "advanced-circuit"},
    unit = {count = 150, ingredients = rg, time = 30}
  },
  {
    type = "technology",
    name = "imf-factories-3",
    icons = tech_icon("automation-3", tiers[3].tint),
    effects = unlock("imf-reinforced-alloy", "imf-elite-control-circuit", "imf-elite-crusher", "imf-elite-smelter",
      "imf-elite-washer"),
    prerequisites = {"imf-factories-2", "plastics", "chemical-science-pack"},
    unit = {count = 200, ingredients = rgb, time = 30}
  },
  {
    type = "technology",
    name = "imf-factories-4",
    icons = tech_icon("automation-3", tiers[4].tint),
    effects = unlock("imf-obsidian", "imf-atomic-alloy", "imf-ultimate-control-circuit", "imf-ultimate-crusher", "imf-ultimate-smelter",
      "imf-ultimate-washer"),
    prerequisites = {"imf-factories-3", "processing-unit", "imf-ore-washing", "imf-geothermal-power"},
    unit = {count = 400, ingredients = rgb, time = 45}
  },
  {
    type = "technology",
    name = "imf-chemical-injection",
    icons = tech_icon("sulfur-processing", {r = 0.85, g = 1.0, b = 0.35}),
    effects = unlock("imf-injection-chamber", "imf-iron-shard", "imf-copper-shard",
      "imf-iron-clump-from-shard", "imf-copper-clump-from-shard"),
    prerequisites = {"imf-ore-washing", "imf-factories-2", "sulfur-processing", "chemical-science-pack"},
    unit = {count = 200, ingredients = rgb, time = 30}
  },
  {
    type = "technology",
    name = "imf-chemical-dissolution",
    icons = tech_icon("advanced-oil-processing", {r = 1.0, g = 0.6, b = 0.9}),
    effects = unlock("imf-dissolution-chamber", "imf-crystallizer", "imf-iron-slurry", "imf-copper-slurry",
      "imf-iron-crystal", "imf-copper-crystal", "imf-iron-shard-from-crystal", "imf-copper-shard-from-crystal"),
    prerequisites = {"imf-chemical-injection", "imf-factories-3", "production-science-pack"},
    unit = {count = 300, ingredients = rgbp, time = 45}
  }
})

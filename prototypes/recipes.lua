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

local function i(name, amount) return {type = "item", name = name, amount = amount} end
local function f(name, amount) return {type = "fluid", name = name, amount = amount} end

local function build(name, time, ingredients)
  return recipe(name, nil, time, ingredients, {i(name, 1)})
end

data:extend({
  -- Materials. Productivity is allowed on every ore stage, so it compounds
  -- along the chain.
  recipe("imf-machine-casing", nil, 1, {i("iron-plate", 6)}, {i("imf-machine-casing", 1)}, {enabled = true}),

  recipe("imf-iron-dust", "imf-macerating", 2, {i("iron-ore", 1)}, {i("imf-iron-dust", 2)}, {allow_productivity = true}),
  recipe("imf-copper-dust", "imf-macerating", 2, {i("copper-ore", 1)}, {i("imf-copper-dust", 2)}, {allow_productivity = true}),
  recipe("imf-coal-dust", "imf-macerating", 2, {i("coal", 1)}, {i("imf-coal-dust", 1)}),
  recipe("imf-sand", "imf-macerating", 2, {i("stone", 1)}, {i("imf-sand", 2)}),
  recipe("imf-iron-dust-from-clump", "imf-macerating", 1, {i("imf-iron-clump", 1)}, {i("imf-iron-dust", 1)},
    {allow_productivity = true, order = "b[dust]-a[iron]-b"}),
  recipe("imf-copper-dust-from-clump", "imf-macerating", 1, {i("imf-copper-clump", 1)}, {i("imf-copper-dust", 1)},
    {allow_productivity = true, order = "b[dust]-b[copper]-b"}),

  recipe("imf-iron-plate-from-dust", "smelting", 3.2, {i("imf-iron-dust", 1)}, {i("iron-plate", 1)},
    {allow_productivity = true, subgroup = "imf-materials", order = "e[smelt]-a[iron]"}),
  recipe("imf-copper-plate-from-dust", "smelting", 3.2, {i("imf-copper-dust", 1)}, {i("copper-plate", 1)},
    {allow_productivity = true, subgroup = "imf-materials", order = "e[smelt]-b[copper]"}),
  recipe("imf-glass", "smelting", 3.2, {i("imf-sand", 2)}, {i("imf-glass", 1)}),

  recipe("imf-iron-clump", "imf-washing", 2, {i("iron-ore", 1), f("water", 20)}, {i("imf-iron-clump", 3)}, {allow_productivity = true}),
  recipe("imf-copper-clump", "imf-washing", 2, {i("copper-ore", 1), f("water", 20)}, {i("imf-copper-clump", 3)}, {allow_productivity = true}),

  -- Machines --------------------------------------------------------------
  build("imf-generator", 2, {i("imf-machine-casing", 1), i("stone-furnace", 1), i("iron-gear-wheel", 4), i("copper-plate", 4)}),
  build("imf-macerator", 2, {i("imf-machine-casing", 1), i("iron-gear-wheel", 5), i("stone", 5), i("copper-plate", 3)}),
  build("imf-electric-furnace", 2, {i("imf-machine-casing", 1), i("stone-furnace", 1), i("copper-cable", 6)}),
  build("imf-quarry", 5, {i("imf-machine-casing", 2), i("iron-gear-wheel", 10), i("electronic-circuit", 5), i("imf-electric-furnace", 1)}),
  build("imf-solar-panel", 3, {i("imf-machine-casing", 1), i("imf-glass", 3), i("imf-coal-dust", 3), i("electronic-circuit", 2)}),
  build("imf-batbox", 2, {i("wooden-chest", 1), i("copper-cable", 8), i("imf-coal-dust", 2), i("electronic-circuit", 1)}),
  build("imf-wind-turbine", 3, {i("imf-machine-casing", 1), i("iron-gear-wheel", 6), i("iron-plate", 10), i("electronic-circuit", 1)}),
  build("imf-lava-pump", 3, {i("imf-machine-casing", 1), i("pipe", 5), i("iron-gear-wheel", 5), i("electronic-circuit", 2)}),
  build("imf-geothermal-generator", 3, {i("imf-machine-casing", 1), i("imf-glass", 4), i("pipe", 5), i("iron-gear-wheel", 5), i("electronic-circuit", 2)}),
  build("imf-ore-washer", 3, {i("imf-machine-casing", 2), i("pipe", 5), i("iron-gear-wheel", 5), i("electronic-circuit", 5), i("imf-glass", 2)})
})

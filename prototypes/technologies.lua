local lib = require("prototypes.lib")
local T = lib.tints

local function unlock(...)
  local effects = {}
  for _, name in ipairs({...}) do
    effects[#effects + 1] = {type = "unlock-recipe", recipe = name}
  end
  return effects
end

local function tech_icon(file, tint)
  return {{icon = "__base__/graphics/technology/" .. file .. ".png", icon_size = 256, tint = tint}}
end

local red = {{"automation-science-pack", 1}}
local red_green = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}

data:extend({
  {
    type = "technology",
    name = "imf-iron-pickaxe",
    icons = tech_icon("steel-axe", {r = 0.8, g = 0.85, b = 1}),
    effects = {{type = "character-mining-speed", modifier = 1}},
    research_trigger = {type = "craft-item", item = "iron-plate", count = 10}
  },
  {
    type = "technology",
    name = "imf-generator",
    icons = tech_icon("steam-power", T.generator),
    effects = unlock("imf-generator", "small-electric-pole"),
    research_trigger = {type = "craft-item", item = "imf-machine-casing", count = 1}
  },
  {
    type = "technology",
    name = "imf-maceration",
    icons = tech_icon("automation-1", T.macerator),
    effects = unlock("imf-macerator", "imf-iron-dust", "imf-copper-dust", "imf-coal-dust", "imf-sand",
      "imf-iron-plate-from-dust", "imf-copper-plate-from-dust", "imf-glass"),
    prerequisites = {"imf-generator"},
    research_trigger = {type = "build-entity", entity = "imf-generator"}
  },
  {
    type = "technology",
    name = "imf-electric-smelting",
    icons = tech_icon("advanced-material-processing-2", T.furnace),
    effects = unlock("imf-electric-furnace"),
    prerequisites = {"imf-maceration", "electronics"},
    research_trigger = {type = "craft-item", item = "imf-iron-dust", count = 20}
  },
  {
    type = "technology",
    name = "imf-quarry",
    icons = tech_icon("electric-mining-drill", T.quarry),
    effects = unlock("imf-quarry"),
    prerequisites = {"imf-electric-smelting"},
    research_trigger = {type = "craft-item", item = "electronic-circuit", count = 10}
  },
  {
    type = "technology",
    name = "imf-solar-power",
    icons = tech_icon("solar-energy", T.solar),
    effects = unlock("imf-solar-panel", "imf-batbox"),
    prerequisites = {"imf-maceration", "electronics"},
    research_trigger = {type = "craft-item", item = "imf-glass", count = 5}
  },
  {
    type = "technology",
    name = "imf-wind-power",
    icons = {{icon = "__industrial-minecraft__/graphics/technology/wind-power.png", icon_size = 256}},
    effects = unlock("imf-wind-turbine"),
    prerequisites = {"automation-science-pack"},
    unit = {count = 15, ingredients = red, time = 10}
  },
  {
    type = "technology",
    name = "imf-geothermal-power",
    icons = tech_icon("steam-power", T.geothermal),
    effects = unlock("pipe", "pipe-to-ground", "imf-lava-pump", "imf-geothermal-generator"),
    prerequisites = {"automation-science-pack", "imf-solar-power"},
    unit = {count = 30, ingredients = red, time = 10}
  },
  {
    type = "technology",
    name = "imf-ore-washing",
    icons = tech_icon("fluid-handling", T.washer),
    effects = unlock("pipe", "pipe-to-ground", "offshore-pump", "imf-ore-washer", "imf-iron-clump", "imf-copper-clump",
      "imf-iron-dust-from-clump", "imf-copper-dust-from-clump"),
    prerequisites = {"logistic-science-pack", "imf-solar-power"},
    unit = {count = 75, ingredients = red_green, time = 15}
  }
})

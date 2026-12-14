-- Powah-style content: the energizing orb, crystals, and five tiers of
-- energy cells, solar panels, furnators and magmators above the starter kit.
local lib = require("prototypes.lib")

local function i(name, amount) return {type = "item", name = name, amount = amount} end

local new =
{
  {type = "recipe-category", name = "imf-energizing"},
  {type = "item-subgroup", name = "imf-powah-crystals", group = "intermediate-products", order = "b-imf-b"},
  {type = "item-subgroup", name = "imf-powah-components", group = "intermediate-products", order = "b-imf-c"},
  {type = "item-subgroup", name = "imf-powah-rods", group = "production", order = "b-imf-a"},
  {type = "item-subgroup", name = "imf-powah-cells", group = "production", order = "b-imf-b"},
  {type = "item-subgroup", name = "imf-powah-solar", group = "production", order = "b-imf-c"},
  {type = "item-subgroup", name = "imf-powah-furnators", group = "production", order = "b-imf-d"},
  {type = "item-subgroup", name = "imf-powah-magmators", group = "production", order = "b-imf-e"}
}

local function recipe(name, category, time, ingredients, extra)
  local r =
  {
    type = "recipe",
    name = name,
    categories = category and {category} or nil,
    enabled = false,
    energy_required = time,
    ingredients = ingredients,
    results = {i(name, 1)}
  }
  for k, v in pairs(extra or {}) do r[k] = v end
  return r
end

local function machine_item(name, subgroup, order, icons, stack)
  return
  {
    type = "item",
    name = name,
    icons = icons,
    subgroup = subgroup,
    order = order,
    place_result = name,
    stack_size = stack or 50
  }
end

-- Recipes in the orb are defined by the energy they need; the orb's own
-- maximum intake turns that into a crafting time.
local ORB_MW = 40

---------------------------------------------------------------------------
-- Components
---------------------------------------------------------------------------
local function component(name, order, ingredients, amount)
  new[#new + 1] =
  {
    type = "item",
    name = name,
    icon = lib.icon(name:sub(5)),
    icon_size = 64,
    subgroup = "imf-powah-components",
    order = order,
    stack_size = 100
  }
  local r = recipe(name, nil, 1, ingredients)
  r.results = {i(name, amount or 1)}
  new[#new + 1] = r
end

component("imf-dielectric-paste", "a", {i("imf-coal-dust", 2), i("imf-sand", 1)}, 2)
component("imf-dielectric-rod", "b", {i("imf-dielectric-paste", 2), i("iron-plate", 1)})
component("imf-dielectric-casing", "c", {i("imf-machine-casing", 1), i("imf-dielectric-paste", 2)})
component("imf-basic-capacitor", "d", {i("imf-dielectric-paste", 1), i("copper-cable", 2), i("iron-plate", 1)})
component("imf-photoelectric-pane", "e", {i("imf-glass", 2), i("imf-dielectric-paste", 1), i("imf-copper-dust", 1)})
component("imf-thermoelectric-plate", "f", {i("copper-plate", 2), i("imf-dielectric-paste", 1), i("imf-glass", 1)})

---------------------------------------------------------------------------
-- Energizing orb
---------------------------------------------------------------------------
do
  local tint = {r = 0.78, g = 0.6, b = 1.0}
  local icons = {{icon = lib.icon("energizing-orb"), icon_size = 64}}
  local e = lib.derive("assembling-machine", "centrifuge", "imf-energizing-orb", icons)
  e.crafting_categories = {"imf-energizing"}
  e.crafting_speed = 1
  -- The orb never draws from the grid. Energizing rods beam energy into its
  -- buffer (see control.lua), and it crafts as fast as that energy arrives.
  e.energy_usage = ORB_MW .. "MW"
  e.module_slots = 0
  e.allowed_effects = {}
  e.energy_source =
  {
    type = "electric",
    usage_priority = "secondary-input",
    input_flow_limit = "0W",
    buffer_capacity = "7MJ",
    drain = "0W",
    render_no_power_icon = false,
    render_no_network_icon = false
  }
  -- Original art: a glass sphere over a pedestal, with a pulsing core while it works.
  e.graphics_set =
  {
    animation =
    {
      layers =
      {
        {filename = lib.custom("energizing-orb-shadow"), width = 288, height = 160, scale = 0.5, shift = {0.5, -0.08}, draw_as_shadow = true},
        {filename = lib.custom("energizing-orb"), width = 224, height = 256, scale = 0.5, shift = {0, -1}}
      }
    },
    working_visualisations =
    {
      {
        fadeout = true,
        animation =
        {
          filename = lib.custom("energizing-orb-working"),
          width = 224,
          height = 256,
          frame_count = 16,
          line_length = 8,
          animation_speed = 0.4,
          scale = 0.5,
          shift = {0, -1},
          tint = tint,
          draw_as_glow = true
        }
      }
    }
  }
  e.icon_draw_specification = {shift = {0, -0.9}, scale = 0.8}
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-energizing-orb", "imf-powah-cells", "a[orb]", icons, 10)
  new[#new + 1] = recipe("imf-energizing-orb", nil, 5,
    {i("imf-dielectric-casing", 4), i("imf-glass", 10), i("steel-plate", 10), i("imf-basic-capacitor", 4)})
end

---------------------------------------------------------------------------
-- Tiers
---------------------------------------------------------------------------
local tiers =
{
  {
    id = "hardened", rod_kw = 500, crystal = "imf-energized-steel", tint = {r = 0.88, g = 0.92, b = 1.0},
    crystal_recipe = {energy_mj = 4, ingredients = {i("steel-plate", 1)}},
    cell = {"5MJ", "300kW"}, solar = "120kW",
    furnator = {"800kW", 0.8, 18}, magmator = {lava = 20, effectivity = 1.25}
  },
  {
    id = "blazing", rod_kw = 1000, crystal = "imf-blazing-crystal", tint = {r = 1.0, g = 0.72, b = 0.25},
    crystal_recipe = {energy_mj = 20, ingredients = {i("imf-obsidian", 1), i("imf-coal-dust", 2)}},
    cell = {"15MJ", "750kW"}, solar = "360kW",
    furnator = {"1.5MW", 0.85, 30}, magmator = {lava = 30, effectivity = 1.5}
  },
  {
    id = "niotic", rod_kw = 2000, crystal = "imf-niotic-crystal", tint = {r = 0.35, g = 0.85, b = 1.0},
    crystal_recipe = {energy_mj = 60, ingredients = {i("imf-blazing-crystal", 1), i("plastic-bar", 2)}},
    cell = {"40MJ", "1.5MW"}, solar = "1080kW",
    furnator = {"3MW", 0.9, 50}, magmator = {lava = 40, effectivity = 2}
  },
  {
    id = "spirited", rod_kw = 4000, crystal = "imf-spirited-crystal", tint = {r = 0.45, g = 0.95, b = 0.45},
    crystal_recipe = {energy_mj = 200, ingredients = {i("imf-niotic-crystal", 1), i("battery", 2)}},
    cell = {"100MJ", "3MW"}, solar = "3240kW",
    furnator = {"5MW", 0.95, 70}, magmator = {lava = 50, effectivity = 2.5}
  },
  {
    id = "nitro", rod_kw = 8000, crystal = "imf-nitro-crystal", tint = {r = 1.0, g = 0.32, b = 0.38},
    crystal_recipe = {energy_mj = 800, ingredients = {i("imf-spirited-crystal", 1), i("processing-unit", 1)}},
    cell = {"250MJ", "6MW"}, solar = "9720kW",
    furnator = {"8MW", 1.0, 100}, magmator = {lava = 60, effectivity = 3}
  }
}

local LAVA_KJ = 40

local kinds =
{
  {id = "energy-cell", type = "accumulator", start = "imf-batbox", set = "cell", body = lib.material.dark, subgroup = "imf-powah-cells",
    extra = {i("imf-dielectric-rod", 2)}},
  {id = "solar-panel", type = "solar-panel", start = "imf-solar-panel", set = "solar", body = {r = 0.16, g = 0.2, b = 0.36}, subgroup = "imf-powah-solar",
    extra = {i("imf-photoelectric-pane", 2)}},
  {id = "furnator", type = "burner-generator", start = "imf-generator", set = "engine", body = lib.material.dark, subgroup = "imf-powah-furnators",
    extra = {i("imf-dielectric-casing", 1)}},
  {id = "magmator", type = "generator", start = "imf-geothermal-generator", set = "engine", body = {r = 0.52, g = 0.34, b = 0.32}, subgroup = "imf-powah-magmators",
    extra = {i("imf-thermoelectric-plate", 2)}}
}

local function apply(kind, tier, e)
  if kind.id == "energy-cell" then
    e.energy_source =
    {
      type = "electric",
      buffer_capacity = tier.cell[1],
      usage_priority = "tertiary",
      input_flow_limit = tier.cell[2],
      output_flow_limit = tier.cell[2]
    }
    lib.restyle(e.chargable_graphics, lib.material.dark, tier.tint, true)
  elseif kind.id == "solar-panel" then
    e.production = tier.solar
    lib.restyle(e.picture, {r = 0.16, g = 0.2, b = 0.36}, tier.tint, true)
  elseif kind.id == "furnator" then
    e.max_power_output = tier.furnator[1]
    e.burner.effectivity = tier.furnator[2]
    e.burner.emissions_per_minute = {pollution = tier.furnator[3]}
    e.burner.fuel_inventory_size = 3
    lib.restyle(e.animation, lib.material.dark, tier.tint, true)
  else
    local m = tier.magmator
    e.fluid_usage_per_tick = m.lava / 60
    e.effectivity = m.effectivity
    e.max_power_output = (m.lava * LAVA_KJ * m.effectivity) .. "kW"
    lib.restyle(e.pictures, {r = 0.52, g = 0.34, b = 0.32}, tier.tint, true)
  end
end

for _, kind in ipairs(kinds) do
  local previous = kind.start
  data.raw[kind.type][kind.start].fast_replaceable_group = "imf-" .. kind.id
  for index, tier in ipairs(tiers) do
    local name = "imf-" .. tier.id .. "-" .. kind.id
    local icons = lib.skin_icons(kind.set, kind.body, tier.tint)
    local e = lib.derive(kind.type, kind.start, name, icons)
    apply(kind, tier, e)
    e.fast_replaceable_group = "imf-" .. kind.id
    e.max_health = (e.max_health or 150) + index * 50
    new[#new + 1] = e
    new[#new + 1] = machine_item(name, kind.subgroup, "t" .. index, icons, 20)
    local ingredients = {i(previous, 1), i("imf-" .. tier.id .. "-capacitor", 2)}
    for _, extra in ipairs(kind.extra) do ingredients[#ingredients + 1] = extra end
    new[#new + 1] = recipe(name, nil, 3, ingredients)
    previous = name
  end
end

for index, tier in ipairs(tiers) do
  new[#new + 1] =
  {
    type = "item",
    name = tier.crystal,
    icon = lib.icon(tier.crystal:sub(5)),
    icon_size = 64,
    subgroup = "imf-powah-crystals",
    order = "t" .. index,
    stack_size = 100
  }
  new[#new + 1] = recipe(tier.crystal, "imf-energizing", tier.crystal_recipe.energy_mj / ORB_MW, tier.crystal_recipe.ingredients,
    {localised_description = {"imf.energizing-cost", tostring(tier.crystal_recipe.energy_mj)}})
  local capacitor = "imf-" .. tier.id .. "-capacitor"
  new[#new + 1] =
  {
    type = "item",
    name = capacitor,
    icon = lib.icon(tier.id .. "-capacitor"),
    icon_size = 64,
    subgroup = "imf-powah-components",
    order = "t" .. index,
    stack_size = 100
  }
  new[#new + 1] = recipe(capacitor, nil, 2, {i(tier.crystal, 2), i("imf-basic-capacitor", 1)})
end

---------------------------------------------------------------------------
-- Energizing rods: draw power from the grid and beam it into a nearby orb.
---------------------------------------------------------------------------
local function energizing_rod(tier_id, kw, order, ingredients)
  local name = "imf-" .. tier_id .. "-energizing-rod"
  local icons = {{icon = lib.icon("energizing-rod-" .. tier_id), icon_size = 64}}
  new[#new + 1] =
  {
    type = "electric-energy-interface",
    name = name,
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.2, result = name},
    max_health = 100,
    corpse = "small-remnants",
    collision_box = {{-0.3, -0.3}, {0.3, 0.3}},
    selection_box = {{-0.5, -0.5}, {0.5, 0.5}},
    fast_replaceable_group = "imf-energizing-rod",
    gui_mode = "none",
    allow_copy_paste = false,
    energy_usage = "0W",
    energy_production = "0W",
    energy_source =
    {
      type = "electric",
      usage_priority = "secondary-input",
      -- One transfer interval (10 ticks) of charge, so a rod can never
      -- deliver more than its rated power.
      buffer_capacity = math.floor(kw * 1000 / 6) .. "J",
      input_flow_limit = kw .. "kW",
      render_no_power_icon = true
    },
    picture =
    {
      filename = "__industrial-minecraft__/graphics/entity/energizing-rod-" .. tier_id .. ".png",
      width = 64,
      height = 128,
      scale = 0.5,
      shift = {0, -0.6}
    },
    impact_category = "metal"
  }
  new[#new + 1] = machine_item(name, "imf-powah-rods", order, icons, 50)
  new[#new + 1] = recipe(name, nil, 2, ingredients)
end

energizing_rod("starter", 250, "t0", {i("imf-dielectric-rod", 2), i("imf-basic-capacitor", 1), i("imf-glass", 1)})
do
  local previous = "imf-starter-energizing-rod"
  for index, tier in ipairs(tiers) do
    energizing_rod(tier.id, tier.rod_kw, "t" .. index, {i(previous, 1), i("imf-" .. tier.id .. "-capacitor", 2)})
    previous = "imf-" .. tier.id .. "-energizing-rod"
  end
end

---------------------------------------------------------------------------
-- Compact reactor: uranium fuel cells straight to electricity.
---------------------------------------------------------------------------
do
  local reactor = data.raw.reactor["nuclear-reactor"]
  local tint = {r = 0.6, g = 1.0, b = 0.6}
  local icons = lib.skin_icons("reactor", lib.material.dark, tint)
  local picture = table.deepcopy(reactor.picture)
  lib.reskin(picture, "reactor", lib.material.dark, tint, true)
  local idle = table.deepcopy(picture)
  lib.restyle(idle, nil, {r = 0.2, g = 0.35, b = 0.2}, false)
  new[#new + 1] =
  {
    type = "burner-generator",
    name = "imf-reactor",
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.5, result = "imf-reactor"},
    max_health = 800,
    corpse = reactor.corpse,
    dying_explosion = reactor.dying_explosion,
    collision_box = table.deepcopy(reactor.collision_box),
    selection_box = table.deepcopy(reactor.selection_box),
    damaged_trigger_effect = table.deepcopy(reactor.damaged_trigger_effect),
    impact_category = reactor.impact_category,
    open_sound = table.deepcopy(reactor.open_sound),
    close_sound = table.deepcopy(reactor.close_sound),
    working_sound = table.deepcopy(reactor.working_sound),
    max_power_output = "30MW",
    energy_source = {type = "electric", usage_priority = "secondary-output"},
    burner =
    {
      type = "burner",
      fuel_categories = {"nuclear"},
      effectivity = 1,
      fuel_inventory_size = 1,
      burnt_inventory_size = 1
    },
    animation = picture,
    idle_animation = idle
  }
  new[#new + 1] = machine_item("imf-reactor", "imf-powah-cells", "z[reactor]", icons, 5)
  new[#new + 1] = recipe("imf-reactor", nil, 15,
    {i("imf-spirited-crystal", 20), i("steel-plate", 100), i("concrete", 100), i("advanced-circuit", 50), i("imf-machine-casing", 10)})
end

data:extend(new)

for _, kind in ipairs(kinds) do
  local previous = kind.start
  for _, tier in ipairs(tiers) do
    local name = "imf-" .. tier.id .. "-" .. kind.id
    data.raw[kind.type][previous].next_upgrade = name
    previous = name
  end
end

do
  local previous = "imf-starter-energizing-rod"
  for _, tier in ipairs(tiers) do
    local name = "imf-" .. tier.id .. "-energizing-rod"
    data.raw["electric-energy-interface"][previous].next_upgrade = name
    previous = name
  end
end

---------------------------------------------------------------------------
-- Technologies
---------------------------------------------------------------------------
local function tier_unlocks(tier, ...)
  local effects = {}
  for _, name in ipairs({...}) do effects[#effects + 1] = {type = "unlock-recipe", recipe = name} end
  effects[#effects + 1] = {type = "unlock-recipe", recipe = tier.crystal}
  effects[#effects + 1] = {type = "unlock-recipe", recipe = "imf-" .. tier.id .. "-capacitor"}
  effects[#effects + 1] = {type = "unlock-recipe", recipe = "imf-" .. tier.id .. "-energizing-rod"}
  for _, kind in ipairs(kinds) do
    effects[#effects + 1] = {type = "unlock-recipe", recipe = "imf-" .. tier.id .. "-" .. kind.id}
  end
  return effects
end

local function tech_icon(tint)
  return {{icon = "__base__/graphics/technology/electric-energy-acumulators.png", icon_size = 256, tint = tint}}
end

local rg = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}
local rgb = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}}
local rgbp = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}, {"production-science-pack", 1}}

data:extend({
  {
    type = "technology",
    name = "imf-powah-hardened",
    icons = tech_icon(tiers[1].tint),
    effects = tier_unlocks(tiers[1], "imf-energizing-orb", "imf-starter-energizing-rod", "imf-dielectric-paste", "imf-dielectric-rod",
      "imf-dielectric-casing", "imf-basic-capacitor", "imf-photoelectric-pane", "imf-thermoelectric-plate"),
    prerequisites = {"imf-solar-power", "imf-geothermal-power", "steel-processing", "logistic-science-pack"},
    unit = {count = 100, ingredients = rg, time = 15}
  },
  {
    type = "technology",
    name = "imf-powah-blazing",
    icons = tech_icon(tiers[2].tint),
    effects = tier_unlocks(tiers[2], "imf-obsidian"),
    prerequisites = {"imf-powah-hardened", "imf-ore-washing"},
    unit = {count = 200, ingredients = rg, time = 30}
  },
  {
    type = "technology",
    name = "imf-powah-niotic",
    icons = tech_icon(tiers[3].tint),
    effects = tier_unlocks(tiers[3]),
    prerequisites = {"imf-powah-blazing", "plastics", "chemical-science-pack"},
    unit = {count = 200, ingredients = rgb, time = 30}
  },
  {
    type = "technology",
    name = "imf-powah-spirited",
    icons = tech_icon(tiers[4].tint),
    effects = tier_unlocks(tiers[4]),
    prerequisites = {"imf-powah-niotic", "battery"},
    unit = {count = 300, ingredients = rgb, time = 45}
  },
  {
    type = "technology",
    name = "imf-powah-nitro",
    icons = tech_icon(tiers[5].tint),
    effects = tier_unlocks(tiers[5]),
    prerequisites = {"imf-powah-spirited", "processing-unit", "production-science-pack"},
    unit = {count = 400, ingredients = rgbp, time = 60}
  },
  {
    type = "technology",
    name = "imf-reactor",
    icons = {{icon = "__base__/graphics/technology/nuclear-power.png", icon_size = 256, tint = {r = 0.6, g = 1.0, b = 0.6}}},
    effects = {{type = "unlock-recipe", recipe = "imf-reactor"}},
    prerequisites = {"imf-powah-spirited", "nuclear-power", "concrete"},
    unit = {count = 500, ingredients = rgb, time = 45}
  }
})

---------------------------------------------------------------------------
-- The beam from an energizing rod to an orb: the game's crackling electric beam, with no damage
-- and no sound. Its art is cyan and cannot be tinted to warm colours, so the script adds the
-- rod's own colour as a glowing line and lights.
---------------------------------------------------------------------------
data:extend({append_base_electric_beam_graphics(
  {
    type = "beam",
    name = "imf-orb-beam",
    flags = {"not-on-map"},
    hidden = true,
    width = 0.5,
    damage_interval = 20,
    random_target_offset = false,
    action_triggered_automatically = false
  }, "additive-soft", {"trilinear-filtering"}, nil, nil)})

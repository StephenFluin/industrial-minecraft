local lib = require("prototypes.lib")
local T = lib.tints
local M = lib.material

-- Accent colours for the starter machines.
local A =
{
  fire = {r = 1.0, g = 0.55, b = 0.18},
  steel = {r = 0.45, g = 0.6, b = 0.95},
  copper = {r = 1.0, g = 0.6, b = 0.3},
  water = {r = 0.3, g = 0.62, b = 1.0},
  black = {r = 0.1, g = 0.1, b = 0.1},
  frame = {r = 0.78, g = 0.8, b = 0.85},
  lava = {r = 1.0, g = 0.5, b = 0.1}
}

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

local new = {}

---------------------------------------------------------------------------
-- Burner generator: burns anything, makes power, no water needed.
---------------------------------------------------------------------------
do
  local engine = data.raw.generator["steam-engine"]
  local icons = lib.skin_icons("engine", M.iron, A.fire)
  local north = table.deepcopy(engine.pictures.north.animation)
  local east = table.deepcopy(engine.pictures.east.animation)
  lib.reskin(north, "engine", M.iron, A.fire)
  lib.reskin(east, "engine", M.iron, A.fire)
  new[#new + 1] =
  {
    type = "burner-generator",
    name = "imf-generator",
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.3, result = "imf-generator"},
    max_health = 300,
    corpse = engine.corpse,
    dying_explosion = engine.dying_explosion,
    resistances = table.deepcopy(engine.resistances),
    collision_box = table.deepcopy(engine.collision_box),
    selection_box = table.deepcopy(engine.selection_box),
    damaged_trigger_effect = table.deepcopy(engine.damaged_trigger_effect),
    impact_category = engine.impact_category,
    open_sound = table.deepcopy(engine.open_sound),
    close_sound = table.deepcopy(engine.close_sound),
    working_sound = table.deepcopy(engine.working_sound),
    max_power_output = "400kW",
    energy_source = {type = "electric", usage_priority = "secondary-output"},
    burner =
    {
      type = "burner",
      fuel_categories = {"chemical"},
      effectivity = 0.75,
      fuel_inventory_size = 2,
      emissions_per_minute = {pollution = 10},
      smoke =
      {
        {
          name = "smoke",
          north_position = {0.9, 0.0},
          east_position = {-2.0, -2.0},
          frequency = 8,
          starting_vertical_speed = 0.08,
          starting_frame_deviation = 60
        }
      }
    },
    animation = {north = north, east = east, south = north, west = east},
    idle_animation = nil
  }
  new[#new + 1] = machine_item("imf-generator", "imf-power", "a[generator]", icons, 20)
end

---------------------------------------------------------------------------
-- Macerator: a furnace-style machine, just feed it ore.
---------------------------------------------------------------------------
do
  local icons = lib.rendered_icons("crusher", M.iron, A.steel)
  local e = lib.derive("assembling-machine", "assembling-machine-1", "imf-macerator", icons)
  e.type = "furnace"
  e.crafting_categories = {"imf-macerating"}
  e.crafting_speed = 1
  e.energy_usage = "75kW"
  e.energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 2}}
  e.source_inventory_size = 1
  e.result_inventory_size = 1
  e.module_slots = 0
  e.fluid_boxes = nil
  e.fluid_boxes_off_when_no_fluid_recipe = nil
  e.ingredient_count = nil
  -- Rendered from a 3D model: an open hopper with two toothed rollers.
  e.graphics_set = lib.rendered_set("crusher", M.iron, A.steel)
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-macerator", "imf-machines", "a[macerator]", icons)
end

---------------------------------------------------------------------------
-- Basic electric furnace: stone-furnace speed, no fuel.
---------------------------------------------------------------------------
do
  local icons = lib.rendered_icons("smelter", M.iron, A.copper)
  local e = lib.derive("furnace", "electric-furnace", "imf-electric-furnace", icons)
  e.crafting_speed = 1
  e.energy_usage = "90kW"
  e.module_slots = 0
  e.energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 0.5}}
  e.fast_replaceable_group = "furnace"
  e.next_upgrade = nil
  -- stack top in the model is 0.92 tiles right and 1.32 up; the smoke sprite is 94 px tall
  e.graphics_set = lib.rendered_set("smelter", M.iron, A.copper, nil, {flicker = true, smoke = {shift = {0.92, -2.6}}})
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-electric-furnace", "imf-machines", "b[electric-furnace]", icons)
end

---------------------------------------------------------------------------
-- Ore washer: 3x ore processing with water.
---------------------------------------------------------------------------
do
  local icons = lib.rendered_icons("washer", M.mek, A.water)
  local e = lib.derive("assembling-machine", "chemical-plant", "imf-ore-washer", icons)
  e.crafting_categories = {"imf-washing"}
  e.crafting_speed = 1
  e.energy_usage = "150kW"
  e.module_slots = 2
  e.allowed_effects = {"consumption", "speed", "productivity", "pollution", "quality"}
  e.energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 3}}
  e.graphics_set = lib.rendered_set("washer", M.mek, A.water)
  lib.add_pipes(e)
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-ore-washer", "imf-machines", "c[ore-washer]", icons)
end

---------------------------------------------------------------------------
-- Quarry: one machine, a whole area.
---------------------------------------------------------------------------
do
  local radius = settings.startup["imf-quarry-radius"].value
  local icons = lib.skin_icons("drill", M.hazard, A.black)
  local e = lib.derive("mining-drill", "electric-mining-drill", "imf-quarry", icons)
  e.resource_searching_radius = radius + 0.49
  e.mining_speed = 1
  e.energy_usage = "350kW"
  e.module_slots = 2
  e.max_health = 500
  e.energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 15}}
  -- BuildCraft colours: hazard yellow with black trim.
  lib.reskin(e.graphics_set, "drill", M.hazard, A.black)
  lib.reskin(e.wet_mining_graphics_set, "drill", M.hazard, A.black)
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-quarry", "imf-machines", "d[quarry]", icons, 10)
end

---------------------------------------------------------------------------
-- Basic solar panel and BatBox.
---------------------------------------------------------------------------
do
  local icons = lib.skin_icons("solar", M.cells, A.frame)
  local e = lib.derive("solar-panel", "solar-panel", "imf-solar-panel", icons)
  e.production = "40kW"
  e.max_health = 120
  lib.reskin(e.picture, "solar", M.cells, A.frame)
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-solar-panel", "imf-power", "b[solar]", icons)
end

do
  local icons = lib.skin_icons("cell", M.wood, A.copper)
  local e = lib.derive("accumulator", "accumulator", "imf-batbox", icons)
  e.max_health = 100
  e.energy_source =
  {
    type = "electric",
    buffer_capacity = "1MJ",
    usage_priority = "tertiary",
    input_flow_limit = "60kW",
    output_flow_limit = "60kW"
  }
  lib.reskin(e.chargable_graphics, "cell", M.wood, A.copper)
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-batbox", "imf-power", "c[batbox]", icons)
end

---------------------------------------------------------------------------
-- Wind turbine: output follows the (scripted) wind.
---------------------------------------------------------------------------
do
  local icons = {{icon = lib.icon("wind-turbine"), icon_size = 64}}
  new[#new + 1] =
  {
    type = "electric-energy-interface",
    name = "imf-wind-turbine",
    icons = icons,
    flags = {"placeable-neutral", "player-creation"},
    minable = {mining_time = 0.3, result = "imf-wind-turbine"},
    max_health = 200,
    corpse = "medium-remnants",
    dying_explosion = "medium-explosion",
    collision_box = {{-1.2, -1.2}, {1.2, 1.2}},
    selection_box = {{-1.5, -1.5}, {1.5, 1.5}},
    gui_mode = "none",
    allow_copy_paste = false,
    energy_production = "24kW",
    energy_source =
    {
      type = "electric",
      usage_priority = "primary-output",
      buffer_capacity = "40kJ",
      output_flow_limit = "40kW",
      render_no_power_icon = false
    },
    continuous_animation = true,
    animation =
    {
      layers =
      {
        {
          filename = "__industrial-minecraft__/graphics/entity/wind-turbine-shadow.png",
          width = 320,
          height = 160,
          frame_count = 1,
          repeat_count = 24,
          draw_as_shadow = true,
          shift = {1.7, 0.6},
          scale = 0.5
        },
        {
          filename = "__industrial-minecraft__/graphics/entity/wind-turbine.png",
          width = 224,
          height = 320,
          frame_count = 24,
          line_length = 6,
          animation_speed = 0.5,
          shift = {0, -1.1},
          scale = 0.5
        }
      }
    },
    impact_category = "metal",
    working_sound =
    {
      sound = {filename = "__base__/sound/accumulator-working.ogg", volume = 0.25},
      max_sounds_per_prototype = 3
    }
  }
  new[#new + 1] = machine_item("imf-wind-turbine", "imf-power", "d[wind]", icons)
end

---------------------------------------------------------------------------
-- Lava pump and geothermal generator.
---------------------------------------------------------------------------
do
  local icons = lib.skin_icons("pumpjack", M.basalt, A.lava)
  local e = lib.derive("mining-drill", "pumpjack", "imf-lava-pump", icons)
  e.resource_categories = {"imf-lava"}
  e.energy_usage = "60kW"
  e.module_slots = 0
  e.energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 2}}
  lib.reskin(e.graphics_set, "pumpjack", M.basalt, A.lava, true)
  lib.reskin(e.base_picture, "pumpjack", M.basalt, A.lava, true)
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-lava-pump", "imf-power", "e[lava-pump]", icons, 20)
end

do
  local icons = lib.skin_icons("engine", M.basalt, A.lava)
  local e = lib.derive("generator", "steam-engine", "imf-geothermal-generator", icons)
  e.burns_fluid = true
  e.scale_fluid_usage = true
  e.fluid_usage_per_tick = 0.25
  e.effectivity = 1
  e.max_power_output = "600kW"
  e.maximum_temperature = 1200
  e.minimum_input_temperature = nil
  e.fluid_box.filter = "imf-lava"
  e.fluid_box.minimum_temperature = nil
  e.smoke = nil
  lib.reskin(e.pictures, "engine", M.basalt, A.lava, true)
  new[#new + 1] = e
  new[#new + 1] = machine_item("imf-geothermal-generator", "imf-power", "f[geothermal]", icons, 20)
end

data:extend(new)

-- Ordinary pumpjacks can tap lava vents too once you have them.
local pumpjack = data.raw["mining-drill"]["pumpjack"]
if pumpjack and pumpjack.resource_categories then
  table.insert(pumpjack.resource_categories, "imf-lava")
end

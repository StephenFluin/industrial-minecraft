local lib = require("prototypes.lib")
local resource_autoplace = require("resource-autoplace")

local starting = settings.startup["imf-starting-lava"].value

data:extend({
  {
    type = "fluid",
    name = "imf-lava",
    icon = lib.icon("lava"),
    icon_size = 64,
    subgroup = "fluid",
    order = "a[fluid]-z[imf-lava]",
    default_temperature = 1200,
    max_temperature = 1200,
    heat_capacity = "0.01kJ",
    fuel_value = "40kJ",
    base_color = {r = 0.95, g = 0.35, b = 0.05},
    flow_color = {r = 1.0, g = 0.75, b = 0.2}
  },
  {
    type = "autoplace-control",
    name = "imf-lava-vent",
    localised_name = {"", "[entity=imf-lava-vent] ", {"entity-name.imf-lava-vent"}},
    richness = true,
    order = "a-z[imf-lava]",
    category = "resource"
  }
})

resource_autoplace.initialize_patch_set("imf-lava-vent", starting)

local vent = table.deepcopy(data.raw.resource["crude-oil"])
vent.name = "imf-lava-vent"
vent.icon = nil
vent.icons = {{icon = "__industrial-minecraft__/graphics/icons/base/lava-vent.png", icon_size = 64}}
vent.category = "imf-lava"
vent.order = "a-z[imf-lava]"
vent.minimum = 150000
vent.normal = 300000
vent.infinite_depletion_amount = 5
vent.minable =
{
  mining_time = 1,
  results = {{type = "fluid", name = "imf-lava", amount = 10}}
}
vent.map_color = {r = 1.0, g = 0.4, b = 0.0}
vent.factoriopedia_simulation = nil
vent.autoplace = resource_autoplace.resource_autoplace_settings
{
  name = "imf-lava-vent",
  order = "c",
  base_density = 6,
  base_spots_per_km2 = 2.2,
  random_probability = 1 / 48,
  random_spot_size_minimum = 1,
  random_spot_size_maximum = 1,
  additional_richness = 220000,
  has_starting_area_placement = starting,
  regular_rq_factor_multiplier = 1,
  starting_rq_factor_multiplier = 1
}
-- The oil sprites, gradient-mapped into molten rock.
lib.reskin(vent.stages, "lava-vent")
lib.reskin(vent.stateless_visualisation, "lava-vent")
data:extend({vent})

-- Lava vents generate on Nauvis.
local nauvis = data.raw.planet and data.raw.planet.nauvis
if nauvis and nauvis.map_gen_settings then
  local mgs = nauvis.map_gen_settings
  mgs.autoplace_controls = mgs.autoplace_controls or {}
  mgs.autoplace_controls["imf-lava-vent"] = {}
  mgs.autoplace_settings = mgs.autoplace_settings or {}
  mgs.autoplace_settings.entity = mgs.autoplace_settings.entity or {settings = {}}
  mgs.autoplace_settings.entity.settings["imf-lava-vent"] = {}
end

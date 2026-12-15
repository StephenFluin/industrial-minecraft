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
  {type = "item-subgroup", name = "imf-storage-disks", group = "logistics", order = "z-imf-b"},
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
  -- Rendered from a 3D model: a small data centre of server racks around a core.
  local icons = lib.rendered_icons("controller", nil, RS_TINT)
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
    animation = lib.rendered("controller", nil, RS_TINT, true, true),
    continuous_animation = true,
    radius_visualisation_specification =
    {
      -- a flat colour, as the game's own range overlays use, so the square is evenly shaded
      sprite = {filename = "__base__/graphics/entity/electric-mining-drill/electric-mining-drill-radius-visualization.png", width = 12, height = 12},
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
  local icons = lib.rendered_icons("interface", nil, RS_TINT)
  -- Up to 0.10 the interface was a linked chest with a fixed 480 slots, the unusable ones barred in
  -- red. That prototype stays, hidden, so old saves load; the script swaps each one for a terminal.
  local legacy = lib.derive("linked-container", "linked-chest", "imf-storage-interface", icons)
  legacy.hidden = true
  legacy.hidden_in_factoriopedia = true
  legacy.gui_mode = "none"
  legacy.inventory_size = shared.rs.max_slots
  legacy.inventory_type = "with_bar"
  legacy.picture = lib.rendered("interface", nil, RS_TINT, true, true)
  legacy.placeable_by = {item = "imf-storage-interface", count = 1}
  new[#new + 1] = legacy

  -- The interface is a proxy onto the network's hidden store.
  local e = lib.derive("proxy-container", "proxy-container", "imf-storage-terminal", icons)
  e.hidden = nil
  e.hidden_in_factoriopedia = nil
  e.flags = {"placeable-neutral", "player-creation"}
  e.minable = {mining_time = 0.2, result = "imf-storage-interface"}
  e.max_health = legacy.max_health
  e.corpse = legacy.corpse
  e.dying_explosion = legacy.dying_explosion
  e.collision_box = table.deepcopy(legacy.collision_box)
  e.selection_box = table.deepcopy(legacy.selection_box)
  e.open_sound = legacy.open_sound
  e.close_sound = legacy.close_sound
  e.impact_category = legacy.impact_category
  e.circuit_wire_max_distance = legacy.circuit_wire_max_distance
  e.draw_inventory_content = false
  e.picture = lib.rendered("interface", nil, RS_TINT, true, true)
  new[#new + 1] = e
  placeable("imf-storage-interface", "b", icons)
  new[#new].place_result = "imf-storage-terminal"

  -- Logistic storage interface: a storage chest for robots. The script sweeps what robots drop
  -- off into the network, and stocks it with whatever the robot network is asking for.
  do
    local tint = {r = 1.0, g = 0.78, b = 0.3}
    local logistic_icons = lib.rendered_icons("interface", nil, tint)
    local chest = lib.derive("logistic-container", "storage-chest", "imf-logistic-interface", logistic_icons)
    chest.inventory_size = 40
    chest.animation = nil
    chest.picture = lib.rendered("interface", nil, tint, true, true)
    chest.max_health = legacy.max_health
    chest.corpse = legacy.corpse
    chest.dying_explosion = legacy.dying_explosion
    new[#new + 1] = chest
    placeable("imf-logistic-interface", "b2", logistic_icons)
    recipe("imf-logistic-interface", nil, 5,
      {i("imf-storage-interface", 1), i("imf-advanced-processor", 1), i("advanced-circuit", 2)})
  end

  -- The hidden store. Each slot holds any amount of one item; the script limits the total.
  new[#new + 1] =
  {
    type = "container",
    name = "imf-storage-vault",
    localised_name = {"entity-name.imf-storage-terminal"},
    icons = icons,
    hidden = true,
    hidden_in_factoriopedia = true,
    flags = {"not-on-map", "placeable-off-grid", "not-blueprintable", "not-deconstructable", "not-flammable",
      "not-repairable", "not-upgradable", "not-in-kill-statistics", "hide-alt-info"},
    selectable_in_game = false,
    max_health = 1000,
    collision_box = {{-0.1, -0.1}, {0.1, 0.1}},
    collision_mask = {layers = {}},
    inventory_size = shared.rs.vault_slots,
    inventory_type = "with_custom_stack_size",
    inventory_properties = {stack_size_min = 1000000000, stack_size_max = 1000000000, with_bar = true},
    picture = util.empty_sprite()
  }

  -- The slot-based stores of 0.11 and 0.12, kept so those saves load and can be converted.
  for size = shared.rs.slot_step, shared.rs.max_slots, shared.rs.slot_step do
    new[#new + 1] =
    {
      type = "container",
      name = "imf-storage-vault-" .. size,
      localised_name = {"entity-name.imf-storage-terminal"},
      icons = icons,
      hidden = true,
      hidden_in_factoriopedia = true,
      flags = {"not-on-map", "placeable-off-grid", "not-blueprintable", "not-deconstructable", "not-flammable",
        "not-repairable", "not-upgradable", "not-in-kill-statistics", "hide-alt-info"},
      selectable_in_game = false,
      max_health = 1000,
      collision_box = {{-0.1, -0.1}, {0.1, 0.1}},
      collision_mask = {layers = {}},
      inventory_size = size,
      inventory_type = "normal",
      picture = util.empty_sprite()
    }
  end

  -- The controller's upgrade slots: a hidden container on top of it, opened with the open key.
  new[#new + 1] =
  {
    type = "container",
    name = "imf-storage-controller-slots",
    localised_name = {"entity-name.imf-storage-controller"},
    icons = lib.rendered_icons("controller", nil, RS_TINT),
    hidden = true,
    hidden_in_factoriopedia = true,
    flags = {"not-on-map", "placeable-off-grid", "not-blueprintable", "not-deconstructable", "not-flammable",
      "not-repairable", "not-upgradable", "not-in-kill-statistics", "hide-alt-info"},
    selectable_in_game = false,
    max_health = 1000,
    collision_box = {{-0.1, -0.1}, {0.1, 0.1}},
    collision_mask = {layers = {}},
    inventory_size = shared.rs.max_range_upgrades + 2,   -- then a planetary link and a quantum link
    inventory_type = "with_filters_and_bar",
    picture = util.empty_sprite()
  }
  new[#new + 1] = {type = "custom-input", name = "imf-open-controller", key_sequence = "", linked_game_control = "open-gui"}

  -- Range upgrade: a card that goes in the controller's slots.
  new[#new + 1] =
  {
    type = "item",
    name = "imf-range-upgrade",
    icons =
    {
      {icon = lib.icon("advanced-processor"), icon_size = 64, tint = RS_TINT},
      {icon = "__base__/graphics/icons/radar.png", icon_size = 64, scale = 0.3, shift = {8, 8}}
    },
    subgroup = "imf-storage",
    order = "f1",
    stack_size = 1,
    localised_description = {"imf.range-upgrade-description", tostring(shared.rs.range_per_upgrade),
      tostring(shared.rs.max_range_upgrades)}
  }
  -- Planetary link: goes in the controller's fifth slot and joins its network to its planet's store.
  new[#new + 1] =
  {
    type = "item",
    name = "imf-planetary-link",
    icons =
    {
      {icon = lib.icon("basic-processor"), icon_size = 64, tint = {r = 0.45, g = 1.0, b = 0.55}},
      {icon = "__base__/graphics/icons/radar.png", icon_size = 64, scale = 0.3, shift = {8, 8}}
    },
    subgroup = "imf-storage",
    order = "f2-a",
    stack_size = 1,
    localised_description = {"imf.planetary-link-description", tostring(shared.rs.planetary_kw)}
  }
  recipe("imf-planetary-link", nil, 5, {i("imf-basic-processor", 2), i("imf-quartz-enriched-iron", 4), i("copper-cable", 10)})
  -- Quantum link: goes in the controller's last slot and joins its network to the shared store.
  new[#new + 1] =
  {
    type = "item",
    name = "imf-quantum-link",
    icons =
    {
      {icon = lib.icon("advanced-processor"), icon_size = 64, tint = {r = 0.35, g = 0.95, b = 1.0}},
      {icon = "__base__/graphics/icons/beacon.png", icon_size = 64, scale = 0.3, shift = {8, 8}}
    },
    subgroup = "imf-storage",
    order = "f2-b",
    stack_size = 1,
    localised_description = {"imf.quantum-link-description", tostring(shared.rs.quantum_kw)}
  }
  recipe("imf-quantum-link", nil, 10, {i("imf-advanced-processor", 2), i("imf-quartz-enriched-iron", 4), i("advanced-circuit", 5)})
  -- Speed upgrade: goes in an importer's or exporter's speed slots.
  new[#new + 1] =
  {
    type = "item",
    name = "imf-speed-upgrade",
    icons =
    {
      {icon = lib.icon("advanced-processor"), icon_size = 64, tint = {r = 1.0, g = 0.75, b = 0.35}},
      {icon = "__base__/graphics/icons/speed-module.png", icon_size = 64, scale = 0.3, shift = {8, 8}}
    },
    subgroup = "imf-storage",
    order = "f2",
    stack_size = 10,
    localised_description = {"imf.speed-upgrade-description", tostring(shared.rs.max_speed_upgrades)}
  }
  recipe("imf-speed-upgrade", nil, 5, {i("imf-advanced-processor", 2), i("imf-quartz-enriched-iron", 4), i("electric-engine-unit", 2)})
  recipe("imf-range-upgrade", nil, 5, {i("imf-advanced-processor", 2), i("imf-quartz-enriched-iron", 4), i("copper-cable", 10)})
  recipe("imf-storage-interface", nil, 3, {i("iron-chest", 1), i("imf-quartz-enriched-iron", 4), i("imf-basic-processor", 1)})
end

---------------------------------------------------------------------------
-- Disk drive: a cabinet that holds storage disks. The disks inside set the network's capacity.
---------------------------------------------------------------------------
local chest = data.raw.container["steel-chest"]
do
  local icons = lib.rendered_icons("disk-drive", nil, RS_TINT)
  local e = lib.derive("container", "steel-chest", "imf-disk-drive", icons)
  e.inventory_size = shared.rs.drive_slots
  e.inventory_type = "normal"
  e.fast_replaceable_group = nil
  e.next_upgrade = nil
  e.picture = lib.rendered("disk-drive", nil, RS_TINT, true, true)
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
    subgroup = "imf-storage-disks",
    order = "d" .. index,
    stack_size = 10,
    localised_description = {"imf.disk-description", util.format_number(disk.items), tostring(disk.kw)}
  }
  if index == 1 then
    recipe(name, nil, 3, {i("imf-quartz-enriched-iron", 4), i("imf-glass", 2), i("imf-basic-processor", 1)})
  else
    local ingredients = {i(previous, 3), i(index > 2 and "imf-advanced-processor" or "imf-basic-processor", index > 3 and 2 or 1)}
    -- from 256k up, processing units too: one more for each tier
    if index > 4 then ingredients[#ingredients + 1] = i("processing-unit", index - 4) end
    recipe(name, nil, 3, ingredients)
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
  local model = name:sub(13)   -- "importer" / "exporter"
  local icons = lib.rendered_icons(model, nil, tint)
  local e = lib.derive("inserter", "fast-inserter", name, icons)
  e.platform_picture = lib.rendered_4way(model, tint, true)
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

---------------------------------------------------------------------------
-- Request monitor: lists what the network's exporters ask for and the network has none of, with
-- how many exporters are waiting on each, and puts the same list out on the circuit network. It is
-- a constant combinator whose signals the script writes; opening it shows the list instead.
---------------------------------------------------------------------------
do
  local icons = lib.rendered_icons("request-monitor", nil, RS_TINT)
  local e = lib.derive("constant-combinator", "constant-combinator", "imf-request-monitor", icons)
  e.flags = {"placeable-neutral", "player-creation", "not-rotatable"}
  local picture = lib.rendered("request-monitor", nil, RS_TINT, true, true)
  e.sprites = {north = picture, east = picture, south = picture, west = picture}
  e.activity_led_sprites = nil
  e.max_health = 150
  new[#new + 1] = e
  placeable("imf-request-monitor", "e3", icons)
  recipe("imf-request-monitor", nil, 2, {i("imf-quartz-enriched-iron", 2), i("imf-basic-processor", 1), i("imf-glass", 2)})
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
      "imf-storage-interface", "imf-logistic-interface", "imf-range-upgrade", "imf-disk-drive", "imf-storage-disk-1k", "imf-storage-disk-4k", "imf-storage-importer",
      "imf-storage-exporter", "imf-request-monitor", "imf-planetary-link", "imf-quantum-link"),
    prerequisites = {"imf-factories-1", "advanced-circuit"},
    unit = {count = 150, ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}, time = 30}
  },
  {
    type = "technology",
    name = "imf-refined-storage-2",
    icons = {{icon = "__base__/graphics/technology/logistic-system.png", icon_size = 256, tint = {r = 0.75, g = 0.55, b = 1.0}}},
    effects = unlock("imf-storage-disk-16k", "imf-storage-disk-64k", "imf-speed-upgrade"),
    prerequisites = {"imf-refined-storage-1", "chemical-science-pack"},
    unit =
    {
      count = 250,
      ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1}},
      time = 30
    }
  },
  {
    type = "technology",
    name = "imf-refined-storage-3",
    icons = {{icon = "__base__/graphics/technology/logistic-system.png", icon_size = 256, tint = {r = 1.0, g = 0.55, b = 0.35}}},
    effects = unlock("imf-storage-disk-256k", "imf-storage-disk-1024k"),
    prerequisites = {"imf-refined-storage-2", "processing-unit", "production-science-pack"},
    unit =
    {
      count = 400,
      ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1},
        {"production-science-pack", 1}},
      time = 45
    }
  },
  {
    type = "technology",
    name = "imf-refined-storage-4",
    icons = {{icon = "__base__/graphics/technology/logistic-system.png", icon_size = 256, tint = {r = 0.47, g = 0.94, b = 0.9}}},
    effects = unlock("imf-storage-disk-4096k", "imf-storage-disk-16384k"),
    prerequisites = {"imf-refined-storage-3", "utility-science-pack"},
    unit =
    {
      count = 600,
      ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1},
        {"production-science-pack", 1}, {"utility-science-pack", 1}},
      time = 60
    }
  }
})

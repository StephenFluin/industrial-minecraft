-- Industrial Minecraft for Factorio: runtime script.
--   * swaps the freeplay starting kit (no burner mining drill)
--   * draws the quarry frame and its working "arm"
--   * drives wind turbine output from a slowly drifting wind speed
--   * beams power from energizing rods into energizing orbs
--   * runs the storage network and the flux network (see scripts/)

local storage_network = require("scripts.storage_network")
local flux_network = require("scripts.flux")
local modules = {storage_network, flux_network}

local QUARRY = "imf-quarry"
local TURBINE = "imf-wind-turbine"
local TURBINE_MAX_WATTS = 40000
local WIND_INTERVAL = 300
local ARM_INTERVAL = 20

local ORB = "imf-energizing-orb"
local ORB_INTERVAL = 10
local ORB_RANGE = 4.5 -- rods within this many tiles (square) of the orb feed it
local ORB_MAX_RODS = 6
-- Where beams start and end, as screen offsets from the entity's position: the crystal on top of a rod and
-- the core inside the orb's glass (printed by tools/render_machines.py when the models are rendered).
local ROD_TIP = {0, -1.42}
local ORB_CORE = {0, -1.38}
local ROD_TIERS =
{
  {id = "starter", kw = 250, color = {r = 0.7, g = 0.72, b = 0.78}},
  {id = "hardened", kw = 500, color = {r = 0.88, g = 0.92, b = 1.0}},
  {id = "blazing", kw = 1000, color = {r = 1.0, g = 0.65, b = 0.15}},
  {id = "niotic", kw = 2000, color = {r = 0.3, g = 0.8, b = 1.0}},
  {id = "spirited", kw = 4000, color = {r = 0.4, g = 0.9, b = 0.4}},
  {id = "nitro", kw = 8000, color = {r = 1.0, g = 0.25, b = 0.3}}
}
local ROD_NAMES, ROD_INFO = {}, {}
for _, tier in ipairs(ROD_TIERS) do
  local name = "imf-" .. tier.id .. "-energizing-rod"
  ROD_NAMES[#ROD_NAMES + 1] = name
  ROD_INFO[name] = tier
end

local FRAME_COLOR = {r = 1, g = 0.8, b = 0.1, a = 0.9}
local ARM_COLOR = {r = 1, g = 0.85, b = 0.2, a = 0.8}

local function setup_storage()
  storage.quarries = storage.quarries or {}
  storage.turbines = storage.turbines or {}
  storage.orbs = storage.orbs or {}
  storage.wind = storage.wind or 0.6
  storage.wind_target = storage.wind_target or 0.6
  for _, module in ipairs(modules) do module.setup() end
end

---------------------------------------------------------------------------
-- Starting kit
---------------------------------------------------------------------------

local function setup_freeplay()
  if not remote.interfaces["freeplay"] then return end
  local freeplay = remote.interfaces["freeplay"]
  if freeplay.get_created_items and freeplay.set_created_items then
    local items = remote.call("freeplay", "get_created_items")
    if settings.startup["imf-remove-burner-drill"].value then
      items["burner-mining-drill"] = nil
    end
    items["stone-furnace"] = math.max(items["stone-furnace"] or 0, 1)
    items["wood"] = math.max(items["wood"] or 0, 10)
    remote.call("freeplay", "set_created_items", items)
  end
end

---------------------------------------------------------------------------
-- Quarry
---------------------------------------------------------------------------

local function register_quarry(entity)
  local radius = entity.prototype.mining_drill_radius or 12.49
  local frame = rendering.draw_rectangle{
    color = FRAME_COLOR,
    width = 3,
    filled = false,
    left_top = {entity = entity, offset = {-radius, -radius}},
    right_bottom = {entity = entity, offset = {radius, radius}},
    surface = entity.surface,
    draw_on_ground = true,
    forces = {entity.force},
    visible = settings.global["imf-quarry-effects"].value
  }
  -- Black dashes over the yellow outline make a hazard-striped frame.
  local stripes = {}
  local corners = {{-radius, -radius}, {radius, -radius}, {radius, radius}, {-radius, radius}}
  for index = 1, 4 do
    stripes[index] = rendering.draw_line{
      color = {r = 0.05, g = 0.05, b = 0.05, a = 0.85},
      width = 3,
      dash_length = 0.5,
      gap_length = 0.5,
      from = {entity = entity, offset = corners[index]},
      to = {entity = entity, offset = corners[index % 4 + 1]},
      surface = entity.surface,
      draw_on_ground = true,
      forces = {entity.force},
      visible = settings.global["imf-quarry-effects"].value
    }
  end
  storage.quarries[entity.unit_number] = {entity = entity, frame = frame, stripes = stripes}
end

local function update_quarry_arms()
  if not settings.global["imf-quarry-effects"].value then return end
  for unit_number, quarry in pairs(storage.quarries) do
    local entity = quarry.entity
    if not entity.valid then
      storage.quarries[unit_number] = nil
    elseif entity.status == defines.entity_status.working then
      local target = entity.mining_target
      if target and target.valid then
        local surface = entity.surface
        local from = entity.position
        local to = target.position
        -- A two-segment gantry, like the arm of a BuildCraft quarry.
        local corner = {x = to.x, y = from.y}
        local ttl = ARM_INTERVAL + 1
        rendering.draw_line{color = ARM_COLOR, width = 2, from = from, to = corner, surface = surface, time_to_live = ttl, forces = {entity.force}}
        rendering.draw_line{color = ARM_COLOR, width = 2, from = corner, to = to, surface = surface, time_to_live = ttl, forces = {entity.force}}
        rendering.draw_circle{color = ARM_COLOR, radius = 0.25, width = 2, filled = false, target = to, surface = surface, time_to_live = ttl, forces = {entity.force}}
      end
    end
  end
end

local function refresh_quarry_frames()
  local visible = settings.global["imf-quarry-effects"].value
  for _, quarry in pairs(storage.quarries) do
    if quarry.frame and quarry.frame.valid then quarry.frame.visible = visible end
    for _, stripe in pairs(quarry.stripes or {}) do
      if stripe.valid then stripe.visible = visible end
    end
  end
end

---------------------------------------------------------------------------
-- Wind
---------------------------------------------------------------------------

local function apply_wind(entity)
  local wind = storage.wind
  if entity.surface.platform then wind = 0 end -- no air in space
  entity.power_production = TURBINE_MAX_WATTS * wind / 60
  local diode = defines.entity_status_diode.green
  if wind < 0.35 then diode = defines.entity_status_diode.yellow end
  if wind <= 0 then diode = defines.entity_status_diode.red end
  entity.custom_status = {diode = diode, label = {"imf.wind-status", math.floor(wind * 100 + 0.5)}}
end

local function update_wind()
  -- Drift towards a target that itself wanders between calm and gale.
  if math.random() < 0.15 then
    storage.wind_target = 0.15 + math.random() * 0.85
  end
  storage.wind = storage.wind + (storage.wind_target - storage.wind) * 0.2
  for unit_number, entity in pairs(storage.turbines) do
    if entity.valid then
      apply_wind(entity)
    else
      storage.turbines[unit_number] = nil
    end
  end
end

---------------------------------------------------------------------------
-- Energizing orb
---------------------------------------------------------------------------

-- Find the (up to six, strongest first) rods around an orb.
local function scan_orb(orb)
  local entity = orb.entity
  local pos = entity.position
  local rods = entity.surface.find_entities_filtered{
    name = ROD_NAMES,
    force = entity.force,
    area = {{pos.x - ORB_RANGE, pos.y - ORB_RANGE}, {pos.x + ORB_RANGE, pos.y + ORB_RANGE}}
  }
  table.sort(rods, function(a, b)
    local ka, kb = ROD_INFO[a.name].kw, ROD_INFO[b.name].kw
    if ka ~= kb then return ka > kb end
    return a.unit_number < b.unit_number
  end)
  local kw = 0
  orb.rods = {}
  for index = 1, math.min(#rods, ORB_MAX_RODS) do
    orb.rods[index] = rods[index]
    kw = kw + ROD_INFO[rods[index].name].kw
  end
  if #orb.rods == 0 then
    entity.custom_status = {diode = defines.entity_status_diode.red, label = {"imf.orb-no-rods"}}
  else
    entity.custom_status = {
      diode = defines.entity_status_diode.green,
      label = {"imf.orb-status", #orb.rods, ORB_MAX_RODS, string.format("%.2f", kw / 1000)}
    }
  end
end

local function register_orb(entity)
  local orb = {entity = entity, rods = {}, next_scan = 0}
  storage.orbs[entity.unit_number] = orb
  scan_orb(orb)
end

local function update_orbs(event)
  for unit_number, orb in pairs(storage.orbs) do
    local entity = orb.entity
    if not entity.valid then
      storage.orbs[unit_number] = nil
    else
      if event.tick >= orb.next_scan then
        scan_orb(orb)
        orb.next_scan = event.tick + 60
      end
      local room = entity.electric_buffer_size - entity.energy
      local added = 0
      local lit
      for _, rod in pairs(orb.rods) do
        if room <= 1 then break end
        if rod.valid then
          local take = math.min(rod.energy, room)
          if take > 0 then
            rod.energy = rod.energy - take
            room = room - take
            added = added + take
            -- Only draw a beam for a meaningful pulse, not a trickle top-up.
            if take > rod.electric_buffer_size * 0.25 then
              local tier = ROD_INFO[rod.name]
              -- a crackling beam from the rod's tip into the orb, redrawn each pulse so it flickers
              entity.surface.create_entity{
                name = "imf-orb-beam",
                position = rod.position,
                source = rod,
                source_offset = ROD_TIP,
                target_position = {entity.position.x, entity.position.y + ORB_CORE[2]},
                duration = ORB_INTERVAL + 2
              }
              -- the rod's own colour: a soft wide line under a thin bright one, and a glow at its tip
              local from, to = {entity = rod, offset = ROD_TIP}, {entity = entity, offset = ORB_CORE}
              local c = tier.color
              rendering.draw_line{color = {c.r * 0.35, c.g * 0.35, c.b * 0.35, 0.35}, width = 5, from = from, to = to,
                surface = entity.surface, time_to_live = ORB_INTERVAL + 1}
              rendering.draw_line{color = {c.r, c.g, c.b, 0.9}, width = 1, from = from, to = to,
                surface = entity.surface, time_to_live = ORB_INTERVAL + 1}
              rendering.draw_light{
                sprite = "utility/light_small", scale = 1.0, intensity = 0.45, color = tier.color,
                target = {entity = rod, offset = ROD_TIP}, surface = entity.surface, time_to_live = ORB_INTERVAL + 1
              }
              lit = tier.color
            end
          end
        end
      end
      if lit then
        -- the orb itself lights up while it is being fed
        rendering.draw_light{
          sprite = "utility/light_medium", scale = 1.0, intensity = 0.5, color = lit,
          target = {entity = entity, offset = ORB_CORE}, surface = entity.surface, time_to_live = ORB_INTERVAL + 1
        }
      end
      if added > 0 then entity.energy = entity.energy + added end
    end
  end
end

---------------------------------------------------------------------------
-- Events
---------------------------------------------------------------------------

local function on_built(event)
  local entity = event.entity or event.destination
  if not (entity and entity.valid) then return end
  if entity.name == QUARRY then
    register_quarry(entity)
  elseif entity.name == TURBINE then
    storage.turbines[entity.unit_number] = entity
    apply_wind(entity)
  elseif entity.name == ORB then
    register_orb(entity)
  elseif ROD_INFO[entity.name] then
    -- Let nearby orbs notice the new rod straight away.
    for _, orb in pairs(storage.orbs) do orb.next_scan = 0 end
  else
    for _, module in ipairs(modules) do
      if module.on_built(entity, event.tags) then break end
    end
  end
end

local function rescan()
  for _, quarry in pairs(storage.quarries) do
    if quarry.frame and quarry.frame.valid then quarry.frame.destroy() end
    for _, stripe in pairs(quarry.stripes or {}) do
      if stripe.valid then stripe.destroy() end
    end
  end
  storage.quarries = {}
  storage.turbines = {}
  storage.orbs = {}
  local names = {QUARRY, TURBINE, ORB}
  for _, module in ipairs(modules) do
    module.reset()
    for _, name in ipairs(module.names) do names[#names + 1] = name end
  end
  for _, surface in pairs(game.surfaces) do
    for _, entity in pairs(surface.find_entities_filtered{name = names}) do
      on_built({entity = entity})
    end
  end
end

local filters = {{filter = "name", name = QUARRY}, {filter = "name", name = TURBINE}, {filter = "name", name = ORB}}
for _, name in ipairs(ROD_NAMES) do filters[#filters + 1] = {filter = "name", name = name} end
for _, module in ipairs(modules) do
  for _, name in ipairs(module.names) do filters[#filters + 1] = {filter = "name", name = name} end
end
script.on_event(defines.events.on_built_entity, on_built, filters)
script.on_event(defines.events.on_robot_built_entity, on_built, filters)
script.on_event(defines.events.on_space_platform_built_entity, on_built, filters)
script.on_event(defines.events.script_raised_built, on_built, filters)
script.on_event(defines.events.script_raised_revive, on_built, filters)
script.on_event(defines.events.on_entity_cloned, on_built, filters)

script.on_nth_tick(ARM_INTERVAL, update_quarry_arms)
script.on_nth_tick(WIND_INTERVAL, update_wind)
script.on_nth_tick(ORB_INTERVAL, function(event)
  update_orbs(event)
  flux_network.update(event)
end)
script.on_nth_tick(storage_network.interval, storage_network.update)
script.on_event(defines.events.on_gui_opened, function(event)
  if event.entity then
    local player = game.get_player(event.player_index)
    storage_network.on_gui_opened(player, event.entity)
    if event.entity.valid then storage_network.view.on_gui_opened(player, event.entity) end
    if event.entity.valid then storage_network.monitor.on_gui_opened(player, event.entity) end
  end
end)
script.on_event(defines.events.on_gui_closed, function(event)
  storage_network.view.on_gui_closed(game.get_player(event.player_index), event.element)
  storage_network.monitor.on_gui_closed(game.get_player(event.player_index), event.element)
end)
script.on_event(defines.events.on_gui_click, function(event)
  storage_network.view.on_gui_click(game.get_player(event.player_index), event)
  storage_network.monitor.on_gui_click(game.get_player(event.player_index), event)
  storage_network.on_gui_click(game.get_player(event.player_index), event)
end)
script.on_event(defines.events.on_player_main_inventory_changed, function(event)
  storage_network.view.on_player_inventory_changed(game.get_player(event.player_index))
end)
script.on_event(defines.events.on_gui_text_changed, function(event)
  storage_network.view.on_gui_text_changed(game.get_player(event.player_index), event.element)
end)
script.on_event(defines.events.on_gui_switch_state_changed, function(event)
  storage_network.view.on_gui_switch_state_changed(game.get_player(event.player_index), event.element)
end)
script.on_event(defines.events.on_selected_entity_changed, function(event)
  storage_network.show_range(game.get_player(event.player_index))
end)
script.on_event("imf-open-controller", function(event)
  storage_network.on_open_key(game.get_player(event.player_index))
end)
do
  local controller = {{filter = "name", name = "imf-storage-controller"}, {filter = "name", name = "imf-storage-importer"},
    {filter = "name", name = "imf-storage-exporter"}}
  local function removed(event) storage_network.on_removed(event.entity, event.buffer) end
  script.on_event(defines.events.on_player_mined_entity, removed, controller)
  script.on_event(defines.events.on_robot_mined_entity, removed, controller)
  script.on_event(defines.events.on_space_platform_mined_entity, removed, controller)
  script.on_event(defines.events.on_entity_died, removed, controller)
  script.on_event(defines.events.script_raised_destroy, removed, controller)
end
script.on_event(defines.events.on_gui_elem_changed, function(event)
  storage_network.on_gui_elem_changed(game.get_player(event.player_index), event.element)
end)
script.on_event(defines.events.on_entity_settings_pasted, function(event)
  storage_network.on_settings_pasted(event.source, event.destination, game.get_player(event.player_index))
end)
script.on_event(defines.events.on_player_setup_blueprint, storage_network.on_player_setup_blueprint)
script.on_event("imf-port-fast-insert", function(event)
  storage_network.on_fast_insert(game.get_player(event.player_index))
end)
script.on_event("imf-port-fast-take", function(event)
  storage_network.on_fast_take(game.get_player(event.player_index))
end)

script.on_event(defines.events.on_runtime_mod_setting_changed, function(event)
  if event.setting == "imf-quarry-effects" then refresh_quarry_frames() end
end)

script.on_event(defines.events.on_player_created, function(event)
  local player = game.get_player(event.player_index)
  if player then player.print({"imf.welcome"}) end
end)

script.on_init(function()
  setup_storage()
  setup_freeplay()
end)

script.on_configuration_changed(function()
  setup_storage()
  rescan()
  -- Unlock recipes that were added to technologies the player already has.
  for _, force in pairs(game.forces) do force.reset_technology_effects() end
end)

remote.add_interface("industrial-minecraft", {
  get_wind = function() return storage.wind end,
  -- Speed upgrades fitted to a storage importer or exporter (0 to 4); with a count, sets them.
  storage_port_speed = function(port, count)
    if count then storage.rs.port_speed[port.unit_number] = count > 0 and math.min(4, count) or nil end
    return storage.rs.port_speed[port.unit_number] or 0
  end,
  -- For tests: act as if the player pasted one entity's settings onto another.
  storage_settings_pasted = function(source, destination) storage_network.on_settings_pasted(source, destination) end,
  -- For tests: act as if the player clicked an element of the storage interface window.
  storage_view_click = function(player_index, element, modifiers)
    local event = {element = element, button = defines.mouse_button_type.left}
    for key, value in pairs(modifiers or {}) do event[key] = value end
    storage_network.view.on_gui_click(game.get_player(player_index), event)
    if element.valid then storage_network.on_gui_click(game.get_player(player_index), event) end
  end,
  -- Extra filters of a storage importer or exporter: a list of item names, or nil to clear.
  set_port_extra_filters = function(port, names) storage_network.set_extra_filters(port, names) end,
  -- Stored flux energy in joules, by force index.
  get_flux_pool = function() return storage.flux.pool end,
  set_wind = function(value)
    storage.wind = math.max(0, math.min(1, value))
    storage.wind_target = storage.wind
    for _, entity in pairs(storage.turbines) do
      if entity.valid then apply_wind(entity) end
    end
  end
})

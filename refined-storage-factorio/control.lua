-- Refined Storage Factorio: runtime script. The network itself is in scripts/storage_network.lua.

local storage_network = require("scripts.storage_network")

local function setup()
  storage_network.setup()
end

local function on_built(event)
  local entity = event.entity or event.destination
  if not (entity and entity.valid) then return end
  storage_network.on_built(entity, event.tags)
end

-- Find every storage building again, keeping the stores (the hidden vaults that hold the items).
local function rescan()
  storage_network.reset()
  for _, surface in pairs(game.surfaces) do
    for _, entity in pairs(surface.find_entities_filtered{name = storage_network.names}) do
      on_built({entity = entity})
    end
  end
end

local filters = {}
for _, name in ipairs(storage_network.names) do filters[#filters + 1] = {filter = "name", name = name} end
script.on_event(defines.events.on_built_entity, on_built, filters)
script.on_event(defines.events.on_robot_built_entity, on_built, filters)
script.on_event(defines.events.on_space_platform_built_entity, on_built, filters)
script.on_event(defines.events.script_raised_built, on_built, filters)
script.on_event(defines.events.script_raised_revive, on_built, filters)
script.on_event(defines.events.on_entity_cloned, on_built, filters)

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

script.on_init(function()
  setup()
  rescan()   -- pick up storage buildings already in a save this mod is added to
end)

script.on_configuration_changed(function()
  setup()
  rescan()
  -- Unlock recipes that were added to technologies the player already has.
  for _, force in pairs(game.forces) do force.reset_technology_effects() end
end)

remote.add_interface("refined-storage-factorio", {
  -- Industrial Minecraft 0.18 and earlier ran the network itself. When a save from then is loaded with
  -- both mods, it hands over its network state here so every store keeps its items.
  adopt = function(state)
    -- any store this mod made before the handover is empty: drop it so only the save's own remain
    for key, vault in pairs(storage.rs and storage.rs.vaults or {}) do
      if vault.valid and state.vaults[key] ~= vault and vault.get_inventory(defines.inventory.chest).is_empty() then
        vault.destroy()
      end
    end
    storage.rs = state
    setup()
    rescan()
  end,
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
  set_port_extra_filters = function(port, names) storage_network.set_extra_filters(port, names) end
})

-- Refined Storage: one shared inventory per surface.
--
-- The items live in a hidden container (the "vault") whose slots each hold any
-- amount of one item. The storage disks in range of powered controllers set how
-- many items it may hold in total. Every storage
-- interface is a proxy container: within range of a powered controller it
-- points at the vault, otherwise at nothing. Importers and exporters in range
-- move items between the vault and whatever they face. Range upgrades in a
-- disk drive within a controller's base range extend that controller's reach.
local shared = require("shared")
local util = require("util")

local M = {}

local CONTROLLER = "imf-storage-controller"
local INTERFACE = "imf-storage-terminal"
local RANGE = shared.rs.range
local RANGE_UPGRADE = "imf-range-upgrade"
local PLANETARY_LINK = "imf-planetary-link"
local QUANTUM_LINK = "imf-quantum-link"
local LINK_SLOT = shared.rs.max_range_upgrades + 1   -- the controller's slot for a planetary or quantum link
local LINKS = {[PLANETARY_LINK] = "planet", [QUANTUM_LINK] = "quantum"}
local QUANTUM_SURFACE = "imf-quantum-storage"   -- a hidden surface that holds the shared store
local MAX_RANGE = RANGE + shared.rs.range_per_upgrade * shared.rs.max_range_upgrades
local VAULT = "imf-storage-vault"
local LOGISTIC = "imf-logistic-interface"   -- a storage chest robots use to reach the network
local SPEED_UPGRADE = "imf-speed-upgrade"
local MAX_SPEED_UPGRADES = shared.rs.max_speed_upgrades
local SLOTS = "imf-storage-controller-slots"

local DRIVE = "imf-disk-drive"
local IMPORTER = "imf-storage-importer"
local EXPORTER = "imf-storage-exporter"
local MONITOR = "imf-request-monitor"
local PORT_ITEMS = shared.rs.port_items

local DISK_SLOTS = {}
local DISK_KW = {}   -- what each disk adds to its controller's draw
for _, disk in ipairs(shared.rs.disks) do
  DISK_SLOTS["imf-storage-disk-" .. disk.id] = disk.items
  DISK_KW["imf-storage-disk-" .. disk.id] = disk.kw
end

local FACING =
{
  [defines.direction.north] = {0, -1},
  [defines.direction.east] = {1, 0},
  [defines.direction.south] = {0, 1},
  [defines.direction.west] = {-1, 0}
}
local RED, YELLOW, GREEN = defines.entity_status_diode.red, defines.entity_status_diode.yellow, defines.entity_status_diode.green

M.names = {CONTROLLER, INTERFACE, IMPORTER, EXPORTER, LOGISTIC, DRIVE, MONITOR}
M.interval = 30

function M.setup()
  storage.rs = storage.rs or {}
  storage.rs.controllers = storage.rs.controllers or {}
  storage.rs.interfaces = storage.rs.interfaces or {}
  storage.rs.ports = storage.rs.ports or {}
  storage.rs.vaults = storage.rs.vaults or {}
  storage.rs.drives = storage.rs.drives or {}
  storage.rs.extra_filters = storage.rs.extra_filters or {}
  storage.rs.capacity = storage.rs.capacity or {}
  storage.rs.slots = storage.rs.slots or {}
  storage.rs.logistic = storage.rs.logistic or {}
  storage.rs.logistic_online = storage.rs.logistic_online or {}
  storage.rs.port_speed = storage.rs.port_speed or {}
  storage.rs.port_speed_want = storage.rs.port_speed_want or {}
  storage.rs.all_drives = storage.rs.all_drives or {}
  storage.rs.monitors = storage.rs.monitors or {}
  storage.rs.unmet = storage.rs.unmet or {}
  storage.rs.monitor_online = storage.rs.monitor_online or {}
end

function M.reset()
  -- the vaults hold the items, so they are kept
  local vaults = storage.rs and storage.rs.vaults or {}
  local extra_filters = storage.rs and storage.rs.extra_filters or {}
  storage.rs = {controllers = {}, interfaces = {}, ports = {}, vaults = vaults, drives = {}, extra_filters = extra_filters,
    logistic = {}, logistic_online = {}, all_drives = {}, monitors = {}, unmet = {}, monitor_online = {},
    port_speed = storage.rs and storage.rs.port_speed or {},
    port_speed_want = storage.rs and storage.rs.port_speed_want or {},
    vault_keys = storage.rs and storage.rs.vault_keys or {}, store_users = storage.rs and storage.rs.store_users or {},
    capacity = storage.rs and storage.rs.capacity or {}, slots = storage.rs and storage.rs.slots or {}}
end

-- Stores are named by key. A controller on its own keeps a store of its own, reached only by the
-- devices in its range ("controller:<unit number>"). A planetary link joins it to the store its
-- planet's other planetary-linked controllers share ("<surface index>:<force index>"). A quantum link joins it to the one store shared by every quantum-linked
-- controller of its force, on any planet or platform ("quantum:<force index>").
local function planet_key(surface, force) return surface.index .. ":" .. force.index end
local function own_key(controller) return "controller:" .. controller.unit_number end

-- The hidden surface the shared store is kept on, so it outlasts any planet or platform.
local function quantum_surface()
  local surface = game.surfaces[QUANTUM_SURFACE]
  if not surface then
    surface = game.create_surface(QUANTUM_SURFACE, {width = 32, height = 32, default_enable_all_autoplace_controls = false,
      no_enemies_mode = true, peaceful_mode = true})
    surface.request_to_generate_chunks({0, 0}, 0)
    surface.force_generate_chunk_requests()
  end
  for _, force in pairs(game.forces) do
    if not force.get_surface_hidden(surface) then force.set_surface_hidden(surface, true) end
  end
  return surface
end

-- A store's inventory and the hidden container that holds it.
local function vault_inventory(key)
  local vault = key and storage.rs.vaults[key]
  if vault and vault.valid then return vault.get_inventory(defines.inventory.chest), vault end
end

-- The store a device in range of a powered controller uses.
local function device_store(entity)
  return vault_inventory(storage.rs.store_of and storage.rs.store_of[entity.unit_number])
end

-- Capacity is counted in items: how many the store holds.
local function used_items(inventory)
  return inventory.get_item_count()
end

-- Move every stack from one inventory into another (which merges them).
local function pour(from, into)
  for index = 1, #from do
    local stack = from[index]
    if stack.valid_for_read then
      local moved = into.insert(stack)
      if moved >= stack.count then stack.clear() else stack.count = stack.count - moved end
    end
  end
end

-- Make sure the network has its store, a hidden container whose slots each hold any amount of one
-- item, and record how many items the disks allow. While it holds that many or more, it is barred
-- so nothing can be added. With no capacity and no items there is no store.
local function fit_vault(key, surface, force, capacity, position)
  local inventory, vault = vault_inventory(key)
  local used = inventory and used_items(inventory) or 0
  if capacity == 0 and used == 0 then
    if vault then vault.destroy() end
    storage.rs.vaults[key] = nil
    storage.rs.capacity[key] = nil
    return nil
  end
  if not vault then
    local home = surface
    if key:find("^quantum:") then home, position = quantum_surface(), {0, 0} end
    vault = home.create_entity{name = VAULT, position = position, force = force}
    vault.destructible = false
    inventory = vault.get_inventory(defines.inventory.chest)
    storage.rs.vaults[key] = vault
  end
  storage.rs.vault_keys = storage.rs.vault_keys or {}
  storage.rs.vault_keys[vault.unit_number] = key
  storage.rs.capacity[key] = capacity
  if used >= capacity then inventory.set_bar(1) else inventory.set_bar() end
  return vault
end

local function point_at(interface, vault)
  if interface.proxy_target_entity ~= vault then
    interface.proxy_target_entity = vault
    if vault then interface.proxy_target_inventory = defines.inventory.chest end
  end
end

local function park(interface)
  point_at(interface, nil)
  interface.custom_status = {diode = RED, label = {"imf.rs-interface-offline"}}
end

local function status(entity, diode, key, parameter)
  entity.custom_status = {diode = diode, label = {key, parameter}}
end

-- The port's filter slots as a test: allowed(name, quality) -> boolean, plus whether any filter is
-- set, the filters themselves and whether they are a blacklist.
local function read_filters(port)
  local list = {}
  if port.use_filters then
    for index = 1, port.filter_slot_count do
      local filter = port.get_filter(index)
      if filter and filter.name then list[#list + 1] = filter end
    end
  end
  -- the engine allows an inserter five filters; the rest are kept by this script
  for _, name in pairs(storage.rs.extra_filters[port.unit_number] or {}) do
    if prototypes.item[name] then list[#list + 1] = {name = name} end
  end
  local blacklist = port.inserter_filter_mode == "blacklist"
  local function allowed(name, quality)
    for _, filter in ipairs(list) do
      if filter.name == name and (not filter.quality or filter.quality == quality) then return not blacklist end
    end
    return blacklist or #list == 0
  end
  return allowed, #list > 0, list, blacklist
end

-- Switched off by a circuit or logistic condition?
local function disabled(port)
  local behavior = port.get_control_behavior()
  return behavior ~= nil and behavior.disabled
end

local function find_target(port)
  local facing = FACING[port.direction] or FACING[defines.direction.north]
  local position = {port.position.x + facing[1], port.position.y + facing[2]}
  for _, entity in pairs(port.surface.find_entities_filtered{position = position, force = port.force}) do
    if entity.name ~= INTERFACE and entity.name ~= DRIVE and not entity.name:find("^imf%-storage%-vault")
      and entity.get_output_inventory() then
      return entity
    end
  end
end

-- How many items the disks let the network this inventory belongs to hold.
local function capacity_of(network)
  local vault = network.entity_owner
  local key = vault and storage.rs.vault_keys and storage.rs.vault_keys[vault.unit_number]
  return key and storage.rs.capacity[key] or 0
end

-- Insert into the shared inventory, up to the number of items the disks allow. `stack` is a
-- LuaItemStack or a {name, quality, count} table. Returns how many went in.
local function store(network, stack)
  local room = capacity_of(network) - used_items(network)
  if room <= 0 then return 0 end
  local barred = network.get_bar() <= #network
  if barred then network.set_bar() end   -- the bar is only refreshed twice a second
  local moved
  if stack.count <= room then
    moved = network.insert(stack)
  else
    local quality = stack.quality
    moved = network.insert{name = stack.name, quality = type(quality) == "string" and quality or quality and quality.name, count = room}
  end
  if moved >= room then network.set_bar(1) end
  return moved
end

-- What construction robots in a robot network need: items for ghosts and tile ghosts, for
-- entities marked for upgrade, and for module and fuel requests. Looked up at most once a second
-- for each robot network, over the area its roboports cover, and capped so a huge blueprint cannot
-- stall the game.
local GHOST_LIMIT = 2000
local function construction_needs(robots)
  storage.rs.construction = storage.rs.construction or {}
  local cached = storage.rs.construction[robots.network_id]
  if cached and game.tick - cached.tick < 60 then return cached.needs end
  local needs = {}
  local function need(name, quality, count)
    if not (name and prototypes.item[name]) then return end
    quality = quality or "normal"
    local key = name .. "/" .. quality
    local entry = needs[key] or {name = name, quality = quality, count = 0}
    entry.count = entry.count + count
    needs[key] = entry
  end
  local left, top, right, bottom, surface
  for _, cell in pairs(robots.cells) do
    local radius = cell.construction_radius
    local owner = cell.owner
    if radius > 0 and owner.valid and not cell.mobile then
      local pos = owner.position
      surface = owner.surface
      left, top = math.min(left or pos.x - radius, pos.x - radius), math.min(top or pos.y - radius, pos.y - radius)
      right, bottom = math.max(right or pos.x + radius, pos.x + radius), math.max(bottom or pos.y + radius, pos.y + radius)
    end
  end
  if surface then
    local area = {{left, top}, {right, bottom}}
    local force = robots.force
    for _, ghost in pairs(surface.find_entities_filtered{type = {"entity-ghost", "tile-ghost"}, area = area, force = force, limit = GHOST_LIMIT}) do
      local item = ghost.ghost_prototype.items_to_place_this
      item = item and item[1]
      if item then need(item.name, ghost.quality and ghost.quality.name, item.count) end
      if ghost.type == "entity-ghost" then
        for _, request in pairs(ghost.item_requests) do need(request.name, request.quality, request.count) end
      end
    end
    for _, proxy in pairs(surface.find_entities_filtered{type = "item-request-proxy", area = area, force = force, limit = GHOST_LIMIT}) do
      for _, request in pairs(proxy.item_requests) do need(request.name, request.quality, request.count) end
    end
    for _, entity in pairs(surface.find_entities_filtered{to_be_upgraded = true, area = area, force = force, limit = GHOST_LIMIT}) do
      local target, quality = entity.get_upgrade_target()
      local item = target and target.items_to_place_this
      item = item and item[1]
      if item then need(item.name, quality and quality.name, item.count) end
    end
  end
  storage.rs.construction[robots.network_id] = {tick = game.tick, needs = needs}
  return needs
end

-- What the space platforms stopped above a planet ask to have sent up from it and do not have
-- yet: "name/quality" -> how many to offer the silo, added to `into`. A platform that has not been
-- built yet asks for its starter pack.
local function platform_needs(surface, force, into)
  local planet = surface.planet
  if not planet then return end
  local lift = prototypes.utility_constants.default_rocket_lift_weight
  for _, platform in pairs(force.platforms) do
    local pack = platform.valid and platform.state == defines.space_platform_state.waiting_for_starter_pack and platform.starter_pack
    local over = platform.valid and platform.space_location
    if pack and over and over.name == planet.name then
      local name = type(pack.name) == "string" and pack.name or pack.name.name
      local quality = pack.quality and (type(pack.quality) == "string" and pack.quality or pack.quality.name) or "normal"
      local key = name .. "/" .. quality
      into[key] = (into[key] or 0) + 1
    end
    local hub = platform.valid and platform.hub
    local at = platform.valid and platform.space_location
    if hub and hub.valid and at and at.name == planet.name then
      local asked = {}
      for _, section in pairs(hub.get_logistic_sections().sections) do
        if section.active then
          for _, filter in pairs(section.filters) do
            local value, from = filter.value, filter.import_from
            from = from and (type(from) == "string" and from or from.name)
            if value and value.name and (value.type or "item") == "item" and (filter.min or 0) > 0
              and (not from or from == planet.name) then
              local key = value.name .. "/" .. (value.quality or "normal")
              asked[key] = (asked[key] or 0) + filter.min * (section.multiplier or 1)
            end
          end
        end
      end
      for key, count in pairs(asked) do
        local name, quality = key:match("^(.*)/([^/]*)$")
        local short = count - hub.get_item_count{name = name, quality = quality}
        local item = prototypes.item[name]
        if short > 0 and item then
          -- the silo only takes on a request once a whole rocket can be filled, topped up with
          -- more of what is asked for, so offer up to a rocket's worth of each item
          local per_rocket = item.weight > 0 and math.floor(lift / item.weight) or short
          into[key] = math.max(into[key] or 0, short, per_rocket)
        end
      end
    end
  end
end

-- What a robot network is asking for and cannot supply: "name/quality" -> {name, quality, count}.
-- A request counts for what its owner does not have and no robot is already bringing.
local function unmet_requests(robots)
  local unmet = {}
  local platforms   -- what platforms above ask for, looked up once
  for _, point in pairs(robots.requester_points) do
    local owner = point.owner
    -- A rocket silo that requests items for platforms only takes on a platform's request once
    -- the robot network holds a rocket's worth of them, so those are counted here until it does
    -- (only while it has a rocket ready: cargo already on its way is not in the hub yet).
    if point.enabled and owner.valid and owner.type == "rocket-silo" and not platforms
      and owner.use_transitional_requests and not owner.transitional_request_target
      and owner.rocket_silo_status == defines.rocket_silo_status.rocket_ready then
      platforms = {}
      platform_needs(owner.surface, owner.force, platforms)
      for key, count in pairs(platforms) do
        local name, quality = key:match("^(.*)/([^/]*)$")
        if prototypes.item[name] then
          local entry = unmet[key] or {name = name, quality = quality, count = 0}
          entry.count = entry.count + count
          unmet[key] = entry
        end
      end
    end
    if point.enabled and owner.valid then
      local coming = {}
      for _, item in pairs(point.targeted_items_deliver) do
        coming[item.name .. "/" .. (item.quality or "normal")] = item.count
      end
      for _, filter in pairs(point.filters or {}) do
        local name = filter.name
        if name and prototypes.item[name] and filter.count > 0 then
          local quality = filter.quality or "normal"
          local key = name .. "/" .. quality
          local short = filter.count - owner.get_item_count{name = name, quality = quality} - (coming[key] or 0)
          if short > 0 then
            local entry = unmet[key] or {name = name, quality = quality, count = 0}
            entry.count = entry.count + short
            unmet[key] = entry
          end
        end
      end
    end
  end
  -- what construction robots need, on top of the requests
  for key, entry in pairs(construction_needs(robots)) do
    local total = unmet[key] or {name = entry.name, quality = entry.quality, count = 0}
    total.count = total.count + entry.count
    unmet[key] = total
  end
  return unmet
end

-- One logistic interface: keep in its chest only what robots are about to collect or the robot
-- network is short of, and move everything else into the storage network.
local function run_logistic(chest, network, demands)
  local robots = chest.logistic_network
  local inventory = chest.get_inventory(defines.inventory.chest)
  local keep = {}   -- "name/quality" -> how many should be in the chest
  if robots then
    local unmet = demands[robots.network_id]
    if not unmet then
      unmet = unmet_requests(robots)
      demands[robots.network_id] = unmet
    end
    for key, want in pairs(unmet) do
      local item = {name = want.name, quality = want.quality}
      local here = inventory.get_item_count(item)
      local elsewhere = robots.get_item_count(item) - here
      if want.count > elsewhere then keep[key] = want.count - elsewhere end
    end
    for _, point in pairs(chest.get_logistic_point()) do
      for _, item in pairs(point.targeted_items_pickup) do
        local key = item.name .. "/" .. (item.quality or "normal")
        keep[key] = (keep[key] or 0) + item.count
      end
    end
  end
  -- drop-offs and leftovers go into the network
  local full = false
  for _, item in pairs(inventory.get_contents()) do
    local quality = item.quality or "normal"
    local key = item.name .. "/" .. quality
    local extra = item.count - (keep[key] or 0)
    if extra > 0 then
      local moved = store(network, {name = item.name, quality = quality, count = extra})
      if moved > 0 then inventory.remove{name = item.name, quality = quality, count = moved} end
      if moved < extra then full = true end
    end
    keep[key] = nil   -- has enough
    if extra < 0 then keep[key] = -extra end
  end
  -- stock what is still wanted
  for key, count in pairs(keep) do
    local name, quality = key:match("^(.*)/([^/]*)$")
    local item = {name = name, quality = quality}
    local available = math.min(count, network.get_item_count(item))
    if available > 0 then
      local moved = inventory.insert{name = name, quality = quality, count = available}
      if moved > 0 then network.remove{name = name, quality = quality, count = moved} end
    end
  end
  if not robots then
    status(chest, YELLOW, "imf.rs-logistic-no-robots")
  elseif full then
    status(chest, RED, "imf.rs-port-full")
  else
    status(chest, GREEN, "imf.rs-logistic-working")
  end
end

-- A port built from a blueprint, or pasted onto, takes the speed upgrades it asks for out of its
-- network's store. Returns how many it is still waiting for.
local function fit_wanted_speed(port, network)
  local unit = port.unit_number
  local want = storage.rs.port_speed_want[unit]
  if not want then return 0 end
  local cards = storage.rs.port_speed[unit] or 0
  if cards < want then
    local taken = network.remove{name = SPEED_UPGRADE, count = want - cards}
    if taken > 0 then
      cards = cards + taken
      storage.rs.port_speed[unit] = cards
    end
  end
  if cards >= want then
    storage.rs.port_speed_want[unit] = nil
    return 0
  end
  return want - cards
end

-- Returns true when something it wanted to take did not fit in the network.
local function run_importer(port, target, network)
  local source = target.get_output_inventory()
  local allowed = read_filters(port)
  local budget = PORT_ITEMS * 2 ^ (storage.rs.port_speed[port.unit_number] or 0)
  local blocked = false
  for _, item in pairs(source.get_contents()) do
    if budget <= 0 then break end
    local quality = item.quality or "normal"
    if allowed(item.name, quality) then
      local moved = store(network, {name = item.name, quality = quality, count = math.min(item.count, budget)})
      if moved > 0 then
        source.remove{name = item.name, quality = quality, count = moved}
        budget = budget - moved
      else
        blocked = true
      end
    end
  end
  return blocked
end

local CHESTS = {container = true, ["logistic-container"] = true, ["cargo-wagon"] = true, car = true}

-- How many of an item the target should hold: chests are filled, crafting machines get enough
-- for two crafts (like an inserter), anything else is kept topped up with a small buffer.
local function wanted_amounts(target)
  if CHESTS[target.type] then return nil, math.huge end
  local recipe = (target.type == "assembling-machine" or target.type == "furnace") and target.get_recipe()
  if recipe then
    local amounts = {}
    for _, ingredient in pairs(recipe.ingredients) do
      if ingredient.type == "item" then amounts[ingredient.name] = math.max(ingredient.amount * 2, 2) end
    end
    return amounts, 0
  end
  return nil, PORT_ITEMS
end

-- `share` caps how many of each item ("name/quality") this exporter may take this turn.
local function run_exporter(port, target, network, allowed, share)
  local amounts, default = wanted_amounts(target)
  local budget = PORT_ITEMS * 2 ^ (storage.rs.port_speed[port.unit_number] or 0)
  for _, item in pairs(network.get_contents()) do
    if budget <= 0 then break end
    local quality = item.quality or "normal"
    local want = amounts and amounts[item.name] or default
    if want > 0 and allowed(item.name, quality) then
      local id = {name = item.name, quality = quality}
      local count = math.min(item.count, budget, want == math.huge and budget or want - target.get_item_count(id),
        share and share[item.name .. "/" .. quality] or math.huge)
      if count > 0 then
        local moved = target.insert{name = item.name, quality = quality, count = count}
        if moved > 0 then
          network.remove{name = item.name, quality = quality, count = moved}
          budget = budget - moved
        end
      end
    end
  end
end

-- Exporter requests the network cannot fill: for each store ("surface:force"), the items some
-- exporter's filter asks for, that its target still has room or a need for, and that the network
-- holds none of, with how many exporters are waiting on each. Blacklist exporters ask for nothing
-- in particular, so they are left out.
local function unmet_exports(jobs)
  local unmet, stock = {}, {}
  for _, job in ipairs(jobs) do
    local port, target, network = job.port, job.target, job.network
    if not job.blacklist and port.valid and target.valid and network.valid then
      local owner = network.entity_owner.unit_number
      local have = stock[owner]
      if not have then
        have = {}
        for _, item in pairs(network.get_contents()) do
          have[item.name] = (have[item.name] or 0) + item.count
          have[item.name .. "/" .. (item.quality or "normal")] = item.count
        end
        stock[owner] = have
      end
      local amounts, default = wanted_amounts(target)
      local store = storage.rs.store_of[port.unit_number] or ""
      local seen = {}
      for _, filter in ipairs(job.list) do
        local name, quality = filter.name, filter.quality
        -- a filter without a quality takes any quality
        local key = name .. "/" .. (quality or "normal")
        local held = quality and have[key] or have[name]
        if not seen[key] and prototypes.item[name] and not held then
          seen[key] = true
          local want = amounts and amounts[name] or default
          local id = {name = name, quality = quality or "normal"}
          local short
          if want == math.huge then short = target.can_insert(id)
          else short = want > 0 and target.get_item_count(id) < want end
          if short then
            local list = unmet[store] or {}
            unmet[store] = list
            local entry = list[key]
            if not entry then
              entry = {name = name, quality = quality or "normal", exporters = 0}
              list[key] = entry
            end
            entry.exporters = entry.exporters + 1
          end
        end
      end
    end
  end
  -- most-waited-for first, then by name
  for store, list in pairs(unmet) do
    local sorted = {}
    for _, entry in pairs(list) do sorted[#sorted + 1] = entry end
    table.sort(sorted, function(a, b)
      if a.exporters ~= b.exporters then return a.exporters > b.exporters end
      if a.name ~= b.name then return a.name < b.name end
      return a.quality < b.quality
    end)
    unmet[store] = sorted
  end
  return unmet
end

-- Monitors show the unmet requests in their status and put them out as circuit signals, one per
-- item, its value the number of exporters waiting on it.
local function update_monitors(online)
  local rs = storage.rs
  rs.monitor_online = {}
  rs.monitor_signals = rs.monitor_signals or {}
  for unit_number, monitor in pairs(rs.monitors) do
    if not monitor.valid then
      rs.monitors[unit_number] = nil
      rs.monitor_signals[unit_number] = nil
    else
      local list = {}
      if not online[unit_number] then
        status(monitor, RED, "imf.rs-interface-offline")
      else
        rs.monitor_online[unit_number] = true
        list = rs.store_of[unit_number] and rs.unmet[rs.store_of[unit_number]] or {}
        if #list == 0 then
          status(monitor, GREEN, "imf.rs-monitor-all-met")
        else
          status(monitor, YELLOW, "imf.rs-monitor-unmet", #list)
        end
      end
      local filters, signature = {}, {}
      for index, entry in ipairs(list) do
        if index > 1000 then break end
        filters[index] = {value = {type = "item", name = entry.name, quality = entry.quality, comparator = "="}, min = entry.exporters}
        signature[index] = entry.name .. "/" .. entry.quality .. "=" .. entry.exporters
      end
      signature = table.concat(signature, ",")
      if rs.monitor_signals[unit_number] ~= signature then
        rs.monitor_signals[unit_number] = signature
        local behavior = monitor.get_or_create_control_behavior()
        local section = behavior.sections_count > 0 and behavior.get_section(1) or behavior.add_section()
        section.filters = filters
        for index = behavior.sections_count, 2, -1 do behavior.remove_section(index) end
      end
    end
  end
end

-- The unmet requests a monitor sees, or nil while it is offline.
function M.unmet(monitor)
  if not storage.rs.monitor_online[monitor.unit_number] then return nil end
  local key = storage.rs.store_of and storage.rs.store_of[monitor.unit_number]
  return key and storage.rs.unmet[key] or {}
end

-- Each controller has a hidden four-slot container on top of it that holds its range upgrades.
-- Opening the controller opens that container.
local function upgrade_slots(controller)
  local slots = storage.rs.slots[controller.unit_number]
  if slots and slots.valid then return slots end
  slots = controller.surface.create_entity{name = SLOTS, position = controller.position, force = controller.force}
  slots.destructible = false
  local inventory = slots.get_inventory(defines.inventory.chest)
  for index = 1, shared.rs.max_range_upgrades do inventory.set_filter(index, RANGE_UPGRADE) end
  storage.rs.slots[controller.unit_number] = slots
  return slots
end

-- Hand a stack that does not belong in a device back to whoever has it open, else drop it beside
-- the device.
local function hand_back(stack, device, note)
  for _, player in pairs(game.connected_players) do
    if stack.valid_for_read and player.opened_gui_type == defines.gui_type.entity and player.opened == device then
      local moved = player.insert(stack)
      if moved > 0 then
        player.create_local_flying_text{text = {note}, position = device.position}
        if moved >= stack.count then stack.clear() else stack.count = stack.count - moved end
      end
    end
  end
  if stack.valid_for_read then
    device.surface.spill_item_stack{position = device.position, stack = stack, enable_looted = true, force = device.force}
    stack.clear()
  end
end

-- The link a controller holds: "planet", "quantum" or nil. The link slot takes either kind of
-- link and nothing else.
local function link_of(controller)
  local slots = upgrade_slots(controller)
  local inventory = slots.get_inventory(defines.inventory.chest)
  if inventory.get_filter(LINK_SLOT) then inventory.set_filter(LINK_SLOT, nil) end
  local stack = inventory[LINK_SLOT]
  if stack.valid_for_read and not LINKS[stack.name] then hand_back(stack, slots, "imf.rs-only-links") end
  return stack.valid_for_read and LINKS[stack.name] or nil
end

-- A controller reaches further for each range upgrade in its slots.
local function reach(controller)
  local upgrades = upgrade_slots(controller).get_inventory(defines.inventory.chest).get_item_count(RANGE_UPGRADE)
  return RANGE + shared.rs.range_per_upgrade * math.min(upgrades, shared.rs.max_range_upgrades)
end

local function disks_in(drive)
  local inventory = drive.get_inventory(defines.inventory.chest)
  local disks, slots = 0, 0
  for name, disk_slots in pairs(DISK_SLOTS) do
    local count = inventory.get_item_count(name)
    disks = disks + count
    slots = slots + count * disk_slots
  end
  return disks, slots
end

-- The report shown beside a disk drive's window: what this drive holds and how full the network is.
local function show_report(player, drive)
  local frame = player.gui.relative.imf_drive_report
  if not frame then
    frame = player.gui.relative.add{
      type = "frame", name = "imf_drive_report", caption = {"imf.rs-report-title"}, direction = "vertical",
      anchor = {gui = defines.relative_gui_type.container_gui, position = defines.relative_gui_position.right, name = DRIVE}
    }
    local inner = frame.add{type = "frame", name = "inner", style = "inside_shallow_frame_with_padding", direction = "vertical"}
    inner.style.minimal_width = 280
    inner.add{type = "label", name = "r_state"}
    inner.add{type = "label", name = "r_drive"}
    inner.add{type = "line", name = "r_rule"}
    inner.add{type = "label", name = "r_network"}
    local bar = inner.add{type = "progressbar", name = "r_bar"}
    bar.style.horizontally_stretchable = true
    inner.add{type = "label", name = "r_free"}
  end
  local inner = frame.inner
  local pos = drive.position
  local online = false
  for _, controller in pairs(drive.surface.find_entities_filtered{
    name = CONTROLLER, force = drive.force, area = {{pos.x - MAX_RANGE, pos.y - MAX_RANGE}, {pos.x + MAX_RANGE, pos.y + MAX_RANGE}}
  }) do
    local range = storage.rs.ranges and storage.rs.ranges[controller.unit_number] or RANGE
    local at = controller.position
    if controller.energy > 0 and math.abs(at.x - pos.x) <= range and math.abs(at.y - pos.y) <= range then online = true end
  end
  local disks, slots = disks_in(drive)
  inner.r_drive.caption = {"imf.rs-report-drive", disks, slots}
  local key = storage.rs.store_of and storage.rs.store_of[drive.unit_number]
  local stats = online and key and storage.rs.stats and storage.rs.stats[key]
  inner.r_state.caption = online and {"imf.rs-report-online"} or {"imf.rs-report-offline"}
  for _, name in ipairs({"r_rule", "r_network", "r_bar", "r_free"}) do inner[name].visible = stats ~= nil and stats ~= false end
  if stats then
    local used, total = stats.used, stats.slots
    inner.r_network.caption = {"imf.rs-report-network", used, total, total > 0 and math.floor(used / total * 100 + 0.5) or 0}
    inner.r_bar.value = total > 0 and math.min(1, used / total) or 0
    inner.r_bar.style.color = (total == 0 or used >= total) and {1, 0.25, 0.2} or (used >= total * 0.8 and {1, 0.8, 0.2} or {0.3, 0.85, 0.35})
    if total == 0 then
      inner.r_free.caption = {"imf.rs-report-no-disks"}
    elseif used >= total then
      inner.r_free.caption = {"imf.rs-report-full"}
    else
      inner.r_free.caption = {"imf.rs-report-free", total - used}
    end
  end
end

local EXTRA_FILTERS = shared.rs.extra_filters

-- Ten more filter slots beside an importer's or exporter's window.
local function show_filters(player, port)
  local frame = player.gui.relative.imf_port_filters
  if frame and not frame.inner.speed then
    frame.destroy()   -- made by an older version, without the speed slots
    frame = nil
  end
  if not frame then
    frame = player.gui.relative.add{
      type = "frame", name = "imf_port_filters", caption = {"imf.rs-filters-title"}, direction = "vertical",
      anchor = {gui = defines.relative_gui_type.inserter_gui, position = defines.relative_gui_position.right, names = {IMPORTER, EXPORTER}}
    }
    local inner = frame.add{type = "frame", name = "inner", style = "inside_shallow_frame_with_padding", direction = "vertical"}
    local grid = inner.add{type = "table", name = "grid", column_count = 5, style = "filter_slot_table"}
    for index = 1, EXTRA_FILTERS do
      grid.add{type = "choose-elem-button", name = "imf_filter_" .. index, elem_type = "item", style = "slot_button",
        tags = {imf_port_filter = index}}
    end
    local note = inner.add{type = "label", name = "note", caption = {"imf.rs-filters-note"}}
    note.style.single_line = false
    note.style.maximal_width = 220
    note.style.top_margin = 8
    inner.add{type = "line"}.style.top_margin = 8
    inner.add{type = "label", caption = {"imf.rs-speed-title"}, style = "caption_label"}
    local speed = inner.add{type = "table", name = "speed", column_count = MAX_SPEED_UPGRADES, style = "filter_slot_table"}
    for index = 1, MAX_SPEED_UPGRADES do
      speed.add{type = "sprite-button", name = "imf_speed_" .. index, style = "slot_button", tags = {imf_port_speed = index}}
    end
    local rate = inner.add{type = "label", name = "rate"}
    rate.style.single_line = false
    rate.style.maximal_width = 220
    rate.style.top_margin = 4
  end
  local cards = storage.rs.port_speed[port.unit_number] or 0
  local want = storage.rs.port_speed_want[port.unit_number] or 0
  for index = 1, MAX_SPEED_UPGRADES do
    local button = frame.inner.speed["imf_speed_" .. index]
    -- a slot a blueprint or paste asked for, still waiting on the network, is shown in yellow
    local waiting = index > cards and index <= want
    button.sprite = (index <= cards or waiting) and ("item/" .. SPEED_UPGRADE) or nil
    button.style = waiting and "yellow_slot_button" or "slot_button"
    button.tooltip = index <= cards and {"imf.rs-speed-take"} or (waiting and {"imf.rs-speed-waiting"} or {"imf.rs-speed-put"})
  end
  frame.inner.rate.caption = {"imf.rs-speed-rate", PORT_ITEMS * 2 * 2 ^ cards, shared.rs.port_kw * (2 ^ cards - 1)}
  local chosen = storage.rs.extra_filters[port.unit_number] or {}
  for index = 1, EXTRA_FILTERS do
    local name = chosen[index]
    frame.inner.grid["imf_filter_" .. index].elem_value = name and prototypes.item[name] and name or nil
  end
end

-- The game's own range overlay only knows the base range. While a player points at a controller
-- with range upgrades, shade the extra band around it for that player.
local function clear_range(player_index)
  local shown = storage.rs.range_shown and storage.rs.range_shown[player_index]
  if shown then
    for _, object in pairs(shown.objects) do
      if object.valid then object.destroy() end
    end
    storage.rs.range_shown[player_index] = nil
  end
end

function M.show_range(player)
  storage.rs.range_shown = storage.rs.range_shown or {}
  local selected = player.selected
  local controller = selected and selected.valid and selected.name == CONTROLLER and selected or nil
  local range = controller and reach(controller) or RANGE
  local shown = storage.rs.range_shown[player.index]
  if shown and controller and shown.unit_number == controller.unit_number and shown.range == range then return end
  clear_range(player.index)
  if not controller or range <= RANGE then return end
  local x, y = controller.position.x, controller.position.y
  local objects = {}
  local function band(left, top, right, bottom)
    objects[#objects + 1] = rendering.draw_rectangle{
      color = {0.16, 0.36, 0.33, 0.35}, filled = true, left_top = {x + left, y + top}, right_bottom = {x + right, y + bottom},
      surface = controller.surface, players = {player}, draw_on_ground = true
    }
  end
  band(-range, -range, range, -RANGE)   -- above the base square
  band(-range, RANGE, range, range)     -- below
  band(-range, -RANGE, -RANGE, RANGE)   -- left
  band(RANGE, -RANGE, range, RANGE)     -- right
  objects[#objects + 1] = rendering.draw_rectangle{
    color = {0.3, 0.68, 0.62, 0.8}, filled = false, width = 3, left_top = {x - range, y - range},
    right_bottom = {x + range, y + range}, surface = controller.surface, players = {player}, draw_on_ground = true
  }
  storage.rs.range_shown[player.index] = {unit_number = controller.unit_number, range = range, objects = objects}
end

-- The panel beside the controller's upgrade slots: what kind of network it runs, how full its
-- store is, and what each kind of slot does and holds. Rebuilt while open, so it stays current.
local function show_controller_note(player, slots)
  local frame = player.gui.relative.imf_controller_note
  if frame and not frame.inner.head then
    frame.destroy()   -- the plain note from 0.18.0 and before
    frame = nil
  end
  if not frame then
    frame = player.gui.relative.add{
      type = "frame", name = "imf_controller_note", caption = {"imf.rs-controller-title"}, direction = "vertical",
      anchor = {gui = defines.relative_gui_type.container_gui, position = defines.relative_gui_position.right, name = SLOTS}
    }
    local inner = frame.add{type = "frame", name = "inner", style = "inside_shallow_frame_with_padding", direction = "vertical"}
    inner.style.width = 320
    inner.add{type = "label", name = "head", style = "caption_label"}
    inner.add{type = "label", name = "store"}
    local bar = inner.add{type = "progressbar", name = "bar"}
    bar.style.horizontally_stretchable = true
    inner.add{type = "label", name = "disks"}
    inner.add{type = "line", name = "rule"}.style.top_margin = 4
    inner.add{type = "table", name = "rows", column_count = 2}.style.vertical_spacing = 8
    inner.add{type = "line", name = "rule2"}.style.top_margin = 4
    inner.add{type = "label", name = "load"}
  end
  local inner = frame.inner
  local controller
  for unit_number, candidate in pairs(storage.rs.slots) do
    if candidate == slots then controller = storage.rs.controllers[unit_number] end
  end
  local info = controller and controller.valid and storage.rs.controller_info and storage.rs.controller_info[controller.unit_number]
  local inventory = slots.get_inventory(defines.inventory.chest)
  local upgrades = math.min(inventory.get_item_count(RANGE_UPGRADE), shared.rs.max_range_upgrades)
  local link = inventory[LINK_SLOT].valid_for_read and LINKS[inventory[LINK_SLOT].name]
  local planetary, quantum = link == "planet", link == "quantum"

  -- headline and store
  local powered = info and info.powered
  if not powered then
    inner.head.caption = {"imf.rs-ctl-head-offline"}
    inner.head.style.font_color = {1, 0.35, 0.3}
  else
    inner.head.caption = {quantum and "imf.rs-ctl-head-quantum" or planetary and "imf.rs-ctl-head-planet" or "imf.rs-ctl-head-own"}
    inner.head.style.font_color = quantum and {0.45, 0.9, 1} or planetary and {0.55, 1, 0.6} or {1, 0.9, 0.7}
  end
  local stats = powered and storage.rs.stats and storage.rs.stats[info.key] or nil
  inner.store.visible, inner.bar.visible = stats ~= nil, stats ~= nil
  if stats then
    if stats.slots == 0 then
      inner.store.caption = {"imf.rs-ctl-no-disks"}
      inner.bar.value = 0
    else
      inner.store.caption = {"imf.rs-ctl-store", util.format_number(stats.used, true), util.format_number(stats.slots, true),
        math.floor(stats.used / stats.slots * 100 + 0.5)}
      inner.bar.value = math.min(1, stats.used / stats.slots)
    end
    inner.bar.style.color = (stats.slots == 0 or stats.used >= stats.slots) and {1, 0.25, 0.2}
      or (stats.used >= stats.slots * 0.8 and {1, 0.8, 0.2} or {0.3, 0.85, 0.35})
  end
  inner.disks.visible = powered and (planetary or quantum) and info.slots > 0 or false
  if inner.disks.visible then inner.disks.caption = {"imf.rs-ctl-disks", util.format_number(info.slots, true)} end

  -- one row per kind of slot
  local rows = inner.rows
  rows.clear()
  local function row(item, title, detail, fitted)
    local icon = rows.add{type = "sprite", sprite = "item/" .. item}
    icon.style.size = 32
    icon.style.stretch_image_to_widget_size = true
    local text = rows.add{type = "flow", direction = "vertical"}
    text.style.vertical_spacing = 0
    local name = text.add{type = "label", caption = title, style = "bold_label"}
    if not fitted then name.style.font_color = {0.6, 0.6, 0.6} end
    local line = text.add{type = "label", caption = detail}
    line.style.single_line = false
    line.style.maximal_width = 264
  end
  local range = RANGE + shared.rs.range_per_upgrade * upgrades
  row(RANGE_UPGRADE, {"imf.rs-ctl-range", upgrades, shared.rs.max_range_upgrades},
    {"imf.rs-ctl-range-detail", range, shared.rs.range_per_upgrade}, upgrades > 0)
  row(PLANETARY_LINK, {"item-name." .. PLANETARY_LINK},
    {planetary and "imf.rs-ctl-planet-on" or "imf.rs-ctl-planet-off"}, planetary)
  row(QUANTUM_LINK, {"item-name." .. QUANTUM_LINK}, {quantum and "imf.rs-ctl-quantum-on" or "imf.rs-ctl-quantum-off"}, quantum)

  inner.rule2.visible = powered or false
  inner.load.visible = powered or false
  if powered then inner.load.caption = {"imf.rs-ctl-load", info.interfaces, string.format("%.0f", info.kw)} end
end

-- The controller has no window of its own: the open key on it opens its upgrade slots.
function M.on_open_key(player)
  local selected = player.selected
  if not (selected and selected.valid and selected.name == CONTROLLER) then return end
  if selected.force ~= player.force or not player.can_reach_entity(selected) then return end
  local held = player.cursor_stack and player.cursor_stack.valid_for_read and player.cursor_stack.name
  if held and held ~= RANGE_UPGRADE and held ~= PLANETARY_LINK and held ~= QUANTUM_LINK then return end
  player.opened = upgrade_slots(selected)
end

-- A controller was mined or destroyed: its upgrades go with it.
function M.on_removed(entity, buffer)
  if entity.name == IMPORTER or entity.name == EXPORTER then
    -- its speed upgrades go with it
    local count = storage.rs.port_speed[entity.unit_number] or 0
    storage.rs.port_speed[entity.unit_number] = nil
    storage.rs.port_speed_want[entity.unit_number] = nil
    storage.rs.extra_filters[entity.unit_number] = nil
    if count > 0 then
      local left = count - (buffer and buffer.insert{name = SPEED_UPGRADE, count = count} or 0)
      if left > 0 then entity.surface.spill_item_stack{position = entity.position, stack = {name = SPEED_UPGRADE, count = left}} end
    end
    return
  end
  if entity.name ~= CONTROLLER then return end
  local slots = storage.rs.slots[entity.unit_number]
  storage.rs.slots[entity.unit_number] = nil
  if not (slots and slots.valid) then return end
  local inventory = slots.get_inventory(defines.inventory.chest)
  for _, name in ipairs({RANGE_UPGRADE, PLANETARY_LINK, QUANTUM_LINK}) do
    local count = inventory.get_item_count(name)
    if count > 0 then
      local left = count - (buffer and buffer.insert{name = name, count = count} or 0)
      if left > 0 then entity.surface.spill_item_stack{position = entity.position, stack = {name = name, count = left}} end
    end
  end
  slots.destroy()
end

function M.on_gui_opened(player, entity)
  if not (player and entity and entity.valid) then return end
  if entity.name == SLOTS then show_controller_note(player, entity) return end
  if entity.name == DRIVE then
    show_report(player, entity)
  elseif entity.name == IMPORTER or entity.name == EXPORTER then
    show_filters(player, entity)
  end
end

-- The speed slots beside a port's window. They are not a real inventory, so only a speed upgrade
-- can ever go in: click with one in hand to add it, click a filled slot with an empty hand to take
-- it back.
function M.on_gui_click(player, event)
  local element = event.element
  local index = element.valid and element.tags and element.tags.imf_port_speed
  if not index then return end
  local port = player.opened_gui_type == defines.gui_type.entity and player.opened
  if not (port and port.valid and (port.name == IMPORTER or port.name == EXPORTER)) then return end
  local cards = storage.rs.port_speed[port.unit_number] or 0
  local cursor = player.cursor_stack
  if not cursor then return end
  if cursor.valid_for_read then
    if cursor.name ~= SPEED_UPGRADE then
      player.create_local_flying_text{text = {"imf.rs-only-speed"}, create_at_cursor = true}
      return
    elseif cards >= MAX_SPEED_UPGRADES then
      player.create_local_flying_text{text = {"imf.rs-speed-full"}, create_at_cursor = true}
      return
    end
    cursor.count = cursor.count - 1
    cards = cards + 1
  elseif cards > 0 then
    cursor.set_stack{name = SPEED_UPGRADE, count = 1}
    cards = cards - 1
  end
  storage.rs.port_speed[port.unit_number] = cards > 0 and cards or nil
  storage.rs.port_speed_want[port.unit_number] = nil   -- fitted by hand: stop asking the network
  show_filters(player, port)
end

local function is_port(entity) return entity and entity.valid and (entity.name == IMPORTER or entity.name == EXPORTER) end

-- How many speed upgrades a port should have: what a blueprint or paste asked for, else what it has.
local function speed_target(port)
  return storage.rs.port_speed_want[port.unit_number] or storage.rs.port_speed[port.unit_number] or 0
end

-- Ask for `count` speed upgrades in a port. Any it has beyond that go to `player`'s inventory, or
-- are spilled; any it lacks it takes from its network's store as they turn up.
local function want_speed(port, count, player)
  count = math.max(0, math.min(MAX_SPEED_UPGRADES, count or 0))
  local unit = port.unit_number
  local cards = storage.rs.port_speed[unit] or 0
  if cards > count then
    local extra = cards - count
    local main = player and player.get_main_inventory()
    local left = extra - (main and main.insert{name = SPEED_UPGRADE, count = extra} or 0)
    if left > 0 then port.surface.spill_item_stack{position = port.position, stack = {name = SPEED_UPGRADE, count = left}} end
    cards = count
    storage.rs.port_speed[unit] = cards > 0 and cards or nil
  end
  storage.rs.port_speed_want[unit] = count > cards and count or nil
end

-- ctrl+click on a port fits speed upgrades: from the hand if it holds them, else from the inventory.
function M.on_fast_insert(player)
  local port = player.selected
  if not (is_port(port) and port.force == player.force and player.can_reach_entity(port)) then return end
  local unit = port.unit_number
  local cards = storage.rs.port_speed[unit] or 0
  local room = MAX_SPEED_UPGRADES - cards
  local cursor = player.cursor_stack
  local from_hand = cursor and cursor.valid_for_read and cursor.name == SPEED_UPGRADE
  if cursor and cursor.valid_for_read and not from_hand then return end   -- holding something else: the game's own ctrl+click
  local main = player.get_main_inventory()
  local have = from_hand and cursor.count or (main and main.get_item_count(SPEED_UPGRADE) or 0)
  if room <= 0 then
    player.create_local_flying_text{text = {"imf.rs-speed-full"}, create_at_cursor = true}
    return
  end
  if have == 0 then return end
  local moved = math.min(room, have)
  if from_hand then cursor.count = cursor.count - moved else main.remove{name = SPEED_UPGRADE, count = moved} end
  cards = cards + moved
  storage.rs.port_speed[unit] = cards
  storage.rs.port_speed_want[unit] = nil
  player.create_local_flying_text{text = {"imf.rs-speed-count", cards, MAX_SPEED_UPGRADES}, create_at_cursor = true}
  if player.opened == port then show_filters(player, port) end
end

-- ctrl+right-click on a port takes all its speed upgrades back into the inventory.
function M.on_fast_take(player)
  local port = player.selected
  if not (is_port(port) and port.force == player.force and player.can_reach_entity(port)) then return end
  local unit = port.unit_number
  local cards = storage.rs.port_speed[unit] or 0
  storage.rs.port_speed_want[unit] = nil
  if cards == 0 then return end
  local main = player.get_main_inventory()
  local moved = main and main.insert{name = SPEED_UPGRADE, count = cards} or 0
  if moved == 0 then
    player.create_local_flying_text{text = {"imf.rs-speed-no-room"}, create_at_cursor = true}
    return
  end
  cards = cards - moved
  storage.rs.port_speed[unit] = cards > 0 and cards or nil
  player.create_local_flying_text{text = {"imf.rs-speed-count", cards, MAX_SPEED_UPGRADES}, create_at_cursor = true}
  if player.opened == port then show_filters(player, port) end
end

-- Blueprints and copies keep each port's speed upgrades as a tag, so a port built from one asks
-- its network for them.
function M.on_player_setup_blueprint(event)
  local player = event.player_index and game.get_player(event.player_index)
  local blueprint = event.record
  if not (blueprint and blueprint.valid) then
    blueprint = event.stack
    if not (blueprint and blueprint.valid_for_read and blueprint.is_blueprint) then
      blueprint = player and player.blueprint_to_setup
      if not (blueprint and blueprint.valid_for_read) then blueprint = player and player.cursor_stack end
    end
    if not (blueprint and blueprint.valid_for_read and blueprint.is_blueprint) then return end
  end
  local ok, mapping = pcall(function() return event.mapping.get() end)
  if not ok or not mapping then return end
  for index, entity in pairs(mapping) do
    if is_port(entity) then
      local count = speed_target(entity)
      if count > 0 then blueprint.set_blueprint_entity_tag(index, "imf_speed", count) end
    end
  end
end

function M.on_gui_elem_changed(player, element)
  local index = element.tags and element.tags.imf_port_filter
  local port = index and player.opened_gui_type == defines.gui_type.entity and player.opened
  if not (port and port.valid and (port.name == IMPORTER or port.name == EXPORTER)) then return end
  local chosen = storage.rs.extra_filters[port.unit_number] or {}
  chosen[index] = element.elem_value
  storage.rs.extra_filters[port.unit_number] = next(chosen) and chosen or nil
end

-- For other mods and tests: set a port's extra filters to a list of item names.
function M.set_extra_filters(port, names)
  if port and port.valid and (port.name == IMPORTER or port.name == EXPORTER) then
    storage.rs.extra_filters[port.unit_number] = names and next(names) and names or nil
  end
end

-- Shift-click copy and paste carries the extra filters too.
function M.on_settings_pasted(source, destination, player)
  if not is_port(destination) then return end
  -- From a crafting machine: an exporter is set to the recipe's ingredients, an importer to its products.
  local kind = source.type
  if kind == "assembling-machine" or kind == "furnace" then
    local recipe, quality = source.get_recipe()
    if not recipe and kind == "furnace" then
      local previous = source.previous_recipe
      recipe, quality = previous and previous.name, previous and previous.quality
      if type(recipe) == "string" then recipe = prototypes.recipe[recipe] end
    end
    if not recipe then return end
    local names, seen = {}, {}
    for _, part in pairs(destination.name == EXPORTER and recipe.ingredients or recipe.products) do
      if part.type == "item" and not seen[part.name] then
        seen[part.name] = true
        names[#names + 1] = part.name
      end
    end
    if #names == 0 then return end
    local quality_name = destination.name == EXPORTER and quality and (type(quality) == "string" and quality or quality.name) or nil
    destination.use_filters = true
    destination.inserter_filter_mode = "whitelist"
    local slots = destination.filter_slot_count
    for index = 1, slots do
      local name = names[index]
      destination.set_filter(index, name and {name = name, quality = quality_name, comparator = quality_name and "=" or nil} or nil)
    end
    local extra = {}
    for index = slots + 1, math.min(#names, slots + EXTRA_FILTERS) do extra[index - slots] = names[index] end
    storage.rs.extra_filters[destination.unit_number] = next(extra) and extra or nil
    return
  end
  if not is_port(source) then return end
  local chosen = storage.rs.extra_filters[source.unit_number]
  storage.rs.extra_filters[destination.unit_number] = chosen and table.deepcopy(chosen) or nil
  -- and the speed upgrades: the destination takes what it lacks from its network, and gives back any extra
  want_speed(destination, speed_target(source), player)
  if player and player.opened == destination then show_filters(player, destination) end
end

-- For the interface window: the network's inventory as seen from an interface, with its
-- capacity and used slots. Nil when the interface is offline or the network has no store.
function M.inventory(interface)
  if interface.name == LOGISTIC then
    if not storage.rs.logistic_online[interface.unit_number] then return nil end
  elseif not interface.proxy_target_entity then
    return nil
  end
  local inventory = device_store(interface)
  if not inventory then return nil end
  return inventory, capacity_of(inventory), used_items(inventory)
end

-- Put a stack into the network; returns how many went in.
function M.store(inventory, stack) return store(inventory, stack) end

function M.on_built(entity, tags)
  if entity.name == CONTROLLER then
    storage.rs.controllers[entity.unit_number] = entity
    upgrade_slots(entity)
  elseif entity.name == INTERFACE then
    storage.rs.interfaces[entity.unit_number] = entity
    park(entity)
  elseif entity.name == IMPORTER or entity.name == EXPORTER then
    storage.rs.ports[entity.unit_number] = entity
    if tags and tags.imf_speed then want_speed(entity, tags.imf_speed) end
  elseif entity.name == LOGISTIC then
    storage.rs.logistic[entity.unit_number] = entity
  elseif entity.name == DRIVE then
    storage.rs.all_drives[entity.unit_number] = entity
  elseif entity.name == MONITOR then
    storage.rs.monitors[entity.unit_number] = entity
  else
    return false
  end
  return true
end

function M.update()
  local rs = storage.rs
  local online = {}          -- interface unit_number -> true
  local counted_drives = {}  -- drive unit_number -> true
  local counted_ports = {}
  local networks = {}        -- store key -> {slots, force, surface, position}
  local ranges = {}          -- controller unit_number -> its reach in tiles
  local online_drives = {}   -- drive unit_number -> drive, for drives in range of a powered controller

  -- Which store each controller uses, by the links in its slots. Controllers are taken oldest
  -- first, so a device in range of several belongs to the oldest powered one.
  local store_of = {}        -- device unit_number -> store key
  local infos = {}           -- controller unit_number -> what its panel shows
  local keys, links = {}, {} -- controller unit_number -> store key, and which link it holds
  local order = {}
  for unit_number in pairs(rs.controllers) do order[#order + 1] = unit_number end
  table.sort(order)
  for _, unit_number in ipairs(order) do
    local controller = rs.controllers[unit_number]
    if controller.valid then
      local link = link_of(controller)
      links[unit_number] = link
      if link == "quantum" then
        keys[unit_number] = "quantum:" .. controller.force.index
      elseif link == "planet" then
        keys[unit_number] = planet_key(controller.surface, controller.force)
      else
        keys[unit_number] = own_key(controller)
      end
    end
  end

  for _, unit_number in ipairs(order) do
    local controller = rs.controllers[unit_number]
    if not controller.valid then
      rs.controllers[unit_number] = nil
    else
      local pos, surface = controller.position, controller.surface
      local range = reach(controller)
      ranges[unit_number] = range
      local area = {{pos.x - range, pos.y - range}, {pos.x + range, pos.y + range}}
      local interfaces = surface.find_entities_filtered{name = {INTERFACE, LOGISTIC}, force = controller.force, area = area}
      local drives = surface.find_entities_filtered{name = DRIVE, force = controller.force, area = area}
      local ports = surface.find_entities_filtered{name = {IMPORTER, EXPORTER}, force = controller.force, area = area}
      local monitors = surface.find_entities_filtered{name = MONITOR, force = controller.force, area = area}
      local slots, disk_kw = 0, 0
      for _, drive in pairs(drives) do
        if not counted_drives[drive.unit_number] then
          counted_drives[drive.unit_number] = true
          local inventory = drive.get_inventory(defines.inventory.chest)
          for name, disk_slots in pairs(DISK_SLOTS) do
            local count = inventory.get_item_count(name)
            slots = slots + count * disk_slots
            disk_kw = disk_kw + count * DISK_KW[name]
          end
        end
      end
      local kw = shared.rs.base_kw + (#interfaces + #monitors) * shared.rs.interface_kw + disk_kw
      local link = links[unit_number]
      if link == "quantum" then kw = kw + shared.rs.quantum_kw elseif link == "planet" then kw = kw + shared.rs.planetary_kw end
      -- speed upgrades in importers and exporters are paid for here
      for _, port in pairs(ports) do
        local cards = rs.port_speed[port.unit_number]
        if cards and not counted_ports[port.unit_number] then
          counted_ports[port.unit_number] = true
          kw = kw + shared.rs.port_kw * (2 ^ cards - 1)
        end
      end
      controller.power_usage = kw * 1000 / 60
      local powered = controller.energy > 0
      infos[unit_number] = {powered = powered, key = keys[unit_number], slots = slots, kw = kw, interfaces = #interfaces}
      if powered then
        local key = keys[unit_number]
        local network = networks[key] or {slots = 0, force = controller.force, surface = surface, position = pos}
        networks[key] = network
        for _, list in pairs({drives, interfaces, ports, monitors}) do
          for _, device in pairs(list) do
            if not store_of[device.unit_number] then store_of[device.unit_number] = key end
          end
        end
        network.slots = network.slots + slots
        for _, drive in pairs(drives) do online_drives[drive.unit_number] = drive end
        for _, interface in pairs(interfaces) do online[interface.unit_number] = true end
        for _, port in pairs(ports) do online[port.unit_number] = true end
        for _, monitor in pairs(monitors) do online[monitor.unit_number] = true end
        if slots == 0 and not link then
          controller.custom_status = {diode = YELLOW, label = {"imf.rs-no-disks"}}
        else
          controller.custom_status = {
            diode = GREEN,
            label = {link == "quantum" and "imf.rs-online-quantum" or link == "planet" and "imf.rs-online-planet" or "imf.rs-online",
              #interfaces, slots, string.format("%.0f", kw), range}
          }
        end
      else
        controller.custom_status = {diode = defines.entity_status_diode.red, label = {"imf.rs-offline"}}
      end
    end
  end

  rs.ranges = ranges
  rs.store_of = store_of
  rs.controller_info = infos

  -- Capacity: how many items the disks let the store hold.
  local vaults = {}   -- store key -> the store, where a powered network has capacity or items
  for key, network in pairs(networks) do
    vaults[key] = fit_vault(key, network.surface, network.force, network.slots, network.position)
  end
  -- Items follow the links. A store that no controller uses any more (its own store once a
  -- controller is linked, or a shared store once the last controller using it changes or loses its
  -- link) moves into the store the last of its controllers uses now. A store whose controllers are
  -- all gone is taken in by a powered controller on its surface (any surface, for the quantum
  -- store). Until there is somewhere to move to, it waits.
  local users = {}   -- store key -> controller unit_numbers using it
  for unit_number, key in pairs(keys) do
    users[key] = users[key] or {}
    users[key][#users[key] + 1] = unit_number
  end
  local previous = rs.store_users or {}
  local idle = {}
  for key in pairs(rs.vaults) do
    if not users[key] then idle[#idle + 1] = key end
  end
  table.sort(idle)
  for _, key in ipairs(idle) do
    local vault = rs.vaults[key]
    if not vault.valid then
      rs.vaults[key] = nil
    else
      local into
      for _, unit_number in ipairs(previous[key] or {}) do
        if keys[unit_number] then
          into = keys[unit_number]
          break
        end
      end
      if not into then
        local quantum = key:find("^quantum:") ~= nil
        for _, unit_number in ipairs(order) do
          local controller = rs.controllers[unit_number]
          if controller.valid and controller.energy > 0 and controller.force == vault.force
            and (quantum or controller.surface == vault.surface) then
            into = keys[unit_number]
            break
          end
        end
      end
      local target = into and vaults[into]
      if target and target.valid then
        local from = vault.get_inventory(defines.inventory.chest)
        pour(from, target.get_inventory(defines.inventory.chest))
        if from.is_empty() then
          vault.destroy()
          rs.vaults[key] = nil
          rs.capacity[key] = nil
        end
      end
      if rs.vaults[key] then users[key] = previous[key] or {} end   -- remember who to follow
    end
  end
  rs.store_users = users

  for unit_number, interface in pairs(rs.interfaces) do
    if not interface.valid then
      rs.interfaces[unit_number] = nil
    elseif online[unit_number] then
      local vault = vaults[store_of[unit_number]]
      point_at(interface, vault)
      if vault then
        interface.custom_status = nil
      else
        interface.custom_status = {diode = YELLOW, label = {"imf.rs-no-disks"}}
      end
    else
      park(interface)
    end
  end

  -- How full each network is, for the disk drives' status line and report.
  local stats = {}
  for key, network in pairs(networks) do
    local inventory = vault_inventory(key)
    local total = network.slots
    local used = inventory and used_items(inventory) or 0
    stats[key] = {slots = total, used = used}
  end
  rs.stats = stats
  for unit_number, drive in pairs(online_drives) do
    rs.drives[unit_number] = drive
    local network = stats[store_of[unit_number]]
    if network.slots == 0 then
      status(drive, YELLOW, "imf.rs-drive-empty")
    else
      drive.custom_status = {
        diode = network.used >= network.slots and RED or GREEN,
        label = {"imf.rs-drive-status", network.used, network.slots}
      }
    end
  end
  for unit_number, drive in pairs(rs.drives) do
    if not drive.valid then
      rs.drives[unit_number] = nil
    elseif not online_drives[unit_number] then
      status(drive, RED, "imf.rs-port-offline")
    end
  end
  for _, player in pairs(game.connected_players) do
    if player.opened_gui_type == defines.gui_type.entity and player.opened and player.opened.valid and player.opened.name == DRIVE then
      show_report(player, player.opened)
    elseif player.opened_gui_type == defines.gui_type.entity and player.opened and player.opened.valid and player.opened.name == SLOTS then
      show_controller_note(player, player.opened)
    end
  end
  M.view.update()
  -- keep the shaded range in step while upgrades go in or out
  for _, player in pairs(game.connected_players) do
    local selected = player.selected
    if (rs.range_shown and rs.range_shown[player.index]) or (selected and selected.name == CONTROLLER) then
      M.show_range(player)
    end
  end

  -- Disk drives hold storage disks and nothing else: anything else is handed back.
  for unit_number, drive in pairs(rs.all_drives) do
    if not drive.valid then
      rs.all_drives[unit_number] = nil
    else
      local inventory = drive.get_inventory(defines.inventory.chest)
      if not inventory.is_empty() then
        for index = 1, #inventory do
          local stack = inventory[index]
          if stack.valid_for_read and not DISK_SLOTS[stack.name] then hand_back(stack, drive, "imf.rs-only-disks") end
        end
      end
    end
  end

  -- Logistic interfaces: robots drop off into the network and pick up what is requested.
  local demands = {}
  rs.logistic_online = {}
  for unit_number, chest in pairs(rs.logistic) do
    if not chest.valid then
      rs.logistic[unit_number] = nil
    elseif not online[unit_number] then
      status(chest, RED, "imf.rs-interface-offline")
    else
      rs.logistic_online[unit_number] = true
      local network = device_store(chest)
      if not network or capacity_of(network) == 0 then
        status(chest, YELLOW, "imf.rs-no-disks")
      else
        run_logistic(chest, network, demands)
      end
    end
  end

  -- Importers and exporters. Importers run first. Exporters then share what the network holds:
  -- each may take an equal part of an item per turn, split between the exporters that accept it,
  -- and they take turns going first (round robin) so the odd items go round too. When something
  -- is scarce every exporter gets its part, not only the one that was built first.
  local jobs = {}   -- exporters ready to run this turn
  local order = {}
  for unit_number in pairs(rs.ports) do order[#order + 1] = unit_number end
  table.sort(order)
  rs.port_turn = ((rs.port_turn or 0) + 1) % math.max(1, #order)
  for step = 1, #order do
    local unit_number = order[(rs.port_turn + step - 1) % #order + 1]
    local port = rs.ports[unit_number]
    if not port.valid then
      rs.ports[unit_number] = nil
      rs.extra_filters[unit_number] = nil
      rs.port_speed_want[unit_number] = nil
    elseif port.energy <= 0 then
      status(port, RED, "imf.rs-port-no-power")
    elseif not online[unit_number] then
      status(port, RED, "imf.rs-port-offline")
    elseif disabled(port) then
      status(port, YELLOW, "imf.rs-port-disabled")
    else
      local network = device_store(port)
      local target = find_target(port)
      local short = network and fit_wanted_speed(port, network) or 0
      local function working()
        if short > 0 then
          status(port, YELLOW, "imf.rs-port-wants-speed", short)
        else
          status(port, GREEN, "imf.rs-port-working", target.localised_name)
        end
      end
      if not target then
        status(port, YELLOW, "imf.rs-port-no-target")
      elseif not network or capacity_of(network) == 0 then
        -- no storage disks in range: the network cannot hold anything
        status(port, RED, "imf.rs-port-no-disks")
      elseif port.name == IMPORTER then
        if run_importer(port, target, network) then
          status(port, RED, "imf.rs-port-full")
        else
          working()
        end
      else
        local allowed, has_filter, list, blacklist = read_filters(port)
        if not has_filter then
          status(port, YELLOW, "imf.rs-port-no-filter")
        else
          jobs[#jobs + 1] = {port = port, target = target, network = network, allowed = allowed, list = list, blacklist = blacklist}
          working()
        end
      end
    end
  end
  local shares = {}   -- the store -> "name/quality" -> items one exporter may take this turn
  for _, job in ipairs(jobs) do
    local owner = job.network.entity_owner.unit_number
    if not shares[owner] then
      local share = {}
      for _, item in pairs(job.network.get_contents()) do
        local quality = item.quality or "normal"
        local takers = 0
        for _, other in ipairs(jobs) do
          if other.network.entity_owner.unit_number == owner and other.allowed(item.name, quality) then takers = takers + 1 end
        end
        if takers > 1 then share[item.name .. "/" .. quality] = math.ceil(item.count / takers) end
      end
      shares[owner] = share
    end
    run_exporter(job.port, job.target, job.network, job.allowed, shares[owner])
  end
  rs.unmet = unmet_exports(jobs)
  update_monitors(online)
  M.monitor.update()
end

M.view = require("scripts.storage_view")
M.view.init(M)
M.monitor = require("scripts.request_monitor")
M.monitor.init(M)

return M

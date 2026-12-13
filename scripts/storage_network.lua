-- Refined Storage: one shared inventory per surface.
--
-- Every storage interface is a linked container. An interface within range
-- of a powered controller is switched onto the surface's shared link; any
-- other interface is parked on a private, locked link. The storage disks
-- inside disk drives in range of powered controllers decide how many slots
-- of the shared inventory may be filled (the inventory bar). Importers and
-- exporters in range move items between the network and whatever they face.
local shared = require("shared")

local M = {}

local CONTROLLER = "imf-storage-controller"
local INTERFACE = "imf-storage-interface"
local RANGE = shared.rs.range
local MAX_SLOTS = shared.rs.max_slots
local OFFLINE_BASE = 0x40000000

local DRIVE = "imf-disk-drive"
local IMPORTER = "imf-storage-importer"
local EXPORTER = "imf-storage-exporter"
local PORT_ITEMS = shared.rs.port_items

local DISK_SLOTS = {}
for _, disk in ipairs(shared.rs.disks) do DISK_SLOTS["imf-storage-disk-" .. disk.id] = disk.slots end

local FACING =
{
  [defines.direction.north] = {0, -1},
  [defines.direction.east] = {1, 0},
  [defines.direction.south] = {0, 1},
  [defines.direction.west] = {-1, 0}
}
local RED, YELLOW, GREEN = defines.entity_status_diode.red, defines.entity_status_diode.yellow, defines.entity_status_diode.green

M.names = {CONTROLLER, INTERFACE, IMPORTER, EXPORTER}
M.interval = 30

function M.setup()
  storage.rs = storage.rs or {}
  storage.rs.controllers = storage.rs.controllers or {}
  storage.rs.interfaces = storage.rs.interfaces or {}
  storage.rs.ports = storage.rs.ports or {}
end

function M.reset()
  storage.rs = {controllers = {}, interfaces = {}, ports = {}}
end

local function park(interface)
  interface.link_id = OFFLINE_BASE + interface.unit_number % OFFLINE_BASE
  interface.operable = false
  interface.custom_status = {diode = RED, label = {"imf.rs-interface-offline"}}
end

local function status(entity, diode, key, parameter)
  entity.custom_status = {diode = diode, label = {key, parameter}}
end

-- The port's filter slots as a test: allowed(name, quality) -> boolean, plus whether any filter is set.
local function read_filters(port)
  local list = {}
  if port.use_filters then
    for index = 1, port.filter_slot_count do
      local filter = port.get_filter(index)
      if filter and filter.name then list[#list + 1] = filter end
    end
  end
  local blacklist = port.inserter_filter_mode == "blacklist"
  local function allowed(name, quality)
    for _, filter in ipairs(list) do
      if filter.name == name and (not filter.quality or filter.quality == quality) then return not blacklist end
    end
    return blacklist or #list == 0
  end
  return allowed, #list > 0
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
    if entity.name ~= INTERFACE and entity.name ~= DRIVE and entity.get_output_inventory() then return entity end
  end
end

-- Insert into the shared inventory without going past the capacity bar.
local function store(network, stack)
  if network.get_bar() > #network then return network.insert(stack) end
  local limit = network.get_bar() - 1
  local size = prototypes.item[stack.name].stack_size
  local room = 0
  for index = 1, limit do
    local slot = network[index]
    if not slot.valid_for_read then
      room = room + size
    elseif slot.name == stack.name and slot.quality.name == stack.quality then
      room = room + size - slot.count
    end
    if room >= stack.count then break end
  end
  if room <= 0 then return 0 end
  return network.insert{name = stack.name, quality = stack.quality, count = math.min(room, stack.count)}
end

local function run_importer(port, target, network)
  local source = target.get_output_inventory()
  local allowed = read_filters(port)
  local budget = PORT_ITEMS
  for _, item in pairs(source.get_contents()) do
    if budget <= 0 then break end
    local quality = item.quality or "normal"
    if allowed(item.name, quality) then
      local moved = store(network, {name = item.name, quality = quality, count = math.min(item.count, budget)})
      if moved > 0 then
        source.remove{name = item.name, quality = quality, count = moved}
        budget = budget - moved
      end
    end
  end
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

local function run_exporter(port, target, network, allowed)
  local amounts, default = wanted_amounts(target)
  local budget = PORT_ITEMS
  for _, item in pairs(network.get_contents()) do
    if budget <= 0 then break end
    local quality = item.quality or "normal"
    local want = amounts and amounts[item.name] or default
    if want > 0 and allowed(item.name, quality) then
      local id = {name = item.name, quality = quality}
      local count = math.min(item.count, budget, want == math.huge and budget or want - target.get_item_count(id))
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

function M.on_built(entity)
  if entity.name == CONTROLLER then
    storage.rs.controllers[entity.unit_number] = entity
  elseif entity.name == INTERFACE then
    storage.rs.interfaces[entity.unit_number] = entity
    park(entity)
  elseif entity.name == IMPORTER or entity.name == EXPORTER then
    storage.rs.ports[entity.unit_number] = entity
  else
    return false
  end
  return true
end

function M.update()
  local rs = storage.rs
  local online = {}          -- interface unit_number -> true
  local counted_drives = {}  -- drive unit_number -> true
  local networks = {}        -- surface index -> {slots, interface}

  for unit_number, controller in pairs(rs.controllers) do
    if not controller.valid then
      rs.controllers[unit_number] = nil
    else
      local pos, surface = controller.position, controller.surface
      local area = {{pos.x - RANGE, pos.y - RANGE}, {pos.x + RANGE, pos.y + RANGE}}
      local interfaces = surface.find_entities_filtered{name = INTERFACE, force = controller.force, area = area}
      local drives = surface.find_entities_filtered{name = DRIVE, force = controller.force, area = area}
      local ports = surface.find_entities_filtered{name = {IMPORTER, EXPORTER}, force = controller.force, area = area}
      local slots = 0
      for _, drive in pairs(drives) do
        if not counted_drives[drive.unit_number] then
          counted_drives[drive.unit_number] = true
          local inventory = drive.get_inventory(defines.inventory.chest)
          for name, disk_slots in pairs(DISK_SLOTS) do
            slots = slots + inventory.get_item_count(name) * disk_slots
          end
        end
      end
      local kw = shared.rs.base_kw + #interfaces * shared.rs.interface_kw + slots * shared.rs.slot_kw
      controller.power_usage = kw * 1000 / 60
      local powered = controller.energy > 0
      if powered then
        local network = networks[surface.index] or {slots = 0}
        networks[surface.index] = network
        network.slots = network.slots + slots
        for _, interface in pairs(interfaces) do
          online[interface.unit_number] = true
          network.interface = interface
        end
        for _, port in pairs(ports) do online[port.unit_number] = true end
        if slots == 0 then
          controller.custom_status = {diode = YELLOW, label = {"imf.rs-no-disks"}}
        else
          controller.custom_status = {
            diode = GREEN,
            label = {"imf.rs-online", #interfaces, slots, string.format("%.0f", kw)}
          }
        end
      else
        controller.custom_status = {diode = defines.entity_status_diode.red, label = {"imf.rs-offline"}}
      end
    end
  end

  for unit_number, interface in pairs(rs.interfaces) do
    if not interface.valid then
      rs.interfaces[unit_number] = nil
    elseif online[unit_number] then
      local link = interface.surface.index
      if interface.link_id ~= link then interface.link_id = link end
      interface.operable = true
      interface.custom_status = nil
    elseif interface.operable then
      park(interface)
    end
  end

  -- Capacity: block every slot beyond what the drives provide.
  for _, network in pairs(networks) do
    if network.interface then
      local inventory = network.interface.get_inventory(defines.inventory.chest)
      if inventory and inventory.supports_bar() then
        local slots = math.min(MAX_SLOTS, network.slots)
        if slots >= #inventory then
          inventory.set_bar()
        else
          inventory.set_bar(slots + 1)
        end
      end
    end
  end

  -- Importers and exporters.
  for unit_number, port in pairs(rs.ports) do
    if not port.valid then
      rs.ports[unit_number] = nil
    elseif port.energy <= 0 then
      status(port, RED, "imf.rs-port-no-power")
    elseif not online[unit_number] then
      status(port, RED, "imf.rs-port-offline")
    elseif disabled(port) then
      status(port, YELLOW, "imf.rs-port-disabled")
    else
      local network = port.force.get_linked_inventory(INTERFACE, port.surface.index)
      local target = find_target(port)
      if not network then
        status(port, YELLOW, "imf.rs-port-no-interface")
      elseif not target then
        status(port, YELLOW, "imf.rs-port-no-target")
      elseif port.name == IMPORTER then
        run_importer(port, target, network)
        status(port, GREEN, "imf.rs-port-working", target.localised_name)
      else
        local allowed, has_filter = read_filters(port)
        if not has_filter then
          status(port, YELLOW, "imf.rs-port-no-filter")
        else
          run_exporter(port, target, network, allowed)
          status(port, GREEN, "imf.rs-port-working", target.localised_name)
        end
      end
    end
  end
end

return M

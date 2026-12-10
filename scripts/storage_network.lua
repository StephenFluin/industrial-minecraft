-- Refined Storage: one shared inventory per surface.
--
-- Every storage interface is a linked container. An interface within range
-- of a powered controller is switched onto the surface's shared link; any
-- other interface is parked on a private, locked link. Storage drives in
-- range of powered controllers decide how many slots of the shared
-- inventory may be filled (the inventory bar).
local shared = require("shared")

local M = {}

local CONTROLLER = "imf-storage-controller"
local INTERFACE = "imf-storage-interface"
local RANGE = shared.rs.range
local MAX_SLOTS = shared.rs.max_slots
local OFFLINE_BASE = 0x40000000

local DRIVE_SLOTS, DRIVE_NAMES = {}, {}
for _, drive in ipairs(shared.rs.drives) do
  local name = "imf-storage-drive-" .. drive.id
  DRIVE_SLOTS[name] = drive.slots
  DRIVE_NAMES[#DRIVE_NAMES + 1] = name
end

M.names = {CONTROLLER, INTERFACE}
M.interval = 30

function M.setup()
  storage.rs = storage.rs or {}
  storage.rs.controllers = storage.rs.controllers or {}
  storage.rs.interfaces = storage.rs.interfaces or {}
end

function M.reset()
  storage.rs = {controllers = {}, interfaces = {}}
end

local function park(interface)
  interface.link_id = OFFLINE_BASE + interface.unit_number % OFFLINE_BASE
  interface.operable = false
end

function M.on_built(entity)
  if entity.name == CONTROLLER then
    storage.rs.controllers[entity.unit_number] = entity
  elseif entity.name == INTERFACE then
    storage.rs.interfaces[entity.unit_number] = entity
    park(entity)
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
      local drives = surface.find_entities_filtered{name = DRIVE_NAMES, force = controller.force, area = area}
      local slots = 0
      for _, drive in pairs(drives) do
        if not counted_drives[drive.unit_number] then
          counted_drives[drive.unit_number] = true
          slots = slots + DRIVE_SLOTS[drive.name]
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
        controller.custom_status = {
          diode = defines.entity_status_diode.green,
          label = {"imf.rs-online", #interfaces, slots, string.format("%.0f", kw)}
        }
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
end

return M

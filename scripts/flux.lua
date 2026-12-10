-- Flux Networks: wireless power, one network per force, across all surfaces.
--
-- Every 10 ticks the energy sitting in flux plugs is handed to flux points
-- in proportion to how empty each point is. Anything left over fills the
-- network's storage (flux storage entities set its capacity) and is paid
-- out again when the plugs cannot keep up.
local shared = require("shared")

local M = {}

local PLUG, POINT, STORE = "imf-flux-plug", "imf-flux-point", "imf-flux-storage"
local STORE_J = shared.flux.storage_mj * 1e6

M.names = {PLUG, POINT, STORE}
M.interval = 10

function M.setup()
  storage.flux = storage.flux or {}
  storage.flux.plugs = storage.flux.plugs or {}
  storage.flux.points = storage.flux.points or {}
  storage.flux.stores = storage.flux.stores or {}
  storage.flux.pool = storage.flux.pool or {}
end

function M.reset()
  local pool = storage.flux and storage.flux.pool or {}
  storage.flux = {plugs = {}, points = {}, stores = {}, pool = pool}
end

function M.on_built(entity)
  local list = (entity.name == PLUG and storage.flux.plugs) or (entity.name == POINT and storage.flux.points)
    or (entity.name == STORE and storage.flux.stores)
  if not list then return false end
  list[entity.unit_number] = entity
  return true
end

-- Group the still-valid entities of a list by force index.
local function by_force(list, groups, key)
  for unit_number, entity in pairs(list) do
    if entity.valid then
      local group = groups[entity.force_index]
      if not group then
        group = {plugs = {}, points = {}, stores = 0}
        groups[entity.force_index] = group
      end
      if key == "stores" then
        group.stores = group.stores + 1
      else
        local members = group[key]
        members[#members + 1] = entity
      end
    else
      list[unit_number] = nil
    end
  end
end

function M.update(event)
  local flux = storage.flux
  local groups = {}
  by_force(flux.plugs, groups, "plugs")
  by_force(flux.points, groups, "points")
  by_force(flux.stores, groups, "stores")

  local show_status = event.tick % 60 == 0
  for force_index, group in pairs(groups) do
    local pool = flux.pool[force_index] or 0
    local capacity = group.stores * STORE_J

    local available = 0
    for _, plug in ipairs(group.plugs) do available = available + plug.energy end
    local demand, rooms = 0, {}
    for index, point in ipairs(group.points) do
      local room = point.electric_buffer_size - point.energy
      rooms[index] = room
      demand = demand + room
    end

    local total = pool + available
    local send = math.min(total, demand)
    local remaining = total - send
    local new_pool = math.min(capacity, remaining)
    -- Energy that fits nowhere simply stays in the plugs.
    local keep = math.min(available, remaining - new_pool)

    if available > 0 then
      local fraction = keep / available
      for _, plug in ipairs(group.plugs) do plug.energy = plug.energy * fraction end
    end
    if send > 0 then
      local fraction = send / demand
      for index, point in ipairs(group.points) do point.energy = point.energy + rooms[index] * fraction end
    end
    flux.pool[force_index] = new_pool

    if show_status then
      local status = {
        diode = defines.entity_status_diode.green,
        label = {"imf.flux-status", string.format("%.1f", new_pool / 1e6), string.format("%.0f", capacity / 1e6)}
      }
      for _, plug in ipairs(group.plugs) do plug.custom_status = status end
      for _, point in ipairs(group.points) do point.custom_status = status end
    end
  end
end

return M

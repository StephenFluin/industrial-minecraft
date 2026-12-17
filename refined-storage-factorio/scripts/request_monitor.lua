-- The request monitor's window: one button per item that exporters ask for and the network holds
-- none of, numbered with how many exporters are waiting on it. Opening a monitor opens this
-- instead of the constant combinator it is built on.
local R = {}

local MONITOR = "imf-request-monitor"
local FRAME = "imf_request_monitor"
local COLUMNS = 10

local network   -- scripts.storage_network, set by R.init

function R.init(storage_network) network = storage_network end

local function views()
  storage.rs.monitor_views = storage.rs.monitor_views or {}
  return storage.rs.monitor_views
end

local function close(player)
  local frame = player.gui.screen[FRAME]
  if frame then frame.destroy() end
  views()[player.index] = nil
end

local function refresh(player)
  local view = views()[player.index]
  local frame = player.gui.screen[FRAME]
  if not (view and frame) then return end
  local monitor = view.monitor
  if not (monitor and monitor.valid) then close(player) return end
  local list = network.unmet(monitor)
  local body = frame.body
  if not list then
    body.status.caption = monitor.custom_status and monitor.custom_status.label or {"imf.rs-interface-offline"}
  elseif #list == 0 then
    body.status.caption = {"imf.rs-monitor-all-met"}
  else
    body.status.caption = {"imf.rs-monitor-unmet", #list}
  end
  -- rebuilt only when the list changes, so a tooltip under the mouse stays open
  local signature = {}
  for index, entry in ipairs(list or {}) do signature[index] = entry.name .. "/" .. entry.quality .. "=" .. entry.exporters end
  signature = table.concat(signature, ",")
  if view.signature == signature then return end
  view.signature = signature
  local grid = body.scroll.grid
  grid.clear()
  for _, entry in ipairs(list or {}) do
    local proto = prototypes.item[entry.name]
    if proto then
      grid.add{
        type = "sprite-button", sprite = "item/" .. entry.name, number = entry.exporters, style = "red_slot_button",
        quality = entry.quality ~= "normal" and entry.quality or nil,
        tooltip = {"imf.rs-monitor-item", proto.localised_name, entry.exporters}
      }
    end
  end
end

local function open(player, monitor)
  close(player)
  local frame = player.gui.screen.add{type = "frame", name = FRAME, direction = "vertical"}
  local bar = frame.add{type = "flow", name = "bar", direction = "horizontal"}
  bar.drag_target = frame
  bar.add{type = "label", caption = monitor.localised_name, style = "frame_title", ignored_by_interaction = true}
  local handle = bar.add{type = "empty-widget", style = "draggable_space_header", ignored_by_interaction = true}
  handle.style.horizontally_stretchable = true
  handle.style.height = 24
  handle.style.minimal_width = 40
  bar.add{type = "sprite-button", name = "imf_monitor_close", sprite = "utility/close", style = "frame_action_button",
    tags = {imf_monitor = "close"}}
  local body = frame.add{type = "frame", name = "body", style = "inside_shallow_frame_with_padding", direction = "vertical"}
  body.add{type = "label", name = "status", style = "caption_label"}
  local scroll = body.add{type = "scroll-pane", name = "scroll", style = "deep_slots_scroll_pane"}
  scroll.style.top_margin = 8
  scroll.style.minimal_height = 40 * 3
  scroll.style.maximal_height = 40 * 10
  scroll.style.minimal_width = 40 * COLUMNS + 12
  scroll.add{type = "table", name = "grid", column_count = COLUMNS, style = "filter_slot_table"}
  local hint = body.add{type = "label", caption = {"imf.rs-monitor-hint"}}
  hint.style.single_line = false
  hint.style.maximal_width = 40 * COLUMNS + 12
  hint.style.top_margin = 8
  frame.force_auto_center()
  views()[player.index] = {monitor = monitor}
  player.opened = frame
  refresh(player)
end

function R.on_gui_opened(player, entity)
  if entity.name == MONITOR then open(player, entity) end
end

function R.on_gui_closed(player, element)
  if element and element.valid and element.name == FRAME then close(player) end
end

function R.on_gui_click(player, event)
  local element = event.element
  if element.valid and element.tags and element.tags.imf_monitor == "close" then close(player) end
end

-- Called after every network update.
function R.update()
  for player_index in pairs(views()) do
    local player = game.get_player(player_index)
    if player and player.connected and player.gui.screen[FRAME] then
      refresh(player)
    else
      views()[player_index] = nil
    end
  end
end

return R

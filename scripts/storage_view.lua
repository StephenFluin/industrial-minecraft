-- The storage interface's window: one button per kind of item with its total count, instead of
-- a grid of slots. Opening an interface opens this; the "Slots" button shows the plain chest view.
local V = {}
local util = require("util")

local INTERFACE = "imf-storage-terminal"
local FRAME = "imf_storage_view"
local COLUMNS = 10

local network   -- scripts.storage_network, set by V.init

function V.init(storage_network) network = storage_network end

local function views()
  storage.rs.views = storage.rs.views or {}
  return storage.rs.views
end

local function close(player)
  local frame = player.gui.screen[FRAME]
  if frame then frame.destroy() end
  views()[player.index] = nil
end

local function quality_level(name)
  local quality = prototypes.quality[name]
  return quality and quality.level or 0
end

-- How a player has chosen to sort the window: "standard" (the game's own item order) or "count".
local function sort_mode(player)
  local modes = storage.rs.view_sort
  return modes and modes[player.index] or "standard"
end

-- Totals by item and quality. Standard order is the game's own (group, subgroup, item, quality), so
-- a button keeps its place while counts change; by quantity puts the largest first, with standard
-- order between equal counts.
local function totals(inventory, search, mode)
  local list = {}
  for _, item in pairs(inventory.get_contents()) do
    local proto = prototypes.item[item.name]
    if proto and (search == "" or item.name:gsub("-", " "):find(search, 1, true) or item.name:find(search, 1, true)) then
      list[#list + 1] = {
        name = item.name, quality = item.quality or "normal", count = item.count, proto = proto,
        sort = {proto.group.order, proto.subgroup.order, proto.order, item.name}, level = quality_level(item.quality or "normal")
      }
    end
  end
  table.sort(list, function(a, b)
    if mode == "count" and a.count ~= b.count then return a.count > b.count end
    for i = 1, 4 do
      if a.sort[i] ~= b.sort[i] then return a.sort[i] < b.sort[i] end
    end
    return a.level < b.level
  end)
  return list
end

local function key_of(name, quality) return name .. "/" .. (quality or "normal") end

-- Bring a grid of item buttons in line with `items` without rebuilding it. A button is only
-- created when its item appears and destroyed when it is gone; otherwise just its count and
-- tooltip change, and it is moved into place by swapping. Rebuilding would destroy the button
-- under the mouse between press and release, and the game would drop the click. `first` is the
-- index of the first item button (after any fixed buttons at the start of the grid). With `hold`,
-- buttons already shown keep their order and new items go after them, so a list sorted by count
-- does not reshuffle as counts change.
local function sync(grid, items, kind, tooltip_key, first, hold)
  local existing = {}
  for _, child in pairs(grid.children) do
    local tags = child.tags
    if tags.imf_view == kind then
      local key = key_of(tags.item, tags.quality)
      if existing[key] then child.destroy() else existing[key] = child end
    end
  end
  if hold then
    local place, held, added = {}, {}, {}
    for key, button in pairs(existing) do place[key] = button.get_index_in_parent() end
    for _, item in ipairs(items) do
      local at = place[key_of(item.name, item.quality)]
      if at then held[#held + 1] = {at = at, item = item} else added[#added + 1] = item end
    end
    table.sort(held, function(a, b) return a.at < b.at end)
    items = {}
    for _, entry in ipairs(held) do items[#items + 1] = entry.item end
    for _, item in ipairs(added) do items[#items + 1] = item end
  end
  local wanted = {}
  for _, item in ipairs(items) do wanted[key_of(item.name, item.quality)] = true end
  for key, button in pairs(existing) do
    if not wanted[key] then
      button.destroy()
      existing[key] = nil
    end
  end
  for index, item in ipairs(items) do
    local button = existing[key_of(item.name, item.quality)]
    local tooltip = {tooltip_key, item.proto.localised_name, util.format_number(item.count), item.proto.stack_size}
    if not button then
      button = grid.add{
        type = "sprite-button", sprite = "item/" .. item.name, number = item.count, style = "slot_button",
        quality = item.quality ~= "normal" and item.quality or nil, tooltip = tooltip,
        tags = {imf_view = kind, item = item.name, quality = item.quality}
      }
    elseif button.number ~= item.count then
      button.number = item.count
      button.tooltip = tooltip
    end
    local at, want = button.get_index_in_parent(), first + index - 1
    if at ~= want then grid.swap_children(at, want) end
  end
end

-- `resort` puts a list sorted by count back in order; otherwise it holds its order while counts
-- change, and is only sorted again when the window opens, the search changes or the sort is switched.
local function refresh(player, resort)
  local view = views()[player.index]
  local frame = player.gui.screen[FRAME]
  if not (view and frame) then return end
  local interface = view.interface
  if not (interface and interface.valid) then close(player) return end
  local body = frame.panes.body
  local inventory, capacity, used = network.inventory(interface)
  -- the player's own items, one button per kind
  local main = player.get_main_inventory()
  local mode = sort_mode(player)
  local hold = mode == "count" and not resort
  sync(frame.panes.mine.scroll.grid, main and totals(main, "", mode) or {}, "mine", "imf.rs-view-mine", 1, hold)
  local grid = body.scroll.grid
  if not inventory then
    grid.clear()
    body.status.caption = interface.custom_status and interface.custom_status.label or {"imf.rs-view-empty"}
    body.fill.value = 0
    return
  end
  body.status.caption = {"imf.rs-view-status", util.format_number(used), util.format_number(capacity)}
  body.fill.value = capacity > 0 and math.min(1, used / capacity) or 1
  body.fill.style.color = used >= capacity and {1, 0.25, 0.2} or (used >= capacity * 0.8 and {1, 0.8, 0.2} or {0.3, 0.85, 0.35})
  if not grid.imf_view_store then
    grid.add{type = "sprite-button", name = "imf_view_store", sprite = "utility/import", style = "slot_button",
      tooltip = {"imf.rs-view-store"}, tags = {imf_view = "store"}, index = 1}
  end
  sync(grid, totals(inventory, view.search or "", mode), "item", "imf.rs-view-item", 2, hold)
end

local function open(player, interface)
  close(player)
  local frame = player.gui.screen.add{type = "frame", name = FRAME, direction = "vertical"}
  local bar = frame.add{type = "flow", name = "bar", direction = "horizontal"}
  bar.drag_target = frame
  bar.add{type = "label", caption = interface.localised_name, style = "frame_title", ignored_by_interaction = true}
  local handle = bar.add{type = "empty-widget", style = "draggable_space_header", ignored_by_interaction = true}
  handle.style.horizontally_stretchable = true
  handle.style.height = 24
  handle.style.minimal_width = 40
  bar.add{type = "button", name = "imf_view_slots", caption = {"imf.rs-view-slots"}, tooltip = {"imf.rs-view-slots-tip"},
    style = "frame_button", tags = {imf_view = "slots"}}.style.width = 64
  bar.add{type = "sprite-button", name = "imf_view_close", sprite = "utility/close", style = "frame_action_button",
    tags = {imf_view = "close"}}
  local panes = frame.add{type = "flow", name = "panes", direction = "horizontal"}
  panes.style.horizontal_spacing = 12
  local mine = panes.add{type = "frame", name = "mine", style = "inside_shallow_frame_with_padding", direction = "vertical"}
  mine.add{type = "label", caption = {"imf.rs-view-inventory"}, style = "caption_label"}
  local mine_scroll = mine.add{type = "scroll-pane", name = "scroll", style = "deep_slots_scroll_pane"}
  mine_scroll.style.top_margin = 8
  mine_scroll.style.minimal_height = 40 * 6
  mine_scroll.style.maximal_height = 40 * 14
  mine_scroll.style.minimal_width = 40 * COLUMNS + 12
  mine_scroll.add{type = "table", name = "grid", column_count = COLUMNS, style = "filter_slot_table"}
  local mine_hint = mine.add{type = "label", caption = {"imf.rs-view-mine-hint"}}
  mine_hint.style.single_line = false
  mine_hint.style.maximal_width = 40 * COLUMNS
  mine_hint.style.top_margin = 8
  local body = panes.add{type = "frame", name = "body", style = "inside_shallow_frame_with_padding", direction = "vertical"}
  body.add{type = "label", name = "status"}
  local fill = body.add{type = "progressbar", name = "fill"}
  fill.style.horizontally_stretchable = true
  local row = body.add{type = "flow", name = "row", direction = "horizontal"}
  row.style.vertical_align = "center"
  row.style.top_margin = 8
  row.add{type = "label", caption = {"imf.rs-view-search"}}
  row.add{type = "textfield", name = "imf_view_search", clear_and_focus_on_right_click = true}
  local gap = row.add{type = "empty-widget"}
  gap.style.horizontally_stretchable = true
  row.add{type = "label", caption = {"imf.rs-view-sort"}}
  row.add{
    type = "switch", name = "imf_view_sort", tooltip = {"imf.rs-view-sort-tip"},
    left_label_caption = {"imf.rs-view-sort-standard"}, right_label_caption = {"imf.rs-view-sort-count"},
    switch_state = sort_mode(player) == "count" and "right" or "left"
  }
  local scroll = body.add{type = "scroll-pane", name = "scroll", style = "deep_slots_scroll_pane"}
  scroll.style.top_margin = 8
  scroll.style.minimal_height = 40 * 6
  scroll.style.maximal_height = 40 * 12
  scroll.style.minimal_width = 40 * COLUMNS + 12
  scroll.add{type = "table", name = "grid", column_count = COLUMNS, style = "filter_slot_table"}
  local hint = body.add{type = "label", caption = {"imf.rs-view-hint"}}
  hint.style.single_line = false
  hint.style.maximal_width = 40 * COLUMNS
  hint.style.top_margin = 8
  views()[player.index] = {interface = interface, search = ""}
  frame.force_auto_center()
  player.opened = frame
  refresh(player)
end

-- Move up to `count` of an item out of the network into a stack or an inventory. Whole stacks are
-- moved, so ammo counts, durability and spoilage are kept.
local function withdraw(inventory, name, quality, count, cursor, into)
  local moved = 0
  for index = #inventory, 1, -1 do
    if moved >= count then break end
    local stack = inventory[index]
    if stack.valid_for_read and stack.name == name and stack.quality.name == quality then
      local want = math.min(stack.count, count - moved)
      if cursor then
        local before = cursor.valid_for_read and cursor.count or 0
        cursor.transfer_stack(stack, want)
        local got = (cursor.valid_for_read and cursor.count or 0) - before
        moved = moved + got
        if got < want then break end
      elseif want == stack.count then
        local got = into.insert(stack)
        if got > 0 then
          moved = moved + got
          if got == stack.count then stack.clear() else stack.count = stack.count - got end
        end
        if got < want then break end
      else
        local got = into.insert{name = name, quality = quality, count = want}
        if got > 0 then
          stack.count = stack.count - got
          moved = moved + got
        end
        if got < want then break end
      end
    end
  end
  inventory.sort_and_merge()
  return moved
end

-- Move up to `count` of an item from the player's inventory into the network.
local function deposit(main, inventory, name, quality, count)
  local moved = 0
  for index = 1, #main do
    if moved >= count then break end
    local stack = main[index]
    if stack.valid_for_read and stack.name == name and stack.quality.name == quality then
      local want = math.min(stack.count, count - moved)
      local got
      if want == stack.count then
        got = network.store(inventory, stack)
      else
        got = network.store(inventory, {name = name, quality = quality, count = want})
      end
      if got > 0 then
        moved = moved + got
        if got >= stack.count then stack.clear() else stack.count = stack.count - got end
      end
      if got < want then break end
    end
  end
  return moved
end

function V.on_player_inventory_changed(player)
  if views()[player.index] then refresh(player) end
end

function V.on_gui_opened(player, entity)
  if entity.name ~= INTERFACE and entity.name ~= "imf-logistic-interface" then return end
  local flags = storage.rs.slot_view or {}
  if flags[player.index] then
    flags[player.index] = nil   -- they asked for the plain chest view this once
    return
  end
  open(player, entity)
end

function V.on_gui_closed(player, element)
  if element and element.valid and element.name == FRAME then close(player) end
end

function V.on_gui_text_changed(player, element)
  if element.name ~= "imf_view_search" then return end
  local view = views()[player.index]
  if view then
    view.search = element.text:lower()
    refresh(player, true)
  end
end

function V.on_gui_switch_state_changed(player, element)
  if element.name ~= "imf_view_sort" or not views()[player.index] then return end
  storage.rs.view_sort = storage.rs.view_sort or {}
  storage.rs.view_sort[player.index] = element.switch_state == "right" and "count" or nil
  refresh(player, true)
end

function V.on_gui_click(player, event)
  local element = event.element
  local tags = element.valid and element.tags
  local what = tags and tags.imf_view
  if not what then return end
  local view = views()[player.index]
  if not view then return end
  if what == "close" then close(player) return end
  local interface = view.interface
  if not (interface and interface.valid) then close(player) return end
  if what == "slots" then
    storage.rs.slot_view = storage.rs.slot_view or {}
    storage.rs.slot_view[player.index] = true
    close(player)
    player.opened = interface
    return
  end
  local inventory = network.inventory(interface)
  if not inventory then
    -- say why nothing happened instead of ignoring the click
    player.create_local_flying_text{
      text = interface.custom_status and interface.custom_status.label or {"imf.rs-interface-offline"},
      create_at_cursor = true
    }
    refresh(player)
    return
  end
  local cursor = player.cursor_stack
  if cursor and cursor.valid_for_read then
    -- an item in hand: store it, whichever button was clicked
    if event.button == defines.mouse_button_type.left then
      local moved = network.store(inventory, cursor)
      if moved > 0 then
        if moved >= cursor.count then cursor.clear() else cursor.count = cursor.count - moved end
      else
        player.create_local_flying_text{text = {"imf.rs-port-full"}, create_at_cursor = true}
      end
    end
  elseif what == "mine" and prototypes.item[tags.item] and player.get_main_inventory() then
    local size = prototypes.item[tags.item].stack_size
    local count = event.control and math.huge or
      (event.button == defines.mouse_button_type.right and math.max(1, math.floor(size / 2)) or size)
    if deposit(player.get_main_inventory(), inventory, tags.item, tags.quality, count) == 0 then
      player.create_local_flying_text{text = {"imf.rs-port-full"}, create_at_cursor = true}
    end
  elseif what == "item" and cursor and prototypes.item[tags.item] then
    local size = prototypes.item[tags.item].stack_size
    local main = player.get_main_inventory()
    if event.control and main then
      withdraw(inventory, tags.item, tags.quality, math.huge, nil, main)
    elseif event.shift and main then
      withdraw(inventory, tags.item, tags.quality, size, nil, main)
    elseif event.button == defines.mouse_button_type.right then
      withdraw(inventory, tags.item, tags.quality, math.max(1, math.floor(size / 2)), cursor)
    else
      withdraw(inventory, tags.item, tags.quality, size, cursor)
    end
  end
  refresh(player)
end

-- Called after every network update.
function V.update()
  for player_index in pairs(views()) do
    local player = game.get_player(player_index)
    if player and player.connected and player.gui.screen[FRAME] then
      refresh(player)
    else
      views()[player_index] = nil
    end
  end
end

return V

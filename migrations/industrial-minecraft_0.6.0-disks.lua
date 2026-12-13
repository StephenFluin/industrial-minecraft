-- 0.6.0 turned placeable storage drives into disk drives that hold disk items. The JSON migration
-- has just converted every old drive into an empty disk drive, so give each one a starter disk back.
for _, surface in pairs(game.surfaces) do
  for _, drive in pairs(surface.find_entities_filtered{name = "imf-disk-drive"}) do
    local inventory = drive.get_inventory(defines.inventory.chest)
    if inventory and inventory.is_empty() then inventory.insert{name = "imf-storage-disk-1k", count = 1} end
  end
end

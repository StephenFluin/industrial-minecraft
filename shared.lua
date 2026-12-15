-- Numbers used by both the prototypes and the runtime script.
return
{
  rs =
  {
    range = 40,        -- tiles (square) around a controller
    range_per_upgrade = 16,   -- extra tiles per range upgrade in a disk drive within the base range
    max_range_upgrades = 4,
    slot_step = 16,    -- 0.11 and 0.12 stores came in steps of this many slots; kept so old saves load
    vault_slots = 1000, -- kinds of item the store can hold (each slot holds any amount of one item)
    max_slots = 480,   -- size of the old slot-based stores
    base_kw = 100,     -- controller idle draw
    interface_kw = 20, -- per connected interface
    planetary_kw = 20, -- a controller holding a planetary link
    quantum_kw = 50,   -- a controller holding a quantum link
    port_kw = 30,      -- drawn from the grid by each importer or exporter
    port_items = 12,   -- items an importer or exporter moves per half second
    max_speed_upgrades = 4, -- speed upgrades an importer or exporter takes; each doubles what it moves
    extra_filters = 10, -- filter slots an importer or exporter has on top of an inserter's five
    drive_slots = 8,   -- disks a disk drive holds
    -- Each disk holds four times the one below and draws twice its power, so bigger disks cost
    -- less per item.
    disks =
    {
      {id = "1k", items = 1000, kw = 5, tint = {r = 0.85, g = 0.88, b = 0.95}},
      {id = "4k", items = 4000, kw = 10, tint = {r = 0.45, g = 0.9, b = 0.55}},
      {id = "16k", items = 16000, kw = 20, tint = {r = 0.4, g = 0.7, b = 1.0}},
      {id = "64k", items = 64000, kw = 40, tint = {r = 0.8, g = 0.5, b = 1.0}},
      {id = "256k", items = 256000, kw = 80, tint = {r = 1.0, g = 0.67, b = 0.31}},
      {id = "1024k", items = 1024000, kw = 160, tint = {r = 1.0, g = 0.37, b = 0.37}},
      {id = "4096k", items = 4096000, kw = 320, tint = {r = 1.0, g = 0.84, b = 0.27}},
      {id = "16384k", items = 16384000, kw = 640, tint = {r = 0.47, g = 0.94, b = 0.9}}
    }
  },
  flux =
  {
    transfer_mw = 20,  -- per plug or point
    storage_mj = 500   -- per flux storage
  }
}

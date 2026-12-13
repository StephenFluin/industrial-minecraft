-- Numbers used by both the prototypes and the runtime script.
return
{
  rs =
  {
    range = 24,        -- tiles (square) around a controller
    max_slots = 480,   -- size of the shared inventory
    base_kw = 100,     -- controller idle draw
    interface_kw = 20, -- per connected interface
    slot_kw = 1,       -- per slot of disk capacity
    port_kw = 30,      -- drawn from the grid by each importer or exporter
    port_items = 12,   -- items an importer or exporter moves per half second
    drive_slots = 8,   -- disks a disk drive holds
    disks =
    {
      {id = "1k", slots = 16, tint = {r = 0.85, g = 0.88, b = 0.95}},
      {id = "4k", slots = 48, tint = {r = 0.45, g = 0.9, b = 0.55}},
      {id = "16k", slots = 128, tint = {r = 0.4, g = 0.7, b = 1.0}},
      {id = "64k", slots = 320, tint = {r = 0.8, g = 0.5, b = 1.0}}
    }
  },
  flux =
  {
    transfer_mw = 20,  -- per plug or point
    storage_mj = 500   -- per flux storage
  }
}

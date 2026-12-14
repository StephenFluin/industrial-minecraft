-- Let every crafting machine's settings be pasted onto a storage importer or exporter (shift +
-- right-click the machine, shift + left-click the port), as onto a requester chest. The script
-- then sets the port's filters from the recipe. Done last so machines from other mods are covered.
for _, kind in ipairs({"assembling-machine", "furnace"}) do
  for _, machine in pairs(data.raw[kind]) do
    machine.additional_pastable_entities = machine.additional_pastable_entities or {}
    table.insert(machine.additional_pastable_entities, "imf-storage-importer")
    table.insert(machine.additional_pastable_entities, "imf-storage-exporter")
  end
end

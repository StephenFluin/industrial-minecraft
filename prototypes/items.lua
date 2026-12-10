local lib = require("prototypes.lib")

local function material(name, order, extra)
  local item =
  {
    type = "item",
    name = name,
    icon = lib.icon(name:sub(5)),
    icon_size = 64,
    subgroup = "imf-materials",
    order = order,
    stack_size = 100
  }
  for k, v in pairs(extra or {}) do item[k] = v end
  return item
end

data:extend({
  material("imf-machine-casing", "a[casing]", {stack_size = 50}),
  material("imf-iron-dust", "b[dust]-a[iron]"),
  material("imf-copper-dust", "b[dust]-b[copper]"),
  material("imf-coal-dust", "b[dust]-c[coal]", {fuel_categories = {"chemical"}, fuel_value = "6MJ"}),
  material("imf-sand", "b[dust]-d[sand]"),
  material("imf-glass", "c[glass]"),
  material("imf-iron-clump", "d[clump]-a[iron]"),
  material("imf-copper-clump", "d[clump]-b[copper]")
})

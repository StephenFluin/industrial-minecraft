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
  material("imf-iron-dust", "a[dust]", {subgroup = "imf-ore-iron"}),
  material("imf-copper-dust", "a[dust]", {subgroup = "imf-ore-copper"}),
  material("imf-coal-dust", "b[coal-dust]", {fuel_categories = {"chemical"}, fuel_value = "6MJ"}),
  material("imf-sand", "c[sand]"),
  material("imf-glass", "d[glass]"),
  material("imf-iron-clump", "b[clump]", {subgroup = "imf-ore-iron"}),
  material("imf-copper-clump", "b[clump]", {subgroup = "imf-ore-copper"})
})

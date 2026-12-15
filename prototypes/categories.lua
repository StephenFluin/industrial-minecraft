data:extend({
  {type = "recipe-category", name = "imf-macerating"},
  {type = "recipe-category", name = "imf-washing"},
  {type = "resource-category", name = "imf-lava"},
  {
    type = "item-subgroup",
    name = "imf-machines",
    group = "production",
    order = "a-imf"
  },
  {
    type = "item-subgroup",
    name = "imf-power",
    group = "production",
    order = "b-imf"
  },
  {
    type = "item-subgroup",
    name = "imf-materials",
    group = "intermediate-products",
    order = "b-imf"
  },
  -- One row per machine family, base machine first, then its upgrades.
  {type = "item-subgroup", name = "imf-crushers", group = "production", order = "a-imf-b"},
  {type = "item-subgroup", name = "imf-smelters", group = "production", order = "a-imf-c"},
  {type = "item-subgroup", name = "imf-washers", group = "production", order = "a-imf-d"},
  -- One row per metal: each processing stage, followed by the recipe that steps it back down.
  {type = "item-subgroup", name = "imf-ore-iron", group = "intermediate-products", order = "b-imf-a1"},
  {type = "item-subgroup", name = "imf-ore-copper", group = "intermediate-products", order = "b-imf-a2"},
  {type = "item-subgroup", name = "imf-alloys-circuits", group = "intermediate-products", order = "b-imf-a3"}
})

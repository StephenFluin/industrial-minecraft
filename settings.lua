data:extend({
  {
    type = "int-setting",
    name = "imf-quarry-radius",
    setting_type = "startup",
    default_value = 12,
    minimum_value = 4,
    maximum_value = 24,
    order = "a"
  },
  {
    type = "bool-setting",
    name = "imf-remove-burner-drill",
    setting_type = "startup",
    default_value = true,
    order = "b"
  },
  {
    type = "bool-setting",
    name = "imf-starting-lava",
    setting_type = "startup",
    default_value = true,
    order = "c"
  },
  {
    type = "bool-setting",
    name = "imf-quarry-effects",
    setting_type = "runtime-global",
    default_value = true,
    order = "a"
  }
})

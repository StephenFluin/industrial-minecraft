data:extend({
  {
    -- How much planetary and quantum links cost. Easy is the original recipe; default and hard make
    -- sharing a store across a planet, or across every planet, a late and expensive goal.
    type = "string-setting",
    name = "rsf-difficulty",
    setting_type = "startup",
    default_value = "default",
    allowed_values = {"easy", "default", "hard"},
    order = "a"
  }
})

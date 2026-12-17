-- Rewire the base early game around the new machines.
local techs = data.raw.technology

local function replace_prerequisite(tech_name, old, new)
  local tech = techs[tech_name]
  if not tech then return end
  tech.prerequisites = tech.prerequisites or {}
  local found = false
  for index, name in pairs(tech.prerequisites) do
    if name == old then
      tech.prerequisites[index] = new
      found = true
    elseif name == new then
      found = true
    end
  end
  if not found then table.insert(tech.prerequisites, new) end
end

-- Science now follows from the generator + macerator, not from steam.
replace_prerequisite("automation-science-pack", "steam-power", "imf-maceration")
if techs["steam-power"] then
  techs["steam-power"].prerequisites = {"imf-generator"}
end

-- No burner mining drills: you dig by hand until the quarry.
if settings.startup["imf-remove-burner-drill"].value then
  local recipe = data.raw.recipe["burner-mining-drill"]
  if recipe then
    recipe.enabled = false
    recipe.hidden = true
  end
  local item = data.raw.item["burner-mining-drill"]
  if item then item.hidden = true end
  local entity = data.raw["mining-drill"]["burner-mining-drill"]
  if entity then entity.hidden = true end
end

-- Dust smelting gets the same productivity research as plate smelting where
-- another mod (or Space Age) provides it.
for _, tech in pairs(techs) do
  for _, effect in pairs(tech.effects or {}) do
    if effect.type == "change-recipe-productivity" then
      if effect.recipe == "iron-plate" or effect.recipe == "copper-plate" then
        tech.imf_extra = tech.imf_extra or {}
        table.insert(tech.imf_extra, {
          type = "change-recipe-productivity",
          recipe = effect.recipe == "iron-plate" and "imf-iron-plate-from-dust" or "imf-copper-plate-from-dust",
          change = effect.change
        })
      end
    end
  end
  if tech.imf_extra then
    for _, effect in pairs(tech.imf_extra) do table.insert(tech.effects, effect) end
    tech.imf_extra = nil
  end
end

-- Factorio reads a trailing "-N" on a technology name as a level and looks up the locale key without it
-- ("imf-factories-4" -> "technology-name.imf-factories"). Each of ours has its own name, so point at it directly.
for name, technology in pairs(data.raw.technology) do
  if name:sub(1, 4) == "imf-" and name:match("%-%d+$") then
    technology.localised_name = technology.localised_name or {"technology-name." .. name}
    technology.localised_description = technology.localised_description or {"technology-description." .. name}
  end
end

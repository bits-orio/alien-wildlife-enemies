-- Map settings of AWE's own director (scripts/director/director.lua).
data:extend({
    { type = "string-setting", name = "awe-raid-frequency", setting_type = "runtime-global", order = "a",
      default_value = "normal", allowed_values = { "off", "rare", "normal", "frequent" } },
    { type = "bool-setting", name = "awe-raids-vulcanus", setting_type = "runtime-global", order = "b-a", default_value = true },
    { type = "bool-setting", name = "awe-raids-gleba", setting_type = "runtime-global", order = "b-b", default_value = true },
    { type = "bool-setting", name = "awe-raids-fulgora", setting_type = "runtime-global", order = "b-c", default_value = true },
    { type = "bool-setting", name = "awe-raids-aquilo", setting_type = "runtime-global", order = "b-d", default_value = true },
})

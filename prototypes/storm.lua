-- data-final-fixes: storm-born Arc Wraiths. Only when a host asks for them
-- (host rules storm_wraiths = true): every lightning strike then reports
-- itself to script ("awe-lightning-strike"), and a strike in the Fulgora
-- region may give birth to a wraith (scripts/creatures/fulgora_wraith.lua).
-- Without that rule vanilla lightning is left alone: on an open Fulgora
-- storms strike far too often for every strike to cost a script call.
local wanted = false
for _, md in pairs(data.raw["mod-data"] or {}) do
    if md.data_type == "awe-host-rules" and type(md.data) == "table" and md.data.storm_wraiths then wanted = true end
end
local lightning = data.raw.lightning and data.raw.lightning["lightning"]
if not (wanted and lightning) then return end

local hook = { type = "direct", action_delivery = { type = "instant", target_effects = {
    { type = "script", effect_id = "awe-lightning-strike" },
} } }
local se = lightning.strike_effect
if se == nil then
    lightning.strike_effect = hook
elseif se.type then
    lightning.strike_effect = { se, hook }
else
    se[#se + 1] = hook
end

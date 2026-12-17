-- Data-stage check of the footsteps (prototypes/footsteps.lua): every AWE unit with a run
-- animation has a walking_sound and its running_sound_animation_positions lie within
-- 1..frame_count of the run sheet, so a step or wingbeat can never be dropped for a
-- frame that does not exist; every Mire Stalker leg plays a step when it lands. A failure
-- logs AWE_TEST FAIL and stops the load (the runner fails on either).
-- The Arc Wraith (a floating jelly) and the Magma Wyrm (a segmented unit) have neither feet nor wings.
local NO_STEP = { ["awe-arc-wraith"] = true, ["awe-arc-wraith-calm"] = true }
local bad, checked = {}, 0

local function frame_count(anim)
    local l = anim.layers and anim.layers[1] or anim
    return l.frame_count or 1
end

for name, u in pairs(data.raw["unit"] or {}) do
    if name:find("^awe%-") and u.run_animation and not NO_STEP[name] then
        checked = checked + 1
        local n, pos = frame_count(u.run_animation), u.running_sound_animation_positions
        local v = u.walking_sound and u.walking_sound.variations
        if not (v and #v > 0 and u.walking_sound.aggregation) then
            bad[#bad + 1] = name .. ": no walking_sound with variations and aggregation"
        elseif not (pos and #pos > 0) then
            bad[#bad + 1] = name .. ": no running_sound_animation_positions"
        else
            for _, p in pairs(pos) do
                if p < 1 or p > n then bad[#bad + 1] = ("%s: position %s outside 1..%d"):format(name, tostring(p), n) end
            end
        end
    end
end
for name, u in pairs(data.raw["spider-unit"] or {}) do
    if name:find("^awe%-") then
        checked = checked + 1
        for i, l in pairs(u.spider_engine and u.spider_engine.legs or {}) do
            local ok = false
            for _, e in pairs(l.leg_hit_the_ground_trigger or {}) do ok = ok or e.type == "play-sound" end
            if not ok then bad[#bad + 1] = ("%s: leg %d has no step sound on landing"):format(name, i) end
        end
    end
end

if #bad > 0 or checked == 0 then
    log("AWE_TEST FAIL footsteps: " .. (checked == 0 and "no AWE unit found" or table.concat(bad, "; ")))
    error("AWE footsteps check failed: " .. (checked == 0 and "no AWE unit found" or table.concat(bad, "; ")))
end
log("AWE_TEST PASS footsteps-data (" .. checked .. " units: walking_sound and positions within the run sheet)")

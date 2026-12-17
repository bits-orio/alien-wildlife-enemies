-- AWE's modules. Each exports register(bus) and is listed here once; the
-- bus charges each one's handler time to its name in the dev profiler.
local MODULES = {
    { "wyrm", "scripts.creatures.wyrm" },
    { "cinder", "scripts.creatures.cinder" },
    { "gleba", "scripts.creatures.gleba" },
    { "fulgora", "scripts.creatures.fulgora" },
    { "aquilo", "scripts.creatures.aquilo" },
    { "director", "scripts.director.director" },
    { "dev", "scripts.scenes.dev_remote" },
}

return function(bus)
    for _, m in pairs(MODULES) do
        bus.owner = m[1]
        require(m[2]).register(bus)
    end
    bus.owner = nil
end

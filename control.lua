-- Alien Wildlife Enemies: runtime entry point. Modules subscribe through
-- one event bus (scripts/lib/bus.lua); the public remote interface "awe"
-- is scripts/api.lua, the dev and filming one "awe-dev" scripts/scenes/dev_remote.lua.
local bus = require("scripts.lib.bus")

require("scripts.modules")(bus)
require("scripts.api").register()

script.on_init(function() bus.run_init() end)
script.on_configuration_changed(function() bus.run_init() end)

bus.commit()

-- nvim -l normally skips the user's init.lua.
dofile(vim.fn.stdpath("config") .. "/init.lua")
local parsers = vim.split([[
bash css diff dockerfile git_config git_rebase gitcommit gitignore html javascript jsdoc json
lua luadoc make markdown markdown_inline nix python query regex rust toml tsx typescript vim vimdoc yaml
]], "%s+", { trimempty = true })
local ts = require("nvim-treesitter")
assert(ts.install(parsers, { max_jobs = 3, summary = true }):wait(600000), "parser installation failed")
for _, lang in ipairs(parsers) do assert(vim.treesitter.language.add(lang)) end

-- Run the same init.lua, lua/config and colors/ as Home Manager. Only the
-- things default.nix supplies (plugins, globals and tool paths) live here.
local checkout = vim.fn.expand("~/.local/share/mise/nvim-nixos")
local upstream = checkout .. "/modules/home/neovim"
vim.opt.rtp:prepend(upstream)
vim.g.nerd_font = true
local worktree = vim.fn.expand("~/nixos")
vim.g.nix_flake = vim.fn.filereadable(worktree .. "/flake.nix") == 1 and worktree or checkout
vim.g.nix_system = vim.fn.has("mac") == 1 and "darwinConfigurations.studio" or "nixosConfigurations.rodat"

local data = vim.fn.stdpath("data")
vim.env.PATH = data .. "/nixd/bin:" .. data .. "/nixfmt/bin:" .. vim.env.PATH

-- Revisions from the checkout's flake.lock (nixpkgs vimPlugins).
local specs = {}
for repo, rev in pairs({
  ["nvim-treesitter/nvim-treesitter"] = "29212d826054bb2948fa9d3a99eca9bf6a050eb2",
  ["windwp/nvim-ts-autotag"] = "d7220b55e16ed3c04e88086256def5d282429493",
  ["neovim/nvim-lspconfig"] = "v2.12.0",
  ["b0o/SchemaStore.nvim"] = "98c0d97389a1d46d7ee442161e05e4175d3763ec",
  ["saghen/blink.cmp"] = "v1.10.2",
  ["rafamadriz/friendly-snippets"] = "b4d01b0fdf3c9a549961c2f9ffe8dc09be166219",
  ["stevearc/conform.nvim"] = "016802de402556da54c36bd7359b441266b01cdd",
  ["nvim-mini/mini.nvim"] = "v0.18.0",
  ["ibhagwan/fzf-lua"] = "5dca84ef44f37b960a128a43d044ee348ff86fb4",
  ["lewis6991/gitsigns.nvim"] = "a462f416e2ce4744531c6256252dee99a7d34a83",
  ["folke/which-key.nvim"] = "3aab2147e74890957785941f0c1ad87d0a44c15a",
  ["stevearc/oil.nvim"] = "v2.16.0",
}) do
  table.insert(specs, { src = "https://github.com/" .. repo, version = rev })
end
vim.pack.add(specs, { confirm = false })

-- mise installs npm packages in separate prefixes: prefer the project's TS,
-- then resolve the mise-managed tsserver on PATH.
vim.lsp.config("ts_ls", { init_options = { tsserver = { fallbackPath = "tsserver" } } })
dofile(upstream .. "/init.lua")

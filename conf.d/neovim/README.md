# Neovim on mise hosts

`mise bootstrap` checks out the pinned [NixOS config](https://github.com/nothumancode/nixos),
deploys `~/.config/nvim/init.lua`, installs Neovim and its language tools, then
runs `mise run nvim:setup`. There's no Home Manager activation. Both hosts run
the same `modules/home/neovim/init.lua`, config modules and Geist colorscheme.

The plugin revisions in `init.lua` come from that checkout's locked nixpkgs;
Neovim's built-in `vim.pack` installs them. The setup task installs the parser
set from `modules/home/neovim/default.nix` before the first editing session.
A working Nix installation is needed for nixd and nixfmt (and supplies man-db
if the host lacks `man`); the rest of the editor does not need Nix. Nix option
completion uses `~/nixos` if present, otherwise the pinned checkout.

**Check:** `mise exec -- nvim`, then `:checkhealth vim.lsp` or `:ConformInfo`
in a project file. Space shows the upstream leader menu. To rerun the parser
and Nix tool setup without reapplying machine-wide bootstrap, run
`mise run nvim:setup`.

**Update:** bump the checkout ref in `mise.toml`, compare its Neovim module and
locked nixpkgs with the plugin/tool/parser lists here, then bootstrap. On an
existing install use `:lua vim.pack.update()` to apply changed plugin pins and
`:TSUpdate` for the corresponding parser revisions.

# Interactive bash, on top of Debian's ~/.bashrc, which sources this from its
# last line (see ./mise.toml). Vi mode and completion keys live in ./inputrc.
#
# Nothing here runs per keystroke: line editing is plain readline (C), no
# line-editor framework. Startup adds two process spawns (fzf, oh-my-posh);
# each prompt runs oh-my-posh once.

[[ $- == *i* ]] || return 0
set -o vi

# PATH without WSL's Windows directories (/mnt/c/..., a slow 9P mount): looking
# up a missing command there takes ~100 ms, listing them for <Tab> ~1 s.
__rc_linux_path() {
  local IFS=: dir out=''
  for dir in $PATH; do
    [[ $dir == /mnt/* ]] || out+=${out:+:}$dir
  done
  printf -v "$1" %s "$out"
}
__rc_have() {
  local linux_path
  __rc_linux_path linux_path
  PATH=$linux_path command -v "$1" >/dev/null
}

# ── History: large, deduplicated, timestamped, saved after every command ─────
# Start a command with a space to keep it out. Ctrl-R (fzf) also searches what
# other panes and sessions ran since this shell started.
HISTSIZE=100000
HISTFILESIZE=200000
HISTCONTROL=ignoreboth:erasedups
HISTIGNORE='&:[bf]g:exit:clear:history'
HISTTIMEFORMAT='%F %T  '
shopt -s histappend cmdhist

shopt -s autocd cdspell dirspell globstar checkjobs no_empty_cmd_completion

# ── Completion ───────────────────────────────────────────────────────────────
# ~/.bashrc loads bash-completion, which lazy-loads one script per command on
# its first <Tab>; `mise run bash:completions` writes them for mise's tools.
#
# On WSL, bash would read all ~36 Windows PATH directories on every <Tab> on a
# command name (~1 s). Complete command names from the Linux part of PATH plus
# a daily cache of the Windows programs (*.exe, ...), refreshed in the background.
if [[ $PATH == */mnt/* ]]; then
  __rc_win_cmds=${XDG_CACHE_HOME:-$HOME/.cache}/bash/windows-commands

  __rc_complete_command() {
    local cur=${COMP_WORDS[COMP_CWORD]} linux_path words=()
    if [[ $cur == */* ]]; then # ./script, ~/bin/tool, some/dir (autocd)
      compopt -o filenames
      mapfile -t COMPREPLY < <(compgen -f -- "$cur")
      return
    fi
    __rc_linux_path linux_path
    [[ -r $__rc_win_cmds ]] && mapfile -t -s 1 words <"$__rc_win_cmds"
    mapfile -t COMPREPLY < <(
      PATH=$linux_path compgen -c -- "$cur"
      ((${#words[@]})) && compgen -W "${words[*]}" -- "$cur"
    )
  }
  complete -I -F __rc_complete_command

  __rc_win_cmds_refresh() {
    local IFS=: dir f tmp=$__rc_win_cmds.$$
    shopt -s nullglob nocasematch
    mkdir -p "${__rc_win_cmds%/*}"
    {
      echo "$EPOCHSECONDS"
      for dir in $PATH; do
        [[ $dir == /mnt/* && -d $dir ]] || continue
        for f in "$dir"/*; do
          case ${f##*/} in
            *.exe | *.cmd | *.bat | *.com) echo "${f##*/}" ;;
            *.*) ;;
            *) [[ -f $f ]] && echo "${f##*/}" ;; # extensionless: files only
          esac
        done
      done
    } >"$tmp" && mv -f "$tmp" "$__rc_win_cmds"
  }
  __rc_ts=0
  [[ -r $__rc_win_cmds ]] && read -r __rc_ts <"$__rc_win_cmds"
  ((EPOCHSECONDS - __rc_ts > 86400)) && (__rc_win_cmds_refresh 2>/dev/null &)
  unset __rc_ts
fi

# ── fzf: Ctrl-R history, Ctrl-T files, Alt-C cd, `**<Tab>` fuzzy paths ───────
if __rc_have fzf; then
  export FZF_DEFAULT_COMMAND='fd --type f --hidden --exclude .git'
  export FZF_CTRL_T_COMMAND=$FZF_DEFAULT_COMMAND
  export FZF_ALT_C_COMMAND='fd --type d --hidden --exclude .git'
  # Vercel palette, as in Neovim/tmux/herdr
  export FZF_DEFAULT_OPTS="--layout=reverse --info=inline-right --prompt='› ' --pointer='›' --marker='+' --gutter=' '
    --color=fg:#a1a1a1,fg+:#ededed,bg+:#1a1a1a,hl:#52a8ff,hl+:#52a8ff,query:#ededed,gutter:-1
    --color=prompt:#ededed,pointer:#ededed,marker:#62c073,info:#666666,header:#666666,spinner:#666666
    --color=border:#2e2e2e,separator:#2e2e2e,scrollbar:#2e2e2e"
  eval "$(fzf --bash)"
  _fzf_compgen_path() { fd --hidden --exclude .git . "$1"; }
  _fzf_compgen_dir() { fd --type d --hidden --exclude .git . "$1"; }

  __rc_fzf_history() {
    history -n # pull in commands other shells appended since
    __fzf_history__
  }
  bind -m emacs-standard -x '"\C-r": __rc_fzf_history'
  bind -m vi-insert -x '"\C-r": __rc_fzf_history'
  bind -m vi-command -x '"\C-r": __rc_fzf_history'
fi

# ── Prompt: oh-my-posh (./vercel.omp.toml) ───────────────────────────────────
if __rc_have oh-my-posh; then
  eval "$(oh-my-posh init bash --config ~/.config/oh-my-posh/vercel.omp.toml)"
fi
if ! declare -F _omp_hook >/dev/null; then
  # until `mise install` has fetched oh-my-posh: same look, minus git
  PROMPT_DIRTRIM=3
  PS1='\[\e[38;2;161;161;161m\]\w \[\e[38;2;237;237;237m\]›\[\e[0m\] '
fi

__rc_status() { return "$1"; }
__rc_prompt() {
  local status=$?
  history -a
  if declare -F _omp_hook >/dev/null; then
    __rc_status "$status"
    _omp_hook
  fi
  return "$status"
}
# Run first, so history and oh-my-posh see the finished command's exit status,
# then pass it on to the other hooks (mise, the terminal's shell integration).
__rc_pc=()
for __rc_c in "${PROMPT_COMMAND[@]}"; do
  __rc_c=${__rc_c//_omp_hook/:}
  [[ $__rc_c == @(|:|__rc_prompt) ]] || __rc_pc+=("$__rc_c")
done
PROMPT_COMMAND=(__rc_prompt "${__rc_pc[@]}")
unset __rc_c __rc_pc

# $ENV for the interactive sh that `sandbox sh`, `ssh` and `connect` start in
# a sandbox (sandbox-wrapper sets ENV when it creates one). That sh would go on
# to run `bash --norc -i`, which skips ~/.bashrc, so this runs `bash -i` in its
# place. ENV is unset first: programs started from the shell don't see it, and
# an `sh` typed later is a plain sh.
unset ENV
case $- in
*i*) exec "${SHELL:-bash}" -i ;;
esac

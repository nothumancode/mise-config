#!/usr/bin/env -S mise exec fnox doppler usage -- usage bash
#USAGE bin "fsg"
#USAGE about "Add a Doppler secret to the global fnox config"
#USAGE flag "-P --profile <profile>" help="fnox profile to add the secret to (default: FNOX_PROFILE, then default)"
#USAGE arg "<key>" help="Secret key present in Doppler (in DOPPLER_PROJECT / DOPPLER_CONFIG)"
set -euo pipefail

profile_args=()
if [[ -n "${usage_profile:-}" ]]; then
  profile_args=(--profile "$usage_profile")
fi

exec fnox "${profile_args[@]}" set -g "$usage_key" "$usage_key" -p doppler

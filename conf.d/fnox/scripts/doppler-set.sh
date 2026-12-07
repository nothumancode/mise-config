#!/usr/bin/env -S mise exec doppler usage -- usage bash
#USAGE bin "ds"
#USAGE about "Set a Doppler secret"
#USAGE arg "<key>" help="Secret key in Doppler (in DOPPLER_PROJECT / DOPPLER_CONFIG)"
#USAGE arg "<value>" help="Value to store"
set -euo pipefail

printf '%s\n' "$usage_value" | doppler secrets set "$usage_key"

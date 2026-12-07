#!/usr/bin/env -S mise exec doppler usage -- usage bash
#USAGE bin "dg"
#USAGE about "Print a Doppler secret's value"
#USAGE arg "<key>" help="Secret key in Doppler (in DOPPLER_PROJECT / DOPPLER_CONFIG)"
set -euo pipefail

exec doppler secrets get "$usage_key" --plain

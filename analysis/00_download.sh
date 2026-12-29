#!/usr/bin/env bash
# Fetches the raw inputs: CPCB station AQI (via the open india-cpcb-aqi dataset) and NOAA airport weather.
set -euo pipefail
RAW=${1:-raw}; mkdir -p "$RAW/weather"
git clone --depth 1 https://github.com/Vonter/india-cpcb-aqi "$RAW/india-cpcb-aqi"
get() { curl -sf "https://noaa-ghcnh-pds.s3.amazonaws.com/hourly/access/by-year/$1/psv/GHCNh_$2_$1.psv" | cut -d'|' -f1,3,12,18,30,36,42,54,60,132,138,282,318 | gzip > "$RAW/weather/$2_$1.gz"; }
# Delhi, Mumbai, Chennai, Kolkata, Bengaluru
for y in $(seq 2017 2026); do for s in INI0000VIDP INI0000VABB INI0000VOMM INU042809-1 INI0000VOBL; do get "$y" "$s"; done; done
# Coimbatore comes from the older ISD archive, which stops in August 2025
for y in $(seq 2019 2025); do curl -sf "https://noaa-isd-pds.s3.amazonaws.com/data/$y/433210-99999-$y.gz" -o "$RAW/weather/isd_$y.gz"; done

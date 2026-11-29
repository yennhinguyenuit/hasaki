#!/usr/bin/env bash
set -euo pipefail
python /opt/hasaki/scripts/bench_setup.py --new --if-needed --repo /opt/hasaki --bench /home/frappe/hasaki-bench --site "$HASAKI_SITE"
cd /home/frappe/hasaki-bench
exec bench start

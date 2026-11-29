#!/bin/bash
# Lane W4: start stack A (API 8000, worker, vite 4173) and stack B (API 8001, worker, vite 4174). usage: start_all.sh
W=/home/user/OptionsForOptions2/tests_browser/r3_plan_walk_4_1129; source $W/env.sh
unset HTTPS_PROXY HTTP_PROXY https_proxy http_proxy ALL_PROXY all_proxy
env -u OFO_SCENARIO -u TCD bash $W/api_start.sh tg; env -u OFO_SCENARIO -u TCD bash $W/worker_start.sh tg; export OFO_SCENARIO=${OFO_SCENARIO:-PATH-01}; bash $W/api_start.sh dev; bash $W/worker_start.sh dev
cd $BUILD/frontend
[ -f /tmp/claude-0/vite-tg.pid ] && kill -0 "$(cat /tmp/claude-0/vite-tg.pid)" 2>/dev/null || { nohup npx vite preview --host 127.0.0.1 --port 4173 > /tmp/claude-0/vite-tg.log 2>&1 & echo $! > /tmp/claude-0/vite-tg.pid; }
[ -f /tmp/claude-0/vite-dev.pid ] && kill -0 "$(cat /tmp/claude-0/vite-dev.pid)" 2>/dev/null || { OFO_API_TARGET=http://127.0.0.1:8001 nohup npx vite preview --host 127.0.0.1 --port 4174 > /tmp/claude-0/vite-dev.log 2>&1 & echo $! > /tmp/claude-0/vite-dev.pid; }
sleep 12
for p in 8000 8001 4173 4174; do curl -s -m8 -o /dev/null -w "$p %{http_code}\n" http://127.0.0.1:$p/; done

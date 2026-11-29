#!/bin/bash
# Lane W4: stop only the processes this lane started (PID files in /tmp/claude-0)
for f in "$@"; do p=$(cat /tmp/claude-0/$f.pid 2>/dev/null); [ -n "$p" ] && kill "$p" 2>/dev/null; done; sleep 2

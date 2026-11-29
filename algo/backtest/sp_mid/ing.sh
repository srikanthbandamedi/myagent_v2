#!/bin/bash
# ingest every saved historicals result, then delete it
D=/root/.claude/projects/-home-claude-mytradingsite/b87c6a2b-fd4b-5b1f-8138-9c57a28dd6da/tool-results
cd /mnt/project-files/T-V3-investing-com/backtest/sp_mid/
F=$(ls $D/mcp-Robinhood-get_equity_historicals-*.txt 2>/dev/null)
[ -z "$F" ] && { echo none; exit; }
python3 ingest.py $F | tail -1 && rm $F && echo; ls bars | wc -l

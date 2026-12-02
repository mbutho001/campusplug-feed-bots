#!/bin/bash
cd ~/claude-code/campus-plug/campusplug-feed-cloud
echo "=== So-Shal: connect Facebook + Instagram ==="
echo "You will paste 2 things (both stay hidden as you paste - that is normal):"
echo "  1. App secret  -> Meta app page: click Show next to App secret, copy"
echo "  2. Token       -> Graph API Explorer tab: Generate Access Token, tick So-Shal + @soshalapp, then the copy icon"
echo "Paste with Ctrl+Shift+V, then Enter."
echo
python3 soshal/connect.py facebook
echo; read -p "Done. Press Enter to close." _

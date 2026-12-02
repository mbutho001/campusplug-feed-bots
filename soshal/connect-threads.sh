#!/bin/bash
cd ~/claude-code/campus-plug/campusplug-feed-cloud
echo "=== So-Shal: connect Threads (@soshalapp) ==="
echo "Before you start: accept the tester invite in the Threads app as @soshalapp"
echo "  (Settings -> Account -> Website permissions -> Invites -> Accept)."
echo
echo "The Threads App ID is filled in. You paste 2 things (hidden as you paste - that is normal):"
echo "  1. Threads App secret: Meta app tab -> Use cases -> Threads API -> Settings -> Show next to Threads app secret"
echo "  2. Token: same Settings page, scroll to 'User Token Generator' -> Generate Access Token next to soshalapp"
echo "Paste with Ctrl+Shift+V, then Enter. It saves only if the token belongs to @soshalapp."
echo
python3 soshal/connect.py threads
echo; read -p "Done. Press Enter to close." _

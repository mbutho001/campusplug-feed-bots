#!/bin/bash
cd ~/claude-code/campus-plug/campusplug-feed-cloud
echo "=== So-Shal: connect TikTok (@soshalapp) ==="
echo "1. Client key + secret: TikTok developer tab -> Sandbox 'Campus Plug sandbox' -> Credentials (Show), copy each"
echo "2. A TikTok sign-in opens: it MUST be @soshalapp (not campusplug_sa). Tap Authorize."
echo "3. Copy the full address you land on (https://campusplug.club/?code=...) and paste it here."
echo "Paste with Ctrl+Shift+V, then Enter. Hidden fields show nothing - that is normal."
echo
python3 soshal/connect.py tiktok
echo; read -p "Done. Press Enter to close." _

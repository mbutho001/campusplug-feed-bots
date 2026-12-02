#!/bin/bash
cd ~/claude-code/campus-plug/campusplug-feed-cloud
echo "=== So-Shal: connect YouTube (So-Shal channel, soshal.qconnec@gmail.com) ==="
echo "The client ID is filled in. You paste 1 thing: the client SECRET (hidden as you paste - normal)."
echo "  Google no longer shows old secrets. In the Chrome tab 'Client ID for Desktop' click 'Add secret',"
echo "  copy the NEW secret it shows (shown once), paste it here. The old secret stays on, so Campus Plug keeps working."
echo
echo "Then a Google sign-in opens:"
echo "  - sign in as soshal.qconnec@gmail.com and pick the So-Shal channel"
echo "  - 'Google hasn't verified this app' -> Advanced -> Go to Campus Plug Publisher (expected, it is our own app)"
echo "  - tick EVERY box, Continue"
echo "It saves only if the login reaches the So-Shal channel (UC6zp87fy2gylNw3iF7e-20w)."
echo
python3 soshal/connect.py youtube
echo; read -p "Done. Press Enter to close." _

#!/bin/sh
# Double-click in Finder to start the studio and open it in your browser. Closing the Terminal window stops it.
cd "$(dirname "$0")" && exec python3 studio app

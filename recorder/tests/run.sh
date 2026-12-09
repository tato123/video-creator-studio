#!/bin/sh
# Builds a recorder from a scratch project and drives it in headless Chromium with a simulated camera and mic.
set -e
cd "$(dirname "$0")/../.."
T=$(mktemp -d)
STUDIO_REGISTRY=$T/projects.json ./studio new "$T/demo" --title "Demo video"
STUDIO_REGISTRY=$T/projects.json ./studio -p "$T/demo" recorder --data "$T/demo.json"
node recorder/tests/recorder.test.js "$T/demo/recorder.html" "$T/demo.json"

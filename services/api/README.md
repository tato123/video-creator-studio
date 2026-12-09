# @studio/api

The local API every interface talks to: `studiolib/server.py`, started by `./studio app`. It reads and writes project
folders, saves takes, and runs the studio's tools as jobs. The endpoint list is at the top of `server.py`.

This package only gives the API its place in the workspace (`npm run dev` starts it beside the interfaces, `npm test`
runs the Python tests). The code stays in `studiolib/` because the `studio` command line imports it too.

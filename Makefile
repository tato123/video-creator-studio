# Common tasks. Everything else goes through ./studio (see "./studio help").
PY ?= python3
T := $(shell mktemp -d 2>/dev/null || echo /tmp/studio-test)

.PHONY: setup models test test-py test-recorder

setup:            ## install what the tools need (Python packages, Node packages, the browser Playwright drives)
	$(PY) -m pip install -r requirements.txt
	npm install
	npx playwright install chromium

models:           ## download the person-matting model used by background/matte.py (107 MB)
	mkdir -p models
	curl -L -o models/rvm_resnet50_fp32.onnx https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_resnet50_fp32.onnx
	echo "25db300fcb6ee27f941a1b52c97856e8d1f13c7f35817f81a612f89af0e8a85c  models/rvm_resnet50_fp32.onnx" | shasum -a 256 -c -

test: test-py test-recorder

test-py:          ## projects, script parsing, delivery marks, syllables (standard library only)
	$(PY) -m unittest discover -s tests -v

test-recorder:    ## builds a recorder from a scratch project and drives it in headless Chromium with a simulated camera and mic
	STUDIO_REGISTRY=$(T)/projects.json ./studio new $(T)/demo --title "Demo video"
	STUDIO_REGISTRY=$(T)/projects.json ./studio -p $(T)/demo recorder --data $(T)/demo.json
	node recorder/tests/recorder.test.js $(T)/demo/recorder.html $(T)/demo.json

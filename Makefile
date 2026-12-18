DOMAIN := stack_releases
SRC := custom_components/$(DOMAIN)/
MANIFEST := $(SRC)manifest.json
BUMP := scripts/bump_manifest.py
RELEASE ?= patch

VERSION := $(shell python3 -c "import json; print(json.load(open('$(MANIFEST)'))['version'])")

.PHONY: help version release publish

help:
	@echo "make release [RELEASE=patch]  bump + commit + tag"
	@echo "make publish                  push main + tag"

release:
	@test -z "$$(git status --porcelain --untracked-files=no)" || (echo "Commit or stash first."; exit 1)
	@python3 $(BUMP) "$(MANIFEST)" $(RELEASE)
	@ver=$$(python3 -c "import json; print(json.load(open('$(MANIFEST)'))['version'])"); \
	git add "$(MANIFEST)"; \
	git commit -m "chore: release $$ver"; \
	git tag -a "$$ver" -m "Wersje oprogramowania $$ver"

publish:
	@ver=$$(python3 -c "import json; print(json.load(open('$(MANIFEST)'))['version'])"); \
	git push origin main && git push origin "$$ver"
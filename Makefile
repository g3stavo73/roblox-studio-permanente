.PHONY: test lint check docker

test:
	python3 -m pytest

lint:
	ruff check .
	shellcheck install.sh studio_web.sh docker-entrypoint.sh

check: lint test

docker:
	docker build -t studio-permanente .

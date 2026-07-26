PYTHON ?= python
.PHONY: install test smoke clean
install:
	$(PYTHON) -m pip install -e .
test:
	$(PYTHON) -m unittest discover -s tests -v
smoke:
	$(PYTHON) scripts/smoke_test.py
clean:
	rm -rf build dist *.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

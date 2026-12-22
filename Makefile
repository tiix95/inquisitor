PACKAGE := inquisitor
VERSION := $(shell sed -n 's/^__version__ = "\(.*\)"/\1/p' inquisitor/__init__.py)
PYTHON  := python3
VENV    := .venv
DESTDIR ?=
PREFIX  ?= /usr
PYDIR   := $(DESTDIR)$(PREFIX)/lib/python3/dist-packages
LIBEXEC := $(DESTDIR)$(PREFIX)/libexec/$(PACKAGE)
UNITDIR := $(DESTDIR)/lib/systemd/system
SBINDIR := $(DESTDIR)$(PREFIX)/sbin
SHAREDIR := $(DESTDIR)$(PREFIX)/share/$(PACKAGE)
CONFDIR := $(DESTDIR)/etc/$(PACKAGE)
BUILDDIR := build

.PHONY: help version dev run lint test check deb install clean

help:
	@echo "$(PACKAGE) $(VERSION)"
	@echo ""
	@echo "  make dev      run the collectors locally, metrics in $(BUILDDIR)/metrics"
	@echo "  make run      print every metric on stdout without writing anything"
	@echo "  make check    run the collectors and validate the .prom output"
	@echo "  make lint     pylint and mypy inside a temporary venv"
	@echo "  make test     run the test suite inside a temporary venv"
	@echo "  make deb      build the Debian package"
	@echo "  make install  install into DESTDIR (used by debian/rules)"
	@echo "  make clean    remove build artefacts and the venv"

version:
	@echo $(VERSION)

$(VENV)/bin/activate:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --quiet --upgrade pip
	$(VENV)/bin/pip install --quiet pylint mypy pytest

# Local run against a throwaway textfile directory and a throwaway baseline,
# so a development run never touches the host's real metrics or baseline.
dev:
	mkdir -p $(BUILDDIR)/metrics $(BUILDDIR)/baseline
	printf '[main]\ntextfile_dir = $(CURDIR)/$(BUILDDIR)/metrics\nbaseline_dir = $(CURDIR)/$(BUILDDIR)/baseline\n' > $(BUILDDIR)/inquisitor.conf
	$(PYTHON) -m $(PACKAGE) --verbose --config $(BUILDDIR)/inquisitor.conf run --tier all
	@echo "--- written:"
	@ls -l $(BUILDDIR)/metrics

run:
	$(PYTHON) -m $(PACKAGE) show

# Validates what the agent actually wrote: no duplicate series, no metric
# without a TYPE, nothing missing the inquisitor_ prefix. node_exporter
# rejects a whole scrape over any of those.
check: dev
	$(PYTHON) -I scripts/check-prom $(BUILDDIR)/metrics

lint: $(VENV)/bin/activate
	$(VENV)/bin/pylint $(PACKAGE)
	$(VENV)/bin/mypy --strict $(PACKAGE)

test: $(VENV)/bin/activate
	@if [ -d tests ]; then $(VENV)/bin/pytest -q; \
	else echo "no tests/ directory yet, nothing to run"; fi

# dpkg-buildpackage drops its artefacts in the parent directory, which is not
# necessarily writable. The source is therefore copied into build/deb and
# built there, and only the .deb is brought back into dist/.
deb:
	rm -rf $(BUILDDIR)/deb
	mkdir -p $(BUILDDIR)/deb/$(PACKAGE)-$(VERSION) dist
	tar --exclude=./$(BUILDDIR) --exclude=./dist --exclude=./$(VENV) \
	    --exclude=./.git --exclude=./.mypy_cache --exclude=./.pytest_cache \
	    -cf - . | tar -xf - -C $(BUILDDIR)/deb/$(PACKAGE)-$(VERSION)
	cd $(BUILDDIR)/deb/$(PACKAGE)-$(VERSION) && dpkg-buildpackage -us -uc -b
	cp $(BUILDDIR)/deb/*.deb dist/
	@ls -l dist/*.deb

install:
	install -d $(PYDIR)/$(PACKAGE)/collectors
	install -m 0644 $(PACKAGE)/*.py $(PYDIR)/$(PACKAGE)/
	install -m 0644 $(PACKAGE)/collectors/*.py $(PYDIR)/$(PACKAGE)/collectors/
	install -d $(LIBEXEC)
	install -m 0755 libexec/inquisitor-run $(LIBEXEC)/inquisitor-run
	install -d $(SBINDIR)
	install -m 0755 bin/inquisitor $(SBINDIR)/inquisitor
	install -d $(UNITDIR)
	install -m 0644 systemd/inquisitor@.service $(UNITDIR)/
	install -m 0644 systemd/inquisitor-fast.timer $(UNITDIR)/
	install -m 0644 systemd/inquisitor-slow.timer $(UNITDIR)/
	install -m 0644 systemd/inquisitor-daily.timer $(UNITDIR)/
	install -d $(CONFDIR)/conf.d
	install -m 0640 etc/inquisitor.conf $(CONFDIR)/inquisitor.conf
	install -d $(SHAREDIR)
	install -m 0755 scripts/inquisitor-migrate $(SHAREDIR)/inquisitor-migrate
	install -d $(SHAREDIR)/alerts
	install -m 0644 alerts/inquisitor.rules.yml $(SHAREDIR)/alerts/inquisitor.rules.yml

clean:
	rm -rf $(BUILDDIR) $(VENV) debian/$(PACKAGE) debian/.debhelper debian/files
	rm -rf debian/debhelper-build-stamp debian/*.substvars debian/*.debhelper.log
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	find . -name '*.pyc' -delete

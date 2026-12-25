DIRS = \
	$(shell which cygpath > /dev/null 2>&1 && cygpath "${APPDATA}\\keyhac") \
	$(shell command -v wslpath >/dev/null && command -v wslvar >/dev/null && appdata=$$(wslvar APPDATA) && wslpath "$$appdata\\keyhac") \
	$(shell which cygpath > /dev/null 2>&1 && cygpath "\\app\\keyhac") \
	/mnt/c/app/keyhac
EXISTING_DIRS = $(foreach dir,$(DIRS),$(shell [ -d $(dir) ] && echo $(dir)))
DIR = $(word 1, $(EXISTING_DIRS))

# Keyhac 2 は Windows ユーザーのホームを使用する。
WINDOWS_HOME ?= $(shell if command -v cygpath >/dev/null && test -n "$$USERPROFILE"; then cygpath "$$USERPROFILE"; elif command -v wslpath >/dev/null && command -v wslvar >/dev/null; then profile=$$(wslvar USERPROFILE) && test -n "$$profile" && wslpath "$$profile"; fi)
DIR2 ?= $(if $(WINDOWS_HOME),$(WINDOWS_HOME)/.keyhac)

.PHONY: all install install-config uninstall uninstall-config install-config-legacy uninstall-config-legacy
all:

install: install-config

install-config: config.py
	$(if $(DIR2),,$(error Windows home not found. Set DIR2 to the Keyhac 2 config directory))
	mkdir -p "$(DIR2)"
	cp -a "$<" "$(DIR2)/config.py"

uninstall: uninstall-config

uninstall-config:
	$(if $(DIR2),,$(error Windows home not found. Set DIR2 to the Keyhac 2 config directory))
	rm -f "$(DIR2)/config.py"

install-config-legacy: legacy/config.py
	$(if $(DIR),,$(error The Keyhac 1 installation directory is not found))
	cp -a "$<" "$(DIR)/config.py"

uninstall-config-legacy:
	$(if $(DIR),,$(error The Keyhac 1 installation directory is not found))
	rm -f "$(DIR)/config.py"

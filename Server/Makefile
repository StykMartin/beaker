# License: GPL v2 or later
# Copyright Red Hat Inc. 2008

.PHONY: check
check:
	env BEAKER_CONFIG_FILE=bkr/server/tests/unit-test.cfg \
	    PYTHONPATH=../Server:../Common$${PYTHONPATH:+:$$PYTHONPATH} python3 -m pytest --pyargs -v bkr.server.tests

assets/favicon.ico: assets/favicon-16.png assets/favicon-32.png assets/favicon-64.png
	icotool -c -o $@ $^

assets/favicon-%.png: assets/favicon.svg
	inkscape -z -e $@ -w $* -h $* $<
	optipng $@

CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra
PREFIX ?= /usr/local
TOOLS = cat ls cp mv rm mkdir echo pwd touch head tail wc grep sed awk find sort uniq cut tr

pawnu: src/pawnu.c
	$(CC) $(CFLAGS) -o pawnu src/pawnu.c

test: pawnu
	./tests/run.sh

install: pawnu
	mkdir -p $(DESTDIR)$(PREFIX)/bin
	cp pawnu $(DESTDIR)$(PREFIX)/bin/pawnu
	for t in $(TOOLS); do ln -sf pawnu $(DESTDIR)$(PREFIX)/bin/$$t; done

clean:
	rm -f pawnu

.PHONY: test install clean

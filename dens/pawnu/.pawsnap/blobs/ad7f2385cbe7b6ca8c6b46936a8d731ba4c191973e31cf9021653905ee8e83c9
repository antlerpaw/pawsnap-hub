CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra
PREFIX ?= /usr/local
TOOLS = cat ls cp mv rm mkdir echo pwd touch head tail wc grep sed awk find sort uniq cut tr basename dirname realpath readlink ln chmod chown stat file du df free uname hostname whoami id env printenv date sleep seq yes true false test [ printf tee xargs diff cmp comm join paste expand unexpand fold fmt nl od hexdump md5sum sha256sum base64 tar gzip gunzip ps kill jobs nice nohup timeout watch clear reset tput stty tty groups users logname arch nproc uptime

pawnu: src/pawnu.c
	$(CC) $(CFLAGS) -o pawnu src/pawnu.c -lz

test: pawnu
	./tests/run.sh

install: pawnu
	mkdir -p $(DESTDIR)$(PREFIX)/bin
	cp pawnu $(DESTDIR)$(PREFIX)/bin/pawnu
	for t in $(TOOLS); do ln -sf pawnu $(DESTDIR)$(PREFIX)/bin/$$t; done

clean:
	rm -f pawnu

.PHONY: test install clean

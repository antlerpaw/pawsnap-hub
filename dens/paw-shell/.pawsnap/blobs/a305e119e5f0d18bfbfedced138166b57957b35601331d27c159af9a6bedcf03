CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra

paw: src/paw.c src/pawlang_repl.c
	$(CC) $(CFLAGS) -o paw src/paw.c src/pawlang_repl.c

test: paw
	./tests/run.sh

clean:
	rm -f paw

.PHONY: test clean

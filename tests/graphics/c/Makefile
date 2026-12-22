CFLAGS ?= -O2 -Wall -Wextra -std=c17
LDLIBS += -lraylib -lm
build/orbit: src/main.c src/model.c src/graphics.c src/model.h src/graphics.h assets/limit.txt assets/planet.png assets/orbit.fs
	mkdir -p build
	$(CC) $(CPPFLAGS) $(CFLAGS) src/*.c $(LDFLAGS) $(LDLIBS) -o $@
	cp -R assets build/

.PHONY: test
test:
	mkdir -p build
	$(CC) $(CFLAGS) -Isrc tests/model.c src/model.c -lm -o build/model-test
	./build/model-test

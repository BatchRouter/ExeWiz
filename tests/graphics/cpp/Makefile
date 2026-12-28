CXXFLAGS ?= -O2 -Wall -Wextra -std=c++17
LDLIBS += -lraylib
build/orbit: src/main.cpp src/model.cpp src/graphics.cpp src/model.hpp src/graphics.hpp assets/limit.txt assets/planet.png assets/orbit.fs assets/orbit.vs
	mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) src/*.cpp $(LDFLAGS) $(LDLIBS) -o $@
	cp -R assets build/

.PHONY: test
test:
	mkdir -p build
	$(CXX) $(CXXFLAGS) -Isrc tests/model.cpp src/model.cpp -o build/model-test
	./build/model-test

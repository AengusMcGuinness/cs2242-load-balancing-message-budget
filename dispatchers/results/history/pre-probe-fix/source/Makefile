CXX ?= c++
CXXFLAGS ?= -std=c++20 -O3 -Wall -Wextra -Wpedantic -pthread -Iinclude
TSAN_FLAGS ?= -std=c++20 -O1 -g -fsanitize=thread -Wall -Wextra -Wpedantic -pthread -Iinclude

BIN_DIR := build
BENCH_BIN := $(BIN_DIR)/rpc_dispatch_bench
TEST_BIN := $(BIN_DIR)/test_dispatcher
TSAN_TEST_BIN := $(BIN_DIR)/test_dispatcher_tsan

.PHONY: all test tsan clean bench

all: $(BENCH_BIN) $(TEST_BIN)

$(BIN_DIR):
	mkdir -p $(BIN_DIR)

$(BENCH_BIN): src/rpc_dispatch_bench.cpp include/*.hpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) src/rpc_dispatch_bench.cpp -o $@

$(TEST_BIN): tests/test_dispatcher.cpp include/*.hpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) tests/test_dispatcher.cpp -o $@

$(TSAN_TEST_BIN): tests/test_dispatcher.cpp include/*.hpp | $(BIN_DIR)
	$(CXX) $(TSAN_FLAGS) tests/test_dispatcher.cpp -o $@

test: $(TEST_BIN)
	./$(TEST_BIN)

tsan: $(TSAN_TEST_BIN)
	./$(TSAN_TEST_BIN)

bench: $(BENCH_BIN)
	python3 scripts/run_benchmarks.py --binary ./$(BENCH_BIN)

clean:
	rm -rf $(BIN_DIR)

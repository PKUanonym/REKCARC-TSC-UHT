CXX ?= clang++
CXXFLAGS ?= -O2 -std=c++17 -Wall -Wextra -pedantic
STEP4_CXXFLAGS ?= -O0 -std=c++17 -Wall -Wextra -pedantic

BIN_DIR := bin
TARGETS := $(BIN_DIR)/step1_cache_size \
           $(BIN_DIR)/step2_cache_line \
           $(BIN_DIR)/step3_associativity \
           $(BIN_DIR)/step4_matrix \
           $(BIN_DIR)/step4_matrix_template \
           $(BIN_DIR)/optional_policy

.PHONY: all clean run-sample

all: $(TARGETS)

$(BIN_DIR):
	mkdir -p $(BIN_DIR)

$(BIN_DIR)/%: src/%.cpp src/common.hpp | $(BIN_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@

$(BIN_DIR)/step4_matrix: src/step4_matrix.cpp src/common.hpp | $(BIN_DIR)
	$(CXX) $(STEP4_CXXFLAGS) $< -o $@

$(BIN_DIR)/step4_matrix_template: src/step4_matrix_template.cpp | $(BIN_DIR)
	$(CXX) $(STEP4_CXXFLAGS) $< -o $@

run-sample: all
	mkdir -p results
	$(BIN_DIR)/step1_cache_size --max 8M --accesses 8M > results/step1_cache_size.csv
	$(BIN_DIR)/step2_cache_line --size 8M --accesses 8M > results/step2_cache_line.csv
	$(BIN_DIR)/step3_associativity --cache 64K --line 128 --max-ways 16 --accesses 8M > results/step3_associativity.csv
	$(BIN_DIR)/step4_matrix --n 256 --block 32 --repeats 2 > results/step4_matrix.csv
	$(BIN_DIR)/optional_policy --cache 64K --line 128 --ways 8 --accesses 8M > results/optional_policy.csv

clean:
	rm -rf $(BIN_DIR)

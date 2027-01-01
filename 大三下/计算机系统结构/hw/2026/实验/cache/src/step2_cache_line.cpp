#include "common.hpp"

int main(int argc, char** argv) {
    std::size_t array_size = 16 * 1024 * 1024;
    std::size_t min_stride = 4;
    std::size_t max_stride = 4096;
    std::size_t min_accesses = 64 * 1024 * 1024;
    int repeats = 5;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--size") == 0 && i + 1 < argc) {
            array_size = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--min-stride") == 0 && i + 1 < argc) {
            min_stride = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--max-stride") == 0 && i + 1 < argc) {
            max_stride = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--accesses") == 0 && i + 1 < argc) {
            min_accesses = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--repeats") == 0 && i + 1 < argc) {
            repeats = std::atoi(argv[++i]);
        } else {
            std::cerr << "usage: " << argv[0]
                      << " [--size 16M] [--min-stride 4] [--max-stride 4096] [--accesses 64M] [--repeats 5]\n";
            return 2;
        }
    }

    std::vector<std::uint8_t> data(array_size, 1);
    std::cout << "array_bytes,stride_bytes,accesses,ns_per_access,sum\n";
    for (std::size_t stride = min_stride; stride <= max_stride; stride *= 2) {
        const std::size_t touched = (array_size + stride - 1) / stride;
        const std::size_t rounds = std::max<std::size_t>(1, min_accesses / touched);
        const std::size_t accesses = rounds * touched;

        std::uint64_t sum = 0;
        auto run = [&]() {
            std::uint64_t local = 0;
            for (std::size_t r = 0; r < rounds; ++r) {
                for (std::size_t i = 0; i < array_size; i += stride) {
                    local += data[i];
                }
            }
            sink_value = local;
            sum = local;
        };

        const double ns = time_ns_per_op(run, accesses, repeats);
        std::cout << array_size << ',' << stride << ',' << accesses << ','
                  << std::fixed << std::setprecision(3) << ns << ',' << sum << '\n';
    }
    return 0;
}

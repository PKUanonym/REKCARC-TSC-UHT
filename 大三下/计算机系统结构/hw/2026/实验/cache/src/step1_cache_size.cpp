#include "common.hpp"

int main(int argc, char** argv) {
    std::size_t min_size = 1 * 1024;
    std::size_t max_size = 64 * 1024 * 1024;
    std::size_t stride = 64;
    std::size_t min_accesses = 64 * 1024 * 1024;
    int repeats = 5;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--min") == 0 && i + 1 < argc) {
            min_size = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--max") == 0 && i + 1 < argc) {
            max_size = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--stride") == 0 && i + 1 < argc) {
            stride = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--accesses") == 0 && i + 1 < argc) {
            min_accesses = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--repeats") == 0 && i + 1 < argc) {
            repeats = std::atoi(argv[++i]);
        } else {
            std::cerr << "usage: " << argv[0]
                      << " [--min 1K] [--max 64M] [--stride 64] [--accesses 64M] [--repeats 5]\n";
            return 2;
        }
    }

    std::cout << "working_set_bytes,stride_bytes,accesses,ns_per_access\n";
    for (std::size_t bytes = min_size; bytes <= max_size; bytes *= 2) {
        const std::size_t count = bytes / sizeof(std::size_t);
        const std::size_t stride_elems = std::max<std::size_t>(1, stride / sizeof(std::size_t));
        std::vector<std::size_t> next(count, 0);
        auto order = pointer_chase_order(count, stride_elems);
        build_cycle(next, order);

        const std::size_t accesses = std::max(min_accesses, order.size() * 16);
        auto run = [&]() {
            std::size_t p = sink_index % count;
            for (std::size_t i = 0; i < accesses; ++i) {
                p = next[p];
            }
            sink_index = p;
        };

        const double ns = time_ns_per_op(run, accesses, repeats);
        std::cout << bytes << ',' << stride << ',' << accesses << ',' << std::fixed
                  << std::setprecision(3) << ns << '\n';
    }
    return 0;
}

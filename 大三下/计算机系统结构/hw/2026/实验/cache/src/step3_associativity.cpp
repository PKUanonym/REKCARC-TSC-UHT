#include "common.hpp"

int main(int argc, char** argv) {
    std::size_t cache_size = 64 * 1024;
    std::size_t line_size = 128;
    int max_ways = 32;
    std::size_t accesses = 32 * 1024 * 1024;
    int repeats = 5;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--cache") == 0 && i + 1 < argc) {
            cache_size = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--line") == 0 && i + 1 < argc) {
            line_size = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--max-ways") == 0 && i + 1 < argc) {
            max_ways = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--accesses") == 0 && i + 1 < argc) {
            accesses = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--repeats") == 0 && i + 1 < argc) {
            repeats = std::atoi(argv[++i]);
        } else {
            std::cerr << "usage: " << argv[0]
                      << " [--cache 64K] [--line 128] [--max-ways 32] [--accesses 32M] [--repeats 5]\n";
            return 2;
        }
    }

    if (line_size == 0 || cache_size < line_size || cache_size % line_size != 0) {
        std::cerr << "cache size must be a positive multiple of line size\n";
        return 2;
    }

    std::cout << "candidate_lines,span_bytes,accesses,ns_per_access\n";
    for (int lines = 1; lines <= max_ways; ++lines) {
        const std::size_t span = cache_size * static_cast<std::size_t>(lines);
        std::vector<std::size_t> next((span + sizeof(std::size_t) - 1) / sizeof(std::size_t), 0);
        std::vector<std::size_t> order;
        order.reserve(lines);
        const std::size_t stride_elems = cache_size / sizeof(std::size_t);
        for (int i = 0; i < lines; ++i) {
            order.push_back(static_cast<std::size_t>(i) * stride_elems);
        }
        build_cycle(next, order);

        auto run = [&]() {
            std::size_t p = 0;
            for (std::size_t i = 0; i < accesses; ++i) {
                p = next[p];
            }
            sink_index = p;
        };

        const double ns = time_ns_per_op(run, accesses, repeats);
        std::cout << lines << ',' << span << ',' << accesses << ',' << std::fixed
                  << std::setprecision(3) << ns << '\n';
    }
    return 0;
}

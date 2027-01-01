#include "common.hpp"

static void run_replacement(std::size_t cache_size,
                            std::size_t line_size,
                            int ways,
                            std::size_t accesses,
                            int repeats) {
    const std::size_t stride = cache_size / sizeof(std::size_t);
    const int max_lines = ways + 4;
    std::cout << "test,lines_or_ratio,span_bytes,ns_per_access\n";
    for (int lines = std::max(1, ways - 2); lines <= max_lines; ++lines) {
        const std::size_t span = cache_size * static_cast<std::size_t>(lines);
        std::vector<std::size_t> next((span + sizeof(std::size_t) - 1) / sizeof(std::size_t), 0);
        std::vector<std::size_t> order;
        for (int i = 0; i < lines; ++i) {
            order.push_back(static_cast<std::size_t>(i) * stride);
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
        std::cout << "replacement-conflict," << lines << ',' << span << ','
                  << std::fixed << std::setprecision(3) << ns << '\n';
    }

    (void)line_size;
}

static double replacement_probe(std::uint8_t* data,
                                std::size_t cache_size,
                                int ways,
                                int target,
                                std::size_t rounds,
                                int repeats) {
    auto touch = [&](int line) {
        sink_value += data[static_cast<std::size_t>(line) * cache_size];
    };

    auto run = [&]() {
        for (std::size_t r = 0; r < rounds; ++r) {
            for (int line = 0; line < ways; ++line) {
                touch(line);
            }
            touch(0);
            touch(ways);
            touch(target);
        }
    };
    return time_ns_per_op(run, rounds, repeats);
}

static void run_lru_fifo_probe(std::size_t cache_size,
                               std::size_t line_size,
                               int ways,
                               std::size_t accesses,
                               int repeats) {
    std::vector<std::uint8_t> data(cache_size * static_cast<std::size_t>(ways + 2), 1);
    const std::size_t rounds = std::max<std::size_t>(1, accesses / static_cast<std::size_t>(ways + 3));

    const double target0 = replacement_probe(data.data(), cache_size, ways, 0, rounds, repeats);
    const double target1 = replacement_probe(data.data(), cache_size, ways, 1, rounds, repeats);

    std::cout << "lru_fifo_probe,target0_after_refresh," << (cache_size * static_cast<std::size_t>(ways + 1))
              << ',' << std::fixed << std::setprecision(3) << target0 << '\n';
    std::cout << "lru_fifo_probe,target1_after_refresh," << (cache_size * static_cast<std::size_t>(ways + 1))
              << ',' << std::fixed << std::setprecision(3) << target1 << '\n';
    std::cout << "# sequence: A0,A1,...,A{ways-1},A0,A{ways},target\n";
    std::cout << "# LRU expects target0 hit and target1 miss; FIFO expects target0 miss and target1 hit.\n";
    std::cout << "# line_size_hint," << line_size << ",ways_hint," << ways << '\n';
}

static void full_memory_barrier() {
#if defined(__aarch64__)
    asm volatile("dsb sy" ::: "memory");
#elif defined(__x86_64__) || defined(__i386__)
    asm volatile("mfence" ::: "memory");
#else
    compiler_barrier();
#endif
}

static void run_write_policy(std::size_t bytes, std::size_t accesses, int repeats) {
    std::vector<std::uint64_t> data(bytes / sizeof(std::uint64_t), 0);
    const std::size_t count = data.size();

    auto read_run = [&]() {
        std::uint64_t sum = 0;
        for (std::size_t i = 0; i < accesses; ++i) {
            sum += data[i % count];
        }
        sink_value = sum;
    };
    auto write_run = [&]() {
        for (std::size_t i = 0; i < accesses; ++i) {
            data[i % count] = static_cast<std::uint64_t>(i);
        }
        sink_value = data[(accesses - 1) % count];
    };
    auto read_write_run = [&]() {
        std::uint64_t sum = 0;
        for (std::size_t i = 0; i < accesses; ++i) {
            const std::size_t p = i % count;
            data[p] += 1;
            sum += data[p];
        }
        sink_value = sum;
    };

    const double r = time_ns_per_op(read_run, accesses, repeats);
    const double w = time_ns_per_op(write_run, accesses, repeats);
    const double rw = time_ns_per_op(read_write_run, accesses, repeats);
    std::cout << "write-read,1," << bytes << ',' << std::fixed << std::setprecision(3) << r << '\n';
    std::cout << "write-only,1," << bytes << ',' << std::fixed << std::setprecision(3) << w << '\n';
    std::cout << "write-read-modify,1," << bytes << ',' << std::fixed << std::setprecision(3) << rw << '\n';

    const std::size_t barrier_ops = std::min<std::size_t>(accesses / 1024, 1 * 1024 * 1024);
    const std::size_t line_words = std::max<std::size_t>(1, 128 / sizeof(std::uint64_t));
    std::vector<std::uint64_t> miss_data(16 * 1024 * 1024 / sizeof(std::uint64_t), 0);
    const std::size_t miss_lines = miss_data.size() / line_words;

    auto write_hit_barrier = [&]() {
        volatile std::uint64_t* p = data.data();
        for (std::size_t i = 0; i < barrier_ops; ++i) {
            *p = i;
            full_memory_barrier();
        }
        sink_value = *p;
    };

    auto write_miss_like_barrier = [&]() {
        for (std::size_t i = 0; i < barrier_ops; ++i) {
            const std::size_t line = (i * 1315423911ull) % miss_lines;
            volatile std::uint64_t* p = miss_data.data() + line * line_words;
            *p = i;
            full_memory_barrier();
        }
        sink_value = miss_data[(barrier_ops % miss_lines) * line_words];
    };

    const double wh = time_ns_per_op(write_hit_barrier, barrier_ops, repeats);
    const double wm = time_ns_per_op(write_miss_like_barrier, barrier_ops, repeats);
    std::cout << "write-hit-barrier,1," << bytes << ',' << std::fixed << std::setprecision(3) << wh << '\n';
    std::cout << "write-miss-like-barrier,1," << miss_data.size() * sizeof(std::uint64_t) << ','
              << std::fixed << std::setprecision(3) << wm << '\n';
}

int main(int argc, char** argv) {
    std::size_t cache_size = 64 * 1024;
    std::size_t line_size = 128;
    int ways = 8;
    std::size_t accesses = 32 * 1024 * 1024;
    int repeats = 5;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--cache") == 0 && i + 1 < argc) {
            cache_size = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--line") == 0 && i + 1 < argc) {
            line_size = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--ways") == 0 && i + 1 < argc) {
            ways = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--accesses") == 0 && i + 1 < argc) {
            accesses = parse_size(argv[++i]);
        } else if (std::strcmp(argv[i], "--repeats") == 0 && i + 1 < argc) {
            repeats = std::atoi(argv[++i]);
        } else {
            std::cerr << "usage: " << argv[0]
                      << " [--cache 64K] [--line 128] [--ways 8] [--accesses 32M] [--repeats 5]\n";
            return 2;
        }
    }

    run_replacement(cache_size, line_size, ways, accesses, repeats);
    run_lru_fifo_probe(cache_size, line_size, ways, accesses, repeats);
    run_write_policy(cache_size / 2, accesses, repeats);
    return 0;
}

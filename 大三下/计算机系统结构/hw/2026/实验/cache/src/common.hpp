#pragma once

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

using Clock = std::chrono::steady_clock;

inline void compiler_barrier() {
#if defined(__GNUC__) || defined(__clang__)
    asm volatile("" ::: "memory");
#endif
}

template <class Fn>
double time_ns_per_op(Fn&& fn, std::size_t ops, int repeats = 5) {
    double best = 1e300;
    for (int r = 0; r < repeats; ++r) {
        compiler_barrier();
        auto begin = Clock::now();
        fn();
        compiler_barrier();
        auto end = Clock::now();
        const auto ns = std::chrono::duration<double, std::nano>(end - begin).count();
        best = std::min(best, ns / static_cast<double>(ops));
    }
    return best;
}

inline std::size_t parse_size(const char* text) {
    char* end = nullptr;
    double value = std::strtod(text, &end);
    if (end == text || value < 0) {
        throw std::invalid_argument(std::string("bad size: ") + text);
    }
    while (*end == ' ') {
        ++end;
    }
    std::size_t scale = 1;
    if (*end != '\0') {
        if ((end[0] == 'k' || end[0] == 'K') && end[1] == '\0') {
            scale = 1024ull;
        } else if ((end[0] == 'm' || end[0] == 'M') && end[1] == '\0') {
            scale = 1024ull * 1024ull;
        } else if ((end[0] == 'g' || end[0] == 'G') && end[1] == '\0') {
            scale = 1024ull * 1024ull * 1024ull;
        } else {
            throw std::invalid_argument(std::string("bad size suffix: ") + text);
        }
    }
    return static_cast<std::size_t>(value * static_cast<double>(scale));
}

inline std::vector<std::size_t> pointer_chase_order(std::size_t count, std::size_t stride_elems) {
    if (count == 0) {
        return {};
    }
    std::vector<std::size_t> order;
    order.reserve((count + stride_elems - 1) / stride_elems);
    for (std::size_t i = 0; i < count; i += stride_elems) {
        order.push_back(i);
    }
    return order;
}

inline void build_cycle(std::vector<std::size_t>& next, const std::vector<std::size_t>& order) {
    if (order.empty()) {
        return;
    }
    for (std::size_t i = 0; i < order.size(); ++i) {
        next[order[i]] = order[(i + 1) % order.size()];
    }
}

inline volatile std::size_t sink_index = 0;
inline volatile std::uint64_t sink_value = 0;

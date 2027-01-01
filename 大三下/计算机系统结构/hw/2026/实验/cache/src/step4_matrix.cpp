#include "common.hpp"

static void init_matrix(double* a, int n, double seed) {
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < n; ++j) {
            a[static_cast<std::size_t>(i) * n + j] = seed + ((i * 131 + j * 17) % 97) / 97.0;
        }
    }
}

static void matmul_plain(const double* a,
                         const double* b,
                         double* c,
                         int n) {
    std::memset(c, 0, sizeof(double) * static_cast<std::size_t>(n) * n);
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < n; ++j) {
            double sum = 0.0;
            for (int k = 0; k < n; ++k) {
                sum += a[static_cast<std::size_t>(i) * n + k] * b[static_cast<std::size_t>(k) * n + j];
            }
            c[static_cast<std::size_t>(i) * n + j] = sum;
        }
    }
}

static void matmul_optimized(const double* a,
                             const double* b,
                             double* c,
                             int n,
                             int block) {
    std::memset(c, 0, sizeof(double) * static_cast<std::size_t>(n) * n);

    std::vector<double> bt(static_cast<std::size_t>(n) * n);
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < n; ++j) {
            bt[static_cast<std::size_t>(j) * n + i] = b[static_cast<std::size_t>(i) * n + j];
        }
    }

    for (int ii = 0; ii < n; ii += block) {
        for (int jj = 0; jj < n; jj += block) {
            for (int kk = 0; kk < n; kk += block) {
                const int imax = std::min(ii + block, n);
                const int jmax = std::min(jj + block, n);
                const int kmax = std::min(kk + block, n);
                for (int i = ii; i < imax; ++i) {
                    const double* arow = a + static_cast<std::size_t>(i) * n;
                    double* crow = c + static_cast<std::size_t>(i) * n;
                    for (int j = jj; j < jmax; ++j) {
                        const double* btrow = bt.data() + static_cast<std::size_t>(j) * n;
                        double sum = crow[j];
                        int k = kk;
                        for (; k + 3 < kmax; k += 4) {
                            sum += arow[k] * btrow[k]
                                + arow[k + 1] * btrow[k + 1]
                                + arow[k + 2] * btrow[k + 2]
                                + arow[k + 3] * btrow[k + 3];
                        }
                        for (; k < kmax; ++k) {
                            sum += arow[k] * btrow[k];
                        }
                        crow[j] = sum;
                    }
                }
            }
        }
    }
}

static double checksum(const double* c, int n) {
    double s = 0.0;
    for (std::size_t i = 0; i < static_cast<std::size_t>(n) * n; ++i) {
        s += c[i];
    }
    return s;
}

int main(int argc, char** argv) {
    int n = 512;
    int block = 32;
    int repeats = 3;
    bool plain = true;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--n") == 0 && i + 1 < argc) {
            n = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--block") == 0 && i + 1 < argc) {
            block = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--repeats") == 0 && i + 1 < argc) {
            repeats = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--optimized-only") == 0) {
            plain = false;
        } else {
            std::cerr << "usage: " << argv[0] << " [--n 512] [--block 32] [--repeats 3] [--optimized-only]\n";
            return 2;
        }
    }

    std::vector<double> a_buf(static_cast<std::size_t>(n) * n);
    std::vector<double> b_buf(static_cast<std::size_t>(n) * n);
    std::vector<double> c_buf(static_cast<std::size_t>(n) * n);
    double* a = a_buf.data();
    double* b = b_buf.data();
    double* c = c_buf.data();
    init_matrix(a, n, 1.0);
    init_matrix(b, n, 2.0);

    std::cout << "method,n,block,seconds,gflops,checksum\n";
    const double flops = 2.0 * n * n * n;

    if (plain) {
        double best = 1e300;
        double sum = 0.0;
        for (int r = 0; r < repeats; ++r) {
            auto begin = Clock::now();
            matmul_plain(a, b, c, n);
            auto end = Clock::now();
            best = std::min(best, std::chrono::duration<double>(end - begin).count());
            sum = checksum(c, n);
        }
        std::cout << "plain," << n << ',' << block << ',' << std::fixed << std::setprecision(6)
                  << best << ',' << std::setprecision(3) << flops / best / 1e9 << ','
                  << std::setprecision(6) << sum << '\n';
    }

    double best = 1e300;
    double sum = 0.0;
    for (int r = 0; r < repeats; ++r) {
        auto begin = Clock::now();
        matmul_optimized(a, b, c, n, block);
        auto end = Clock::now();
        best = std::min(best, std::chrono::duration<double>(end - begin).count());
        sum = checksum(c, n);
    }
    std::cout << "blocked-ikj," << n << ',' << block << ',' << std::fixed << std::setprecision(6)
              << best << ',' << std::setprecision(3) << flops / best / 1e9 << ','
              << std::setprecision(6) << sum << '\n';
    return 0;
}

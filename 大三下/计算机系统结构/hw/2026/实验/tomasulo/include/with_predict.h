#include "processor.h"

struct BTBEntry {
    unsigned pc = 0;
    unsigned target = 0;
    unsigned counter = 1;
    bool valid = false;
    bool isBranch = false;
};

class FrontendWithPredict : public Frontend {
    BTBEntry btb[1024];
    mutable bool cachedPredictionValid = false;
    mutable unsigned cachedPredictionPc = 0;
    mutable BranchPredictBundle cachedPrediction{};

    [[nodiscard]] BranchPredictBundle predict(unsigned pc) const;
    void resetPredictor();

protected:
    BranchPredictBundle bpuFrontendUpdate(unsigned int pc) override;

public:
    explicit FrontendWithPredict(const std::vector<unsigned> &inst);
    [[nodiscard]] unsigned calculateNextPC(unsigned pc) const override;
    void bpuBackendUpdate(const BpuUpdateData &x) override;

    void reset(const std::vector<unsigned> &inst, unsigned entry) override;
};

class ProcessorWithPredict : public ProcessorAbstract {
    RegisterFile regFile;
    FrontendWithPredict frontend;
    Backend backend;

public:
    ProcessorWithPredict(const std::vector<unsigned> &inst,
                         const std::vector<unsigned> &data,
                         unsigned entry,
                         unsigned memoryLatency);
    bool step() override;
    [[nodiscard]] unsigned readMem(unsigned addr) const;
    [[nodiscard]] unsigned readReg(unsigned addr) const;

    void loadProgram(const std::vector<unsigned> &inst,
                     const std::vector<unsigned> &data,
                     unsigned entry) override;

    void writeReg(unsigned addr, unsigned value) override;
    void writeMem(unsigned addr, unsigned value) override;
};

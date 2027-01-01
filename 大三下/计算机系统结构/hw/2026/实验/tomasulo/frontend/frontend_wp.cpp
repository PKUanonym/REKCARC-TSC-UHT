#include "processor.h"
#include "with_predict.h"

namespace {
constexpr unsigned BTB_SIZE = 1024u;
constexpr unsigned BTB_INDEX_MASK = BTB_SIZE - 1u;

unsigned getBTBIndex(unsigned pc) { return (pc >> 2u) & BTB_INDEX_MASK; }
}  // namespace

FrontendWithPredict::FrontendWithPredict(const std::vector<unsigned> &inst)
    : Frontend(inst) {
    resetPredictor();
}

BranchPredictBundle FrontendWithPredict::predict(unsigned pc) const {
    BranchPredictBundle result;
    const auto &entry = btb[getBTBIndex(pc)];
    if (entry.valid && entry.pc == pc &&
        (!entry.isBranch || entry.counter >= 2u)) {
        result.predictJump = true;
        result.predictTarget = entry.target;
    }
    return result;
}

void FrontendWithPredict::resetPredictor() {
    for (auto &entry : btb) {
        entry = BTBEntry{};
    }
    cachedPredictionValid = false;
}

/**
 * @brief 获取指令的分支预测结果，分支预测时需要
 *
 * @param pc 指令的pc
 * @return BranchPredictBundle 分支预测的结构
 */
BranchPredictBundle FrontendWithPredict::bpuFrontendUpdate(unsigned int pc) {
    if (cachedPredictionValid && cachedPredictionPc == pc) {
        cachedPredictionValid = false;
        return cachedPrediction;
    }
    return predict(pc);
}

/**
 * @brief 用于计算NextPC，分支预测时需要
 *
 * @param pc
 * @return unsigned
 */
unsigned FrontendWithPredict::calculateNextPC(unsigned pc) const {
    cachedPrediction = predict(pc);
    cachedPredictionPc = pc;
    cachedPredictionValid = true;
    return cachedPrediction.predictJump ? cachedPrediction.predictTarget
                                        : Frontend::calculateNextPC(pc);
}

/**
 * @brief 用于后端提交指令时更新分支预测器状态，分支预测时需要
 *
 * @param x
 */
void FrontendWithPredict::bpuBackendUpdate(const BpuUpdateData &x) {
    auto &entry = btb[getBTBIndex(x.pc)];
    if (!entry.valid || entry.pc != x.pc) {
        entry = BTBEntry{};
        entry.valid = true;
        entry.pc = x.pc;
    }

    entry.target = x.jumpTarget;
    entry.isBranch = x.isBranch;

    if (x.isBranch) {
        if (x.branchTaken) {
            if (entry.counter < 3u) entry.counter++;
        } else {
            if (entry.counter > 0u) entry.counter--;
        }
    } else {
        entry.counter = 3u;
    }
}

void FrontendWithPredict::reset(const std::vector<unsigned int> &inst,
                                unsigned int entry) {
    resetPredictor();
    Frontend::reset(inst, entry);
}

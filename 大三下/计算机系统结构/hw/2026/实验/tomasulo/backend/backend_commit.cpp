#include <stdexcept>

#include "logger.h"
#include "processor.h"

/**
 * @brief 处理前端流出的指令
 *
 * @param inst 前端将要流出的指令（在流出buffer里面）
 * @return true 后端接受该指令
 * @return false 后端拒绝该指令
 */
bool Backend::dispatchInstruction(const Instruction &inst) {
    if (!rob.canPush()) return false;

    ReservationStation<4> *targetRS = nullptr;
    FUType fuType = getFUType(inst);
    switch (fuType) {
    case FUType::ALU:
        targetRS = &rsALU;
        break;
    case FUType::BRU:
        targetRS = &rsBRU;
        break;
    case FUType::LSU:
        targetRS = &rsLSU;
        break;
    case FUType::MUL:
        targetRS = &rsMUL;
        break;
    case FUType::DIV:
        targetRS = &rsDIV;
        break;
    case FUType::NONE:
        break;
    }

    if (targetRS != nullptr && !targetRS->hasEmptySlot()) return false;

    unsigned robIdx = rob.push(inst, fuType == FUType::NONE);
    if (fuType == FUType::NONE) {
        ROBStatusWritePort status{};
        status.robIdx = robIdx;
        rob.writeState(status);
        return true;
    }

    targetRS->insertInstruction(inst, robIdx, regFile, rob);
    return true;
}

/**
 * @brief 后端完成指令提交
 *
 * @param entry 被提交的 ROBEntry
 * @param frontend 前端，用于调用前端接口
 * @return true 提交了 EXTRA::EXIT
 * @return false 其他情况
 */
bool Backend::commitInstruction(const ROBEntry &entry, Frontend &frontend) {
    bool executeExit = false;
    using namespace RV32I;

    std::stringstream ss;
    ss << entry.inst;

    Logger::Info("Committing instruction %s: ", ss.str().c_str());
    Logger::Info("ROB index: %u", rob.getPopPtr());
    Logger::Info("rd: %s, value = %u",
                 xreg_name[entry.inst.getRd()].c_str(),
                 entry.state.result);

    // Exceptions are handled here
    // You don't need to change this exception handling code.

    if (entry.state.exception) {
        Logger::Error(
            "Committing an instruction with exception, fault address = %08x",
            entry.state.result);
        Logger::Error("Committing instruction %s: ", ss.str().c_str());
        Logger::Error("ROB index: %u", rob.getPopPtr());
        throw std::runtime_error("Exception encountered");
    }

    unsigned robIdx = rob.getPopPtr();
    const auto &inst = entry.inst;
    bool isLoad = inst == LB || inst == LH || inst == LW || inst == LBU ||
                  inst == LHU;
    bool isStore = inst == SB || inst == SH || inst == SW;
    bool isBranch = inst == BEQ || inst == BNE || inst == BLT ||
                    inst == BGE || inst == BLTU || inst == BGEU;
    bool isJump = inst == JAL || inst == JALR;

    auto redirectIfNeeded = [&]() {
        if (!entry.state.mispredict) return;
        unsigned target =
            entry.state.actualTaken ? entry.state.jumpTarget : inst.pc + 4u;
        frontend.jump(target);
        flush();
    };

    auto updateBpuIfNeeded = [&]() {
        if (!isBranch && !isJump) return;

        BpuUpdateData update{};
        update.pc = inst.pc;
        update.isCall = false;
        update.isReturn = false;
        update.isBranch = isBranch;
        update.branchTaken = entry.state.actualTaken;
        update.jumpTarget = entry.state.jumpTarget;
        frontend.bpuBackendUpdate(update);
    };

    if (inst == EXTRA::EXIT) {
        executeExit = true;
        rob.pop();
        return executeExit;
    }

    if (isStore) {
        StoreBufferSlot storeSlot = storeBuffer.front();
        if (!storeSlot.valid || storeSlot.robIdx != robIdx) {
            Logger::Error("Store buffer front does not match ROB head.");
            throw std::runtime_error("Store buffer order mismatch.");
        }

        unsigned byteEnable = 0xFu;
        if (inst == SH) {
            byteEnable = (storeSlot.storeAddress & 0x2u) ? 0xCu : 0x3u;
        } else if (inst == SB) {
            byteEnable = 1u << (storeSlot.storeAddress & 0x3u);
        }

        unsigned alignedAddress = storeSlot.storeAddress & ~0x3u;
        if (!writeMemoryHierarchy(
                alignedAddress, storeSlot.storeData, byteEnable)) {
            return false;
        }

        storeBuffer.pop();
        rob.pop();
        redirectIfNeeded();
        return executeExit;
    }

    if (isLoad) {
        LoadBufferSlot loadSlot = loadBuffer.pop(robIdx);
        if (loadSlot.invalidate) {
            frontend.jump(inst.pc);
            flush();
            return false;
        }
    }

    updateBpuIfNeeded();
    regFile->write(inst.getRd(), entry.state.result, robIdx);
    rob.pop();
    redirectIfNeeded();
    return executeExit;
}

#pragma once
#include <algorithm>
#include <memory>
#include <sstream>
#include <stdexcept>

#include "instructions.h"
#include "issue_slot.h"
#include "logger.h"
#include "register_file.h"
#include "rob.h"

template <unsigned size>
class ReservationStation {
    IssueSlot buffer[size];

public:
    ReservationStation();
    [[nodiscard]] bool hasEmptySlot() const;
    void insertInstruction(const Instruction &inst,
                           unsigned robIdx,
                           RegisterFile *regFile,
                           const ReorderBuffer &reorderBuffer);
    void wakeup(const ROBStatusWritePort &x);
    [[nodiscard]] bool canIssue() const;
    IssueSlot issue();
    void flush();
};

template <unsigned size>
ReservationStation<size>::ReservationStation() {
    for (auto &slot : buffer) {
        slot.busy = false;
    }
}

template <unsigned size>
bool ReservationStation<size>::hasEmptySlot() const {
    return std::any_of(buffer, buffer + size, [](const IssueSlot &slot) {
        return !slot.busy;
    });
}

template <unsigned size>
void ReservationStation<size>::insertInstruction(
    const Instruction &inst,
    unsigned robIdx,
    RegisterFile *const regFile,
    const ReorderBuffer &reorderBuffer) {
    for (auto &slot : buffer) {
        if (slot.busy) continue;

        auto fillReadPort = [&](RegReadBundle &port, unsigned regIdx) {
            if (regFile->isBusy(regIdx)) {
                unsigned waitingRobIdx = regFile->getBusyIndex(regIdx);
                port.robIdx = waitingRobIdx;
                if (reorderBuffer.checkReady(waitingRobIdx)) {
                    port.waitForWakeup = false;
                    port.value = reorderBuffer.read(waitingRobIdx);
                } else {
                    port.waitForWakeup = true;
                    port.value = 0;
                }
            } else {
                port.waitForWakeup = false;
                port.robIdx = 0;
                port.value = regFile->read(regIdx);
            }
        };

        slot.inst = inst;
        slot.robIdx = robIdx;
        fillReadPort(slot.readPort1, inst.getRs1());
        fillReadPort(slot.readPort2, inst.getRs2());
        slot.busy = true;

        if (inst.getRd() != 0) {
            regFile->markBusy(inst.getRd(), robIdx);
        }
        return;
    }
    Logger::Error("ReservationStation::insertInstruction no empty slots!");
    throw std::runtime_error(
        "No empty slots when inserting instruction into reservation "
        "station.");
}

template <unsigned size>
void ReservationStation<size>::wakeup(const ROBStatusWritePort &x) {
    for (auto &slot : buffer) {
        if (!slot.busy) continue;

        if (slot.readPort1.waitForWakeup &&
            slot.readPort1.robIdx == x.robIdx) {
            slot.readPort1.waitForWakeup = false;
            slot.readPort1.value = x.result;
        }

        if (slot.readPort2.waitForWakeup &&
            slot.readPort2.robIdx == x.robIdx) {
            slot.readPort2.waitForWakeup = false;
            slot.readPort2.value = x.result;
        }
    }
}

template <unsigned size>
bool ReservationStation<size>::canIssue() const {
    using namespace RV32I;

    bool hasEarlierStore = false;
    for (const auto &slot : buffer) {
        if (!slot.busy) continue;

        bool ready =
            !slot.readPort1.waitForWakeup && !slot.readPort2.waitForWakeup;
        bool isStore = slot.inst == SB || slot.inst == SH || slot.inst == SW;
        if (ready && (!isStore || !hasEarlierStore)) return true;
        if (isStore) hasEarlierStore = true;
    }
    return false;
}

template <unsigned size>
IssueSlot ReservationStation<size>::issue() {
    using namespace RV32I;

    bool hasEarlierStore = false;
    for (unsigned i = 0; i < size; i++) {
        auto &slot = buffer[i];
        if (!slot.busy) continue;

        bool ready =
            !slot.readPort1.waitForWakeup && !slot.readPort2.waitForWakeup;
        bool isStore = slot.inst == SB || slot.inst == SH || slot.inst == SW;
        if (ready && (!isStore || !hasEarlierStore)) {
            IssueSlot ret = slot;
            for (unsigned j = i; j + 1 < size; j++) {
                buffer[j] = buffer[j + 1];
            }
            buffer[size - 1].busy = false;
            ret.busy = true;
            return ret;
        }

        if (isStore) hasEarlierStore = true;
    }

    Logger::Error("No available slots for issuing");
    throw std::runtime_error("No available slots for issuing");
}

template <unsigned size>
void ReservationStation<size>::flush() {
    for (auto &slot : buffer) {
        slot.busy = false;
    }
}

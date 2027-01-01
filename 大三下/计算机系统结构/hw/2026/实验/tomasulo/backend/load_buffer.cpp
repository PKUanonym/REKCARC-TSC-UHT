#include "load_buffer.h"

#include <algorithm>
#include <stdexcept>

#include "defines.h"
#include "logger.h"

LoadBuffer::LoadBuffer() {
    std::for_each(buffer, buffer + ROB_SIZE, [](LoadBufferSlot &slot) {
        slot.valid = false;
    });
}

/**
 * @brief LoadBuffer 推入新项目
 *
 * @param addr load 地址
 * @param robIdx rob 编号
 */
void LoadBuffer::push(unsigned addr, unsigned robIdx) {
    buffer[robIdx].loadAddress = addr;
    buffer[robIdx].robIdx = robIdx;
    buffer[robIdx].valid = true;
    buffer[robIdx].invalidate = false;
    Logger::Info("Load buffer push:");
    Logger::Info("Index: %u", robIdx);
    Logger::Info("Address: %08x, robIdx: %u\n", addr, robIdx);
}

/**
 * @brief LoadBuffer 弹出项目
 *
 * @param robIdx rob 编号
 *
 * @return LoadBufferSlot 弹出的LoadBuffer项目
 */
LoadBufferSlot LoadBuffer::pop(unsigned robIdx) {
    Logger::Info("Load buffer pop");
    buffer[robIdx].valid = false;
    return buffer[robIdx];
}

/**
 * @brief 刷新 LoadBuffer 状态
 *
 */
void LoadBuffer::flush() {
    std::for_each(buffer, buffer + ROB_SIZE, [](LoadBufferSlot &slot) {
        slot.valid = false;
    });
}

/**
 * @brief 查询并无效化 load buffer 的对应项目
 *
 * @param addr store 地址
 * @param robIdx store 指令的 rob 编号
 * @param robPopPtr 当前 rob 的 pop 指针
 */
void LoadBuffer::check(unsigned addr,
                       unsigned robIdx,
                       unsigned robPopPtr,
                       unsigned robPushPtr) {
    unsigned alignedAddr = addr & ~0x3u;
    unsigned storeDistance = (robIdx + ROB_SIZE - robPopPtr) % ROB_SIZE;
    unsigned pushDistance = (robPushPtr + ROB_SIZE - robPopPtr) % ROB_SIZE;
    if (pushDistance == 0) pushDistance = ROB_SIZE;

    for (auto &slot : buffer) {
        if (!slot.valid) continue;
        if ((slot.loadAddress & ~0x3u) != alignedAddr) continue;

        unsigned loadDistance =
            (slot.robIdx + ROB_SIZE - robPopPtr) % ROB_SIZE;
        if (loadDistance > storeDistance && loadDistance < pushDistance) {
            slot.invalidate = true;
            Logger::Info("Load buffer invalidated:");
            Logger::Info("Index: %u", slot.robIdx);
            Logger::Info("Address: %08x\n", slot.loadAddress);
        }
    }
}

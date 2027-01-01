#include <cstring>
#include <iostream>
#include <optional>

#include "defines.h"
#include "logger.h"
#include "mem.h"

Memory::Memory(unsigned latency, int seed)
    : latency(latency), engine(seed), generator(-1, 1) {
    data = new unsigned int[DATA_MEM_SIZE >> 2u];
    memset(data, 0, DATA_MEM_SIZE);

    saveAddress = 0xFFFFFFFFu;
    saveWriteFlag = false;
    remainingTime = 0;
}

Memory::~Memory() { delete[] data; }

/**
 * @brief 主存功能性写入，仅用于初始化和验证用
 * @warning 实际验收时，这个函数会进行加密（异或一个 magic number 等）
 *
 * @param address 写入地址
 * @param data 写入数据
 */
void Memory::functionalWrite(unsigned int address,
                             std::vector<unsigned int> data) {
    for (unsigned i = 0; i < data.size() && address + i < (DATA_MEM_SIZE >> 2u);
         i++)
        this->data[address + i] = data[i];
}

/**
 * @brief 主存功能性读取，仅用于验证
 * @warning 实际验收时，这个函数会进行加密（异或一个 magic number 等）
 *
 * @param address 读取地址
 * @param length 读取长度
 * @return std::vector<unsigned>
 */
std::vector<unsigned> Memory::functionalRead(unsigned int address,
                                             unsigned int length) const {
    std::vector<unsigned> ret;
    for (unsigned i = 0; i < length; i++) {
        if (address + i < (DATA_MEM_SIZE >> 2u)) {
            ret.push_back(data[address + i]);
        } else {
            ret.push_back(0u);
        }
    }

    return ret;
}

/**
 * @brief Reads data from memory at the specified address.
 *
 * @param address The address to read from. Must be less than the size of the
 * data memory.
 * @return std::optional<unsigned> The data at the specified address if
 * available, otherwise std::nullopt if the read is incomplete or the address is
 * out of range.
 *
 * This function performs a memory read operation while accounting for latency.
 * If a read request is already in progress for a different address or a write
 * operation is in process, the function returns std::nullopt. The function
 * also logs information about the state of the read operation, including
 * the remaining time for the read to complete.
 */
std::optional<unsigned> Memory::read(unsigned address) {
    if (address >= (DATA_MEM_SIZE >> 2u)) {
        return std::nullopt;
    }

    if (remainingTime != 0) {
        if (saveAddress != address || saveWriteFlag) {
            Logger::Info(
                "Currently running another request: address = 0x%08x, "
                "writeFlag = %d",
                saveAddress,
                saveWriteFlag);
            return std::nullopt;
        }

        remainingTime--;

        Logger::Info("Read Remaining time = %d", remainingTime);

        if (remainingTime == 0) {
            Logger::Info(
                "Reading Memory 0x%08x, data = %d", address, data[address]);
        }

        return remainingTime == 0 ? std::make_optional(data[address])
                                  : std::nullopt;
    }

    if (address == saveAddress || address == saveAddress + 1) {
        saveAddress = address;
        Logger::Info(
            "Reading Memory 0x%08x, data = %d", address, data[address]);
        // continuous access or repetitive access
        return std::make_optional(data[address]);
    }

    saveAddress = address;
    saveWriteFlag = false;
    remainingTime = std::max(0, generator(engine) + (int) latency - 1);

    if (remainingTime == 0) {
        Logger::Info(
            "Reading Memory 0x%08x, data = %d", address, data[address]);
    }

    return remainingTime == 0 ? std::make_optional(data[address])
                              : std::nullopt;
}

/**
 * @brief Write to data memory
 *
 * @param address Address to write to (0x80400000u ~ 0x807FFFFCu)
 * @param data Data to write
 * @param byteEnable Byte enable for data. 0b0001 means only write the first
 * byte of data, 0b0010 means only write the second byte of data, and so on.
 * @return true if write is complete
 * @return false if write is not complete
 *
 * This function will throw std::runtime_error if the address is out of range.
 * It will also throw std::runtime_error if the same address is accessed
 * twice in a row without finishing the previous access.
 */
bool Memory::write(unsigned address, unsigned data, unsigned byteEnable) {
    if (address >= (DATA_MEM_SIZE >> 2u)) {
        Logger::Error("Data Memory Access Address is out of range");
        throw std::runtime_error("Data Memory Access Address is out of range");
    }

    if (remainingTime != 0) {
        if (saveAddress != address || !saveWriteFlag) {
            return false;
        }

        remainingTime--;

        if (remainingTime == 0) {
            unsigned result = 0;
            for (unsigned i = 0; i < 4; i++) {
                if (byteEnable & (1u << i)) {
                    result |= ((data >> (i * 8u)) & 0xffu) << (i * 8u);
                } else {
                    result |= (((this->data[address]) >> (i * 8u)) & 0xffu)
                              << (i * 8u);
                }
            }
            this->data[address] = result;
        }
        if (remainingTime == 0) {
            Logger::Info("Writing Memory 0x%08x, data = %d", address, data);
        }
        return remainingTime == 0;
    }

    saveAddress = address;
    saveWriteFlag = true;

    remainingTime = std::max(0, generator(engine) + (int) latency - 1);

    if (remainingTime == 0) {
        unsigned result = 0;
        for (unsigned i = 0; i < 4; i++) {
            if (byteEnable & (1u << i)) {
                result |= ((data >> (i * 8u)) & 0xffu) << (i * 8u);
            } else {
                result |= (((this->data[address]) >> (i * 8u)) & 0xffu)
                          << (i * 8u);
            }
        }
        this->data[address] = result;
    }
    if (remainingTime == 0) {
        Logger::Info("Writing Memory 0x%08x, data = %d", address, data);
    }
    return remainingTime == 0;
}

/**
 * @brief 重置主存的访问状态，用于刷新流水线
 *
 */
void Memory::resetState() { remainingTime = 0; }

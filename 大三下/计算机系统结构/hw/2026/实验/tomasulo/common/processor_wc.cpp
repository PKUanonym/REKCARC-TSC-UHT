#include "with_cache.h"

ProcessorWithCache::ProcessorWithCache(const std::vector<unsigned> &inst,
                                       const std::vector<unsigned> &data,
                                       unsigned entry,
                                       unsigned memoryLatency,
                                       unsigned cacheSize,
                                       unsigned cacheBlockSize,
                                       unsigned cacheAssociativity,
                                       bool cacheWriteThrough,
                                       ReplaceType cacheReplaceType)
    : regFile(),
      frontend(inst),
      backend(data,
              &regFile,
              memoryLatency,
              cacheSize,
              cacheBlockSize,
              cacheAssociativity,
              cacheWriteThrough,
              cacheReplaceType) {
    frontend.jump(entry);
}

/**
 * @brief Processor 步进函数
 *
 * @return true 提交了EXTRA::EXIT
 * @return false 其他情况
 */
bool ProcessorWithCache::step() {
    bool finish = backend.step(frontend);
    auto newInst = frontend.step();
    if (newInst.has_value()) {
        if (!backend.dispatchInstruction(newInst.value()))
            frontend.haltDispatch();
        else {
            std::stringstream ss;
            ss << newInst.value();
            Logger::Info("Dispatching %s with pc = %08x\n",
                         ss.str().c_str(),
                         newInst.value().pc);
        }
    }
    return finish;
}

/**
 * @brief 用于读取数据内存中的内容
 *
 * @param addr
 * @return unsigned
 */
unsigned ProcessorWithCache::readMem(unsigned addr) const {
    return backend.read(addr);
}

/**
 * @brief Writes a value to the specified memory address.
 *
 * This function delegates the memory write operation to the backend,
 * which handles the specific details of writing to memory.
 *
 * @param addr The memory address to write to.
 * @param val The value to be written to the specified address.
 */
void ProcessorWithCache::writeMem(unsigned addr, unsigned val) {
    backend.functionalWrite(addr, val);
}

/**
 * @brief 用于读取寄存器当中的内容
 *
 * @param addr
 * @return unsigned
 */
unsigned ProcessorWithCache::readReg(unsigned addr) const {
    return regFile.read(addr);
}

/**
 * @brief Writes a value to the specified register address.
 *
 * This function delegates the register write operation to the
 * RegisterFile, which manages the specific details of writing
 * to the register.
 *
 * @param addr The register address to write to.
 * @param value The value to be written to the specified register address.
 */
void ProcessorWithCache::writeReg(unsigned addr, unsigned value) {
    regFile.functionalWrite(addr, value);
}

/**
 * @brief Reloads a program to the processor
 *
 * This function will reset the frontend, backend and register file with the
 * given instruction and data, and set the entry point of the program to the
 * given entry point.
 *
 * @param inst Instruction memory
 * @param data Data memory
 * @param entry Entry point of the program
 */
void ProcessorWithCache::loadProgram(const std::vector<unsigned int> &inst,
                                     const std::vector<unsigned int> &data,
                                     unsigned int entry) {
    frontend.reset(inst, entry);
    backend.reset(data);
    regFile.reset();
}

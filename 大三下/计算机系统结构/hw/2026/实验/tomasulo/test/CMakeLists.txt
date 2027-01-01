
if (JUDGE_ONLINE STREQUAL "true")
    SET(TOOLCHAIN_PREFIX "riscv64-unknown-elf") # !! DO NOT CHANGE THIS LINE !!
else()
    SET(TOOLCHAIN_PREFIX "riscv64-unknown-elf") # NOTE: change this line if you use other toolchains
endif()

SET(RISCV_CXX_COMPILER "${TOOLCHAIN_PREFIX}-g++")
SET(RISCV_OBJDUMP "${TOOLCHAIN_PREFIX}-objdump")

SET(RISCV_COMPILE_OPTIONS "-march=rv32im" "-mabi=ilp32" "-O2" "-nostdlib" "-fno-PIC" "-mcmodel=medany" "-fno-builtin")
SET(RISCV_LINK_OPTIONS "-march=rv32im" "-mabi=ilp32" "-nostdlib" "-T" "${CMAKE_CURRENT_SOURCE_DIR}/linker.ld" "-mno-relax" "-Ttext" "0x80000000")

file(GLOB_RECURSE CPP_SRC_LIST *.cpp)

foreach(src ${CPP_SRC_LIST})
    get_filename_component(target_name ${src} NAME_WE)
    SET(target_binary "${CMAKE_CURRENT_BINARY_DIR}/${target_name}")
    SET(target_asm "${CMAKE_CURRENT_BINARY_DIR}/${target_name}.asm")

    message(STATUS "Found test program " ${target_name})

    add_custom_command(
            OUTPUT ${target_binary}
            COMMAND ${RISCV_CXX_COMPILER} ${RISCV_COMPILE_OPTIONS} ${src} ${RISCV_LINK_OPTIONS} -o ${target_binary}
            DEPENDS ${src} ${CMAKE_CURRENT_SOURCE_DIR}/linker.ld
            COMMENT "Building RISC-V test program ${target_name}"
            VERBATIM
    )

    add_custom_command(
            OUTPUT ${target_asm}
            COMMAND ${RISCV_OBJDUMP} -d -s ${target_binary} > ${target_asm}
            DEPENDS ${target_binary}
            COMMENT "Generating disassembly ${target_name}.asm"
    )

    add_custom_target(${target_name} ALL DEPENDS ${target_binary} ${target_asm})
endforeach()

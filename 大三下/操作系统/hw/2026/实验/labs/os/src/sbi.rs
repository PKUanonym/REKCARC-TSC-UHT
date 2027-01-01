//! SBI call wrappers

#![allow(unused)]

use core::arch::asm;
/// set timer sbi call id
const SBI_SET_TIMER: usize = 0;
/// console putchar sbi call id
const SBI_CONSOLE_PUTCHAR: usize = 1;
/// console getchar sbi call id
const SBI_CONSOLE_GETCHAR: usize = 2;
/// shutdown sbi call id
const SBI_SHUTDOWN: usize = 8;
/// Hart state management extension id
const SBI_EXT_HSM: usize = 0x48534D;
/// Hart start function id
const SBI_EXT_HSM_HART_START: usize = 0;

struct SbiRet {
    error: isize,
    value: isize,
}

/// general legacy sbi call
#[inline(always)]
fn sbi_legacy_call(which: usize, arg0: usize, arg1: usize, arg2: usize) -> usize {
    let mut ret;
    unsafe {
        asm!(
            "ecall",     // sbi call
            inlateout("x10") arg0 => ret, // sbi call arg0 and return value
            in("x11") arg1, // sbi call arg1
            in("x12") arg2, // sbi call arg2
            in("x16") 0, // for sbi call id args need 2 reg (x16, x17)
            in("x17") which,// sbi call id
        );
    }
    ret
}

#[inline(always)]
fn sbi_call(extension: usize, function: usize, arg0: usize, arg1: usize, arg2: usize) -> SbiRet {
    let error;
    let value;
    unsafe {
        asm!(
            "ecall",
            inlateout("a0") arg0 as isize => error,
            inlateout("a1") arg1 as isize => value,
            in("a2") arg2,
            in("a6") function,
            in("a7") extension,
        );
    }
    SbiRet { error, value }
}

/// use sbi call to set timer
pub fn set_timer(timer: usize) {
    sbi_legacy_call(SBI_SET_TIMER, timer, 0, 0);
}

/// use sbi call to putchar in console (qemu uart handler)
pub fn console_putchar(c: usize) {
    sbi_legacy_call(SBI_CONSOLE_PUTCHAR, c, 0, 0);
}

/// use sbi call to getchar from console (qemu uart handler)
pub fn console_getchar() -> usize {
    sbi_legacy_call(SBI_CONSOLE_GETCHAR, 0, 0, 0)
}

/// use sbi call to shutdown the kernel
pub fn shutdown() -> ! {
    sbi_legacy_call(SBI_SHUTDOWN, 0, 0, 0);
    panic!("It should shutdown!");
}

/// Start a secondary hart in supervisor mode.
pub fn hart_start(hart_id: usize, start_addr: usize, opaque: usize) -> isize {
    let ret = sbi_call(
        SBI_EXT_HSM,
        SBI_EXT_HSM_HART_START,
        hart_id,
        start_addr,
        opaque,
    );
    if ret.error == 0 {
        ret.value
    } else {
        ret.error
    }
}

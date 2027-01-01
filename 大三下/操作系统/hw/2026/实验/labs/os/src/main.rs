//! The main module and entrypoint
//!
//! Various facilities of the kernels are implemented as submodules. The most
//! important ones are:
//!
//! - [`trap`]: Handles all cases of switching from userspace to the kernel
//! - [`task`]: Task management
//! - [`syscall`]: System call handling and implementation
//! - [`mm`]: Address map using SV39
//! - [`sync`]: Wrap a static data structure inside it so that we are able to access it without any `unsafe`.
//! - [`fs`]: Separate user from file system with some structures
//!
//! The operating system also starts in this module. Kernel code starts
//! executing from `entry.asm`, after which [`rust_main()`] is called to
//! initialize various pieces of functionality. (See its source code for
//! details.)
//!
//! We then call [`task::run_tasks()`] and for the first time go to
//! userspace.

#![deny(missing_docs)]
#![deny(warnings)]
#![no_std]
#![no_main]
#![feature(panic_info_message)]
#![feature(alloc_error_handler)]

#[macro_use]
extern crate log;

extern crate alloc;

#[macro_use]
extern crate bitflags;

#[path = "boards/qemu.rs"]
mod board;

#[macro_use]
mod console;
pub mod config;
pub mod drivers;
pub mod fs;
pub mod lang_items;
pub mod logging;
pub mod mm;
pub mod sbi;
pub mod sync;
pub mod syscall;
pub mod task;
pub mod timer;
pub mod trap;

use core::arch::global_asm;
use core::hint::spin_loop;
use core::sync::atomic::{AtomicBool, Ordering};

global_asm!(include_str!("entry.asm"));

static KERNEL_READY: AtomicBool = AtomicBool::new(false);

fn clear_bss() {
    extern "C" {
        fn sbss();
        fn ebss();
    }
    unsafe {
        core::slice::from_raw_parts_mut(sbss as usize as *mut u8, ebss as usize - sbss as usize)
            .fill(0);
    }
}

#[no_mangle]
/// the rust entry-point of os
pub fn rust_main(hart_id: usize, _opaque: usize) -> ! {
    if hart_id == 0 {
        clear_bss();
        println!("[kernel] Hello, world!");
        logging::init();
        mm::init();
        mm::remap_test();
        trap::init();
        trap::enable_timer_interrupt();
        timer::set_next_trigger();
        task::mark_current_hart_online();
        start_secondary_harts();
        fs::list_apps();
        task::add_initproc();
        KERNEL_READY.store(true, Ordering::Release);
    } else {
        while !KERNEL_READY.load(Ordering::Acquire) {
            spin_loop();
        }
        mm::activate_kernel_space();
        trap::init();
        trap::enable_timer_interrupt();
        timer::set_next_trigger();
        task::mark_current_hart_online();
    }
    task::run_tasks();
    panic!("Unreachable in rust_main!");
}

fn start_secondary_harts() {
    extern "C" {
        fn _start();
    }
    for hart_id in 1..board::CPU_NUM {
        let ret = sbi::hart_start(hart_id, _start as usize, 0);
        if ret != 0 {
            warn!("failed to start hart {} via SBI: {}", hart_id, ret);
        }
    }
}

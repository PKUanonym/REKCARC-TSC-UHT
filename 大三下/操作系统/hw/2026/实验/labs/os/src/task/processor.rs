//! Implementation of [`Processor`] and Intersection of control flow
//!
//! Here, the continuous operation of user apps in CPU is maintained,
//! the current running state of CPU is recorded,
//! and the replacement and transfer of control flow of different applications are executed.

use super::__switch;
use super::{fetch_task, TaskStatus};
use super::{ProcessControlBlock, TaskContext, TaskControlBlock};
use crate::board::CPU_NUM;
use crate::sync::UPSafeCell;
use crate::trap::TrapContext;
use alloc::{sync::Arc, vec, vec::Vec};
use core::arch::asm;
use lazy_static::*;

/// Processor management structure
pub struct Processor {
    current: Option<Arc<TaskControlBlock>>,

    ///The basic control flow of each core, helping to select and switch process
    idle_task_cx: TaskContext,
}

impl Processor {
    /// Create an empty per-hart processor record.
    pub fn new() -> Self {
        Self {
            current: None,
            idle_task_cx: TaskContext::zero_init(),
        }
    }

    ///Get mutable reference to `idle_task_cx`
    fn get_idle_task_cx_ptr(&mut self) -> *mut TaskContext {
        &mut self.idle_task_cx as *mut _
    }

    ///Get current task in moving semanteme
    pub fn take_current(&mut self) -> Option<Arc<TaskControlBlock>> {
        self.current.take()
    }

    ///Get current task in cloning semanteme
    pub fn current(&self) -> Option<Arc<TaskControlBlock>> {
        self.current.as_ref().map(Arc::clone)
    }
}

struct HartScheduler {
    online: Vec<bool>,
    next_hart: usize,
}

impl HartScheduler {
    fn new() -> Self {
        Self {
            online: vec![false; CPU_NUM],
            next_hart: 0,
        }
    }

    fn mark_online(&mut self, hart_id: usize) {
        if hart_id < self.online.len() {
            self.online[hart_id] = true;
            if !self.online[self.next_hart] {
                self.next_hart = hart_id;
            }
        }
    }

    fn alloc_hart(&mut self) -> usize {
        for offset in 0..self.online.len() {
            let hart_id = (self.next_hart + offset) % self.online.len();
            if self.online[hart_id] {
                self.next_hart = (hart_id + 1) % self.online.len();
                return hart_id;
            }
        }
        0
    }
}

lazy_static! {
    static ref PROCESSORS: Vec<UPSafeCell<Processor>> = (0..CPU_NUM)
        .map(|_| unsafe { UPSafeCell::new(Processor::new()) })
        .collect();
    static ref HART_SCHEDULER: UPSafeCell<HartScheduler> =
        unsafe { UPSafeCell::new(HartScheduler::new()) };
}

fn local_processor() -> &'static UPSafeCell<Processor> {
    &PROCESSORS[current_hart_id()]
}

/// Return the current hart id stored in `tp`.
pub fn current_hart_id() -> usize {
    let hart_id;
    unsafe {
        asm!("mv {}, tp", out(reg) hart_id);
    }
    hart_id
}

/// Mark the current hart as online for task placement.
pub fn mark_current_hart_online() {
    HART_SCHEDULER
        .exclusive_access()
        .mark_online(current_hart_id());
}

/// Select a target hart for a newly created task.
pub fn alloc_task_hart() -> usize {
    HART_SCHEDULER.exclusive_access().alloc_hart()
}

///The main part of process execution and scheduling
///Loop `fetch_task` to get the process that needs to run, and switch the process through `__switch`
pub fn run_tasks() {
    loop {
        let mut processor = local_processor().exclusive_access();
        if let Some(task) = fetch_task() {
            let idle_task_cx_ptr = processor.get_idle_task_cx_ptr();
            // access coming task TCB exclusively
            let mut task_inner = task.inner_exclusive_access();
            let next_task_cx_ptr = &task_inner.task_cx as *const TaskContext;
            task_inner.task_status = TaskStatus::Running;
            // release coming task_inner manually
            drop(task_inner);
            // release coming task TCB manually
            processor.current = Some(task);
            // release processor manually
            drop(processor);
            unsafe {
                __switch(idle_task_cx_ptr, next_task_cx_ptr);
            }
        } else {
            core::hint::spin_loop();
        }
    }
}

/// Get current task through take, leaving a None in its place
pub fn take_current_task() -> Option<Arc<TaskControlBlock>> {
    local_processor().exclusive_access().take_current()
}

/// Get a copy of the current task
pub fn current_task() -> Option<Arc<TaskControlBlock>> {
    local_processor().exclusive_access().current()
}

/// get current process
pub fn current_process() -> Arc<ProcessControlBlock> {
    current_task().unwrap().process.upgrade().unwrap()
}

/// Get the current user token(addr of page table)
pub fn current_user_token() -> usize {
    let task = current_task().unwrap();
    task.get_user_token()
}

/// Get the mutable reference to trap context of current task
pub fn current_trap_cx() -> &'static mut TrapContext {
    current_task()
        .unwrap()
        .inner_exclusive_access()
        .get_trap_cx()
}

/// get the user virtual address of trap context
pub fn current_trap_cx_user_va() -> usize {
    current_task()
        .unwrap()
        .inner_exclusive_access()
        .res
        .as_ref()
        .unwrap()
        .trap_cx_user_va()
}

/// get the top addr of kernel stack
pub fn current_kstack_top() -> usize {
    current_task().unwrap().kstack.get_top()
}

/// Return to idle control flow for new scheduling
pub fn schedule(switched_task_cx_ptr: *mut TaskContext) {
    let mut processor = local_processor().exclusive_access();
    let idle_task_cx_ptr = processor.get_idle_task_cx_ptr();
    drop(processor);
    unsafe {
        __switch(switched_task_cx_ptr, idle_task_cx_ptr);
    }
}

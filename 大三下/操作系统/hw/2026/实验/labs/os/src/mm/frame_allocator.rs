//! Physical page frame allocator

use super::{PhysAddr, PhysPageNum};
use crate::board::CPU_NUM;
use crate::config::MEMORY_END;
use crate::sync::UPSafeCell;
use alloc::vec::Vec;
use core::arch::asm;
use core::fmt::{self, Debug, Formatter};
use lazy_static::*;

/// tracker for physical page frame allocation and deallocation
pub struct FrameTracker {
    /// physical page number
    pub ppn: PhysPageNum,
}

impl FrameTracker {
    /// Create a new FrameTracker
    pub fn new(ppn: PhysPageNum) -> Self {
        // page cleaning
        let bytes_array = ppn.get_bytes_array();
        for i in bytes_array {
            *i = 0;
        }
        Self { ppn }
    }
}

impl Debug for FrameTracker {
    fn fmt(&self, f: &mut Formatter<'_>) -> fmt::Result {
        f.write_fmt(format_args!("FrameTracker:PPN={:#x}", self.ppn.0))
    }
}

impl Drop for FrameTracker {
    fn drop(&mut self) {
        frame_dealloc(self.ppn);
    }
}

trait FrameAllocator {
    fn new() -> Self;
    fn alloc(&mut self) -> Option<PhysPageNum>;
    fn dealloc(&mut self, ppn: PhysPageNum);
}

pub struct StackFrameAllocator {
    start: usize,
    current: usize,
    end: usize,
    recycled: Vec<usize>,
}

impl StackFrameAllocator {
    pub fn init(&mut self, l: PhysPageNum, r: PhysPageNum) {
        self.start = l.0;
        self.current = l.0;
        self.end = r.0;
        // trace!("last {} Physical Frames.", self.end - self.current);
    }

    fn contains(&self, ppn: usize) -> bool {
        self.start <= ppn && ppn < self.end
    }
}
impl FrameAllocator for StackFrameAllocator {
    fn new() -> Self {
        Self {
            start: 0,
            current: 0,
            end: 0,
            recycled: Vec::new(),
        }
    }
    fn alloc(&mut self) -> Option<PhysPageNum> {
        if let Some(ppn) = self.recycled.pop() {
            Some(ppn.into())
        } else if self.current == self.end {
            None
        } else {
            self.current += 1;
            Some((self.current - 1).into())
        }
    }
    fn dealloc(&mut self, ppn: PhysPageNum) {
        let ppn = ppn.0;
        // validity check
        if ppn >= self.current || self.recycled.iter().any(|&v| v == ppn) {
            panic!("Frame ppn={:#x} has not been allocated!", ppn);
        }
        // recycle
        self.recycled.push(ppn);
    }
}

type FrameAllocatorImpl = StackFrameAllocator;

lazy_static! {
    static ref FRAME_ALLOCATORS: Vec<UPSafeCell<FrameAllocatorImpl>> = (0..CPU_NUM)
        .map(|_| unsafe { UPSafeCell::new(FrameAllocatorImpl::new()) })
        .collect();
}

fn current_hart_id() -> usize {
    let hart_id;
    unsafe {
        asm!("mv {}, tp", out(reg) hart_id);
    }
    hart_id
}

pub fn init_frame_allocator() {
    extern "C" {
        fn ekernel();
    }
    let start = PhysAddr::from(ekernel as usize).ceil().0;
    let end = PhysAddr::from(MEMORY_END).floor().0;
    let total = end - start;
    let base = total / CPU_NUM;
    let remain = total % CPU_NUM;
    let mut shard_start = start;
    for (hart_id, allocator) in FRAME_ALLOCATORS.iter().enumerate() {
        let shard_len = base + usize::from(hart_id < remain);
        let shard_end = shard_start + shard_len;
        allocator
            .exclusive_access()
            .init(shard_start.into(), shard_end.into());
        shard_start = shard_end;
    }
}

/// Allocate a physical page frame in FrameTracker style
pub fn frame_alloc() -> Option<FrameTracker> {
    let start_hart = current_hart_id() % FRAME_ALLOCATORS.len();
    for offset in 0..FRAME_ALLOCATORS.len() {
        let hart_id = (start_hart + offset) % FRAME_ALLOCATORS.len();
        if let Some(ppn) = FRAME_ALLOCATORS[hart_id].exclusive_access().alloc() {
            return Some(FrameTracker::new(ppn));
        }
    }
    None
}

/// Deallocate a physical page frame with a given ppn
pub fn frame_dealloc(ppn: PhysPageNum) {
    for allocator in FRAME_ALLOCATORS.iter() {
        let mut allocator = allocator.exclusive_access();
        if allocator.contains(ppn.0) {
            allocator.dealloc(ppn);
            return;
        }
    }
    panic!("Frame ppn={:#x} is out of allocator range!", ppn.0);
}

#[allow(unused)]
pub fn frame_allocator_test() {
    let mut v: Vec<FrameTracker> = Vec::new();
    for i in 0..5 {
        let frame = frame_alloc().unwrap();
        println!("{:?}", frame);
        v.push(frame);
    }
    v.clear();
    for i in 0..5 {
        let frame = frame_alloc().unwrap();
        println!("{:?}", frame);
        v.push(frame);
    }
    drop(v);
    println!("frame_allocator_test passed!");
}

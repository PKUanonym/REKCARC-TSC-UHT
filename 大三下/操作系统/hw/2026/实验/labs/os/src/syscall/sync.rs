use crate::sync::{Condvar, Mutex, MutexBlocking, MutexSpin, Semaphore};
use crate::task::{block_current_and_run_next, current_process, current_task};
use crate::timer::{add_timer, get_time_ms};
use alloc::sync::Arc;

const DEADLOCK_ERR: isize = -0xdead;

fn current_tid() -> usize {
    current_task()
        .unwrap()
        .inner_exclusive_access()
        .res
        .as_ref()
        .unwrap()
        .tid
}

/// sleep syscall
pub fn sys_sleep(ms: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_sleep",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let expire_ms = get_time_ms() + ms;
    let task = current_task().unwrap();
    add_timer(expire_ms, task);
    block_current_and_run_next();
    0
}
/// mutex create syscall
pub fn sys_mutex_create(blocking: bool) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_mutex_create",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let mutex: Option<Arc<dyn Mutex>> = if !blocking {
        Some(Arc::new(MutexSpin::new()))
    } else {
        Some(Arc::new(MutexBlocking::new()))
    };
    let mut process_inner = process.inner_exclusive_access();
    let id = if let Some(id) = process_inner
        .mutex_list
        .iter()
        .enumerate()
        .find(|(_, item)| item.is_none())
        .map(|(id, _)| id)
    {
        process_inner.mutex_list[id] = mutex;
        id
    } else {
        process_inner.mutex_list.push(mutex);
        process_inner.mutex_list.len() - 1
    };
    if process_inner.deadlock_detect_enabled {
        process_inner.deadlock_detector.mutex.add_resource(1);
    }
    id as isize
}
/// mutex lock syscall
pub fn sys_mutex_lock(mutex_id: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_mutex_lock",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let tid = current_tid();
    let (mutex, enabled, waiting) = {
        let mut process_inner = process.inner_exclusive_access();
        let mutex = Arc::clone(process_inner.mutex_list[mutex_id].as_ref().unwrap());
        let enabled = process_inner.deadlock_detect_enabled;
        let waiting = enabled && process_inner.deadlock_detector.mutex.available(mutex_id) == 0;
        if waiting {
            process_inner
                .deadlock_detector
                .mutex
                .start_wait(tid, mutex_id);
            if !process_inner.deadlock_detector.mutex.is_safe() {
                process_inner
                    .deadlock_detector
                    .mutex
                    .cancel_wait(tid, mutex_id);
                return DEADLOCK_ERR;
            }
        }
        (mutex, enabled, waiting)
    };
    mutex.lock();
    if enabled {
        let mut process_inner = process.inner_exclusive_access();
        if waiting {
            if process_inner
                .deadlock_detector
                .mutex
                .allocation_of(tid, mutex_id)
                == 0
            {
                process_inner
                    .deadlock_detector
                    .mutex
                    .complete_wait_from_available(tid, mutex_id);
            }
        } else {
            process_inner
                .deadlock_detector
                .mutex
                .grant_from_available(tid, mutex_id);
        }
    }
    0
}
/// mutex unlock syscall
pub fn sys_mutex_unlock(mutex_id: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_mutex_unlock",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let tid = current_tid();
    let (mutex, enabled) = {
        let process_inner = process.inner_exclusive_access();
        (
            Arc::clone(process_inner.mutex_list[mutex_id].as_ref().unwrap()),
            process_inner.deadlock_detect_enabled,
        )
    };
    let next_tid = mutex.unlock();
    if enabled {
        let mut process_inner = process.inner_exclusive_access();
        if let Some(next_tid) = next_tid {
            process_inner
                .deadlock_detector
                .mutex
                .transfer(tid, next_tid, mutex_id);
        } else {
            process_inner
                .deadlock_detector
                .mutex
                .release_to_available(tid, mutex_id);
        }
    }
    0
}
/// semaphore create syscall
pub fn sys_semaphore_create(res_count: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_semaphore_create",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let mut process_inner = process.inner_exclusive_access();
    let id = if let Some(id) = process_inner
        .semaphore_list
        .iter()
        .enumerate()
        .find(|(_, item)| item.is_none())
        .map(|(id, _)| id)
    {
        process_inner.semaphore_list[id] = Some(Arc::new(Semaphore::new(res_count)));
        id
    } else {
        process_inner
            .semaphore_list
            .push(Some(Arc::new(Semaphore::new(res_count))));
        process_inner.semaphore_list.len() - 1
    };
    if process_inner.deadlock_detect_enabled {
        process_inner
            .deadlock_detector
            .semaphore
            .add_resource(res_count);
    }
    id as isize
}
/// semaphore up syscall
pub fn sys_semaphore_up(sem_id: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_semaphore_up",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let tid = current_tid();
    let (sem, enabled) = {
        let process_inner = process.inner_exclusive_access();
        (
            Arc::clone(process_inner.semaphore_list[sem_id].as_ref().unwrap()),
            process_inner.deadlock_detect_enabled,
        )
    };
    let next_tid = sem.up();
    if enabled {
        let mut process_inner = process.inner_exclusive_access();
        if let Some(next_tid) = next_tid {
            process_inner
                .deadlock_detector
                .semaphore
                .transfer(tid, next_tid, sem_id);
        } else {
            process_inner
                .deadlock_detector
                .semaphore
                .release_to_available(tid, sem_id);
        }
    }
    0
}
/// semaphore down syscall
pub fn sys_semaphore_down(sem_id: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_semaphore_down",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let tid = current_tid();
    let (sem, enabled, waiting) = {
        let mut process_inner = process.inner_exclusive_access();
        let sem = Arc::clone(process_inner.semaphore_list[sem_id].as_ref().unwrap());
        let enabled = process_inner.deadlock_detect_enabled;
        let waiting = enabled && process_inner.deadlock_detector.semaphore.available(sem_id) == 0;
        if waiting {
            process_inner
                .deadlock_detector
                .semaphore
                .start_wait(tid, sem_id);
            if !process_inner.deadlock_detector.semaphore.is_safe() {
                process_inner
                    .deadlock_detector
                    .semaphore
                    .cancel_wait(tid, sem_id);
                return DEADLOCK_ERR;
            }
        }
        (sem, enabled, waiting)
    };
    sem.down();
    if enabled && !waiting {
        let mut process_inner = process.inner_exclusive_access();
        process_inner
            .deadlock_detector
            .semaphore
            .grant_from_available(tid, sem_id);
    }
    0
}
/// condvar create syscall
pub fn sys_condvar_create() -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_condvar_create",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let mut process_inner = process.inner_exclusive_access();
    let id = if let Some(id) = process_inner
        .condvar_list
        .iter()
        .enumerate()
        .find(|(_, item)| item.is_none())
        .map(|(id, _)| id)
    {
        process_inner.condvar_list[id] = Some(Arc::new(Condvar::new()));
        id
    } else {
        process_inner
            .condvar_list
            .push(Some(Arc::new(Condvar::new())));
        process_inner.condvar_list.len() - 1
    };
    id as isize
}
/// condvar signal syscall
pub fn sys_condvar_signal(condvar_id: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_condvar_signal",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let process_inner = process.inner_exclusive_access();
    let condvar = Arc::clone(process_inner.condvar_list[condvar_id].as_ref().unwrap());
    drop(process_inner);
    condvar.signal();
    0
}
/// condvar wait syscall
pub fn sys_condvar_wait(condvar_id: usize, mutex_id: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_condvar_wait",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_task()
            .unwrap()
            .inner_exclusive_access()
            .res
            .as_ref()
            .unwrap()
            .tid
    );
    let process = current_process();
    let process_inner = process.inner_exclusive_access();
    let condvar = Arc::clone(process_inner.condvar_list[condvar_id].as_ref().unwrap());
    let mutex = Arc::clone(process_inner.mutex_list[mutex_id].as_ref().unwrap());
    drop(process_inner);
    condvar.wait(mutex);
    0
}
/// enable deadlock detection syscall
///
/// YOUR JOB: Implement deadlock detection, but might not all in this syscall
pub fn sys_enable_deadlock_detect(enabled: usize) -> isize {
    trace!(
        "kernel:pid[{}] tid[{}] sys_enable_deadlock_detect",
        current_task().unwrap().process.upgrade().unwrap().getpid(),
        current_tid()
    );
    if enabled > 1 {
        return -1;
    }
    let process = current_process();
    let mut process_inner = process.inner_exclusive_access();
    if enabled == 0 {
        process_inner.deadlock_detect_enabled = false;
        process_inner.deadlock_detector = Default::default();
        return 0;
    }
    if process_inner.deadlock_detect_enabled {
        return 0;
    }
    let mutexes: alloc::vec::Vec<_> = process_inner.mutex_list.iter().flatten().cloned().collect();
    let semaphores: alloc::vec::Vec<_> = process_inner
        .semaphore_list
        .iter()
        .flatten()
        .cloned()
        .collect();
    process_inner.deadlock_detector = Default::default();
    for mutex in mutexes {
        if mutex.is_locked() {
            process_inner.deadlock_detector = Default::default();
            return -1;
        }
        process_inner.deadlock_detector.mutex.add_resource(1);
    }
    for sem in semaphores {
        if !sem.is_idle() {
            process_inner.deadlock_detector = Default::default();
            return -1;
        }
        process_inner
            .deadlock_detector
            .semaphore
            .add_resource(sem.resource_count);
    }
    process_inner.deadlock_detect_enabled = true;
    0
}

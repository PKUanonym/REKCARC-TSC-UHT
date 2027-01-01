//! Spin-based interior mutability for kernel global data.
//!
//! Historically this project used `UPSafeCell` only in a single-core setting.
//! We keep the name for compatibility, but the implementation is now backed by
//! a real spin mutex so shared kernel state can be protected across harts.

use spin::{Mutex, MutexGuard};

/// Wrap a static data structure inside it so that we are
/// able to access it without any `unsafe`.
///
/// In order to get mutable reference of inner data, call `exclusive_access`.
pub struct UPSafeCell<T> {
    /// inner data
    inner: Mutex<T>,
}

unsafe impl<T> Sync for UPSafeCell<T> {}

/// Guard returned by [`UPSafeCell::exclusive_access`].
pub type UPSafeCellGuard<'a, T> = MutexGuard<'a, T>;

impl<T> UPSafeCell<T> {
    /// Create a new locked cell.
    pub unsafe fn new(value: T) -> Self {
        Self {
            inner: Mutex::new(value),
        }
    }
    /// Lock the cell and return an exclusive guard.
    pub fn exclusive_access(&self) -> UPSafeCellGuard<'_, T> {
        self.inner.lock()
    }
}

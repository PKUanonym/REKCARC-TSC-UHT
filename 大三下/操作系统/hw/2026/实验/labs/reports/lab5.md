# Lab 5 实验报告

## 功能实现
本次实验主要围绕进程内多线程、同步原语以及死锁检测展开：

### 线程抽象与线程系统调用

在进程控制块中维护线程列表与线程资源分配器，为每个线程分配独立的 `tid`、用户栈、TrapContext 和内核栈，实现了 `thread_create`、`gettid`、`waittid`。同时沿用「主线程退出即整个进程退出」的语义，在主线程结束时统一终止并回收该进程管理的所有线程资源。

### 同步原语与相关系统调用
实现了自旋锁 mutex、阻塞式 mutex、semaphore 和 condvar，并补齐了 `mutex_create/lock/unlock`、`semaphore_create/up/down`、`condvar_create/signal/wait` 以及 `sleep` 等接口。这样用户态线程程序就可以完成互斥访问、生产者消费者同步和条件变量等待等典型并发场景。

### 死锁检测
按实验要求新增了 `enable_deadlock_detect` 系统调用，并在进程内分别对 mutex 和 semaphore 维护 `Available / Allocation / Need` 三组资源状态。开启检测后，`mutex_lock` 和 `semaphore_down` 会先检查当前请求是否会把系统带入不安全状态；若会导致潜在死锁，则直接拒绝请求并返回 `-0xDEAD`。在线程退出时，也会同步清理对应线程在死锁检测中的资源记录，避免 `tid` 复用带来脏状态。

## 额外实现

### 基于多核的 OS 内核线程支持
在基础线程模型之上，我进一步把内核改造成了一个可在多核下运行的 SMP 版本。

首先，我把原本只适用于单核环境的 `UPSafeCell` 改成了基于自旋锁的实现，使得内核中的全局共享状态在多个 hart 并发访问以及内核态抢占场景下仍能被安全保护。这样调度器、定时器、进程表、物理内存分配器以及同步原语内部状态都不再依赖「单核 + 不会在内核中被打断」的假设。

其次，我为每个 hart 分别维护独立的 `Processor` 和就绪队列。当前 hart 运行的线程、空闲上下文和调度入口都放在 per-hart 结构中，避免了不同核争用同一份 `current task` 状态。线程创建时会在在线 hart 间进行简单轮转分配，并把 `hart_id` 固定写入线程控制块；调度时每个 hart 只从自己的本地队列中取任务运行。这样虽然没有实现跨核迁移，但可以显著降低「同一线程被两个核同时调度」的风险，也更符合当前实验规模下「先保证正确，再逐步优化」的实现思路。

最后，我补齐了 secondary hart 的启动链。`hart0` 负责完成全局初始化，并通过 SBI 的 HSM 扩展启动其它 hart；其他 hart 在观察到内核初始化完成后，激活共享内核页表、开启时钟中断并进入本地调度循环。与此同时，我在 TrapContext 中增加了内核 hart 信息，并修改 trap 汇编在进入内核时恢复 `tp`，从而保证 syscall、时钟中断和抢占路径都能定位到正确的 per-hart 调度状态。

### 提升多核的 OS 内核性能
我针对多核下最容易产生锁竞争的两个热点做了并行化优化。

#### 物理内存分配并行化
原始实现中只有一个全局物理页分配器，所有 hart 在 `frame_alloc/frame_dealloc` 上都会串行竞争同一把锁。

为此，我将物理页范围在初始化时切分为多个 shard，每个 hart 对应一个本地分配器。分配时优先从当前 hart 的 shard 中申请页帧，只有本地分配器耗尽时才跨 shard 兜底查找；回收时则根据物理页号归属把页面放回对应 shard。这样常见路径下分配与回收都落在本地分配器上，显著降低了多核并发分配的热点锁竞争。

#### easy-fs 中块缓存管理并行化
原始的 easy-fs 只有一个全局 `BLOCK_CACHE_MANAGER`，不同 block 的访问也必须竞争同一把 manager 锁。为了减少互斥范围，我把块缓存管理器按 `block_id` 做了分片：不同 block 会映射到不同 shard 的 manager 上，各自维护独立的缓存队列和替换逻辑；`get_block_cache` 仅锁定目标 shard，`block_cache_sync_all` 则遍历所有 shard 逐个同步。这样在多个核同时访问不同磁盘块时，可以并行命中不同 shard，而不必全部串行经过一个全局缓存管理锁。

这两项优化都尽量保持了外部接口不变，因此上层页表、地址空间和 easy-fs inode 代码基本不需要感知内部并行化策略的变化。

## 简答题
> 在我们的多线程实现中，当主线程（即 0 号线程）退出时，视为整个进程退出， 此时需要结束该进程管理的所有线程并回收其资源。
>
> - 需要回收的资源有哪些？
> - 其他线程的 TaskControlBlock 可能在哪些位置被引用，分别是否需要回收，为什么？

当主线程退出并被视为整个进程退出时，需要回收的不只是主线程本身的资源，而是该进程及其全部线程相关资源。主要包括：

- 每个线程私有资源：`tid`、用户栈、TrapContext 所在页、内核栈、线程上下文以及线程自己的 `TaskControlBlock`；
- 进程共享资源：用户地址空间中的代码/数据页、文件描述符表、子进程关系、进程内的 mutex / semaphore / condvar 等同步对象；
- 全局调度或等待结构中对这些线程的挂接状态，例如就绪队列、定时器等待队列等。

其他线程的 `TaskControlBlock` 可能出现在以下位置：

1. `process_inner.tasks`
   这是进程对线程最直接的拥有关系，必须清空。否则进程退出后仍然保留线程入口，会造成资源泄漏，也会影响 `waittid` 或后续线程 ID 管理。

2. 调度器的就绪队列
   如果某个线程已经进入 ready queue，却在主线程退出时所属进程被销毁，那么这个引用必须移除；否则调度器之后还有可能再次调度一个本应已经终止的线程。

3. 处理器的 `current` 槽位
   当前正在某个 hart 上执行的线程，其 TCB 往往仍被处理器本地状态引用。这里不能在「还没切走内核栈」时立刻销毁，否则会把还在使用中的内核栈和上下文提前释放。所以需要先完成上下文切换，再释放最后引用。这也是实现里会把当前退出线程暂时保留下来的原因。

4. 定时器等待队列
   睡眠中的线程可能挂在全局 timer heap 里。这类引用必须显式移除；否则超时后定时器还有可能错误地把一个已经随进程结束的线程重新唤醒。

5. 同步原语的等待队列
   对于 mutex / semaphore / condvar 这类仅在进程内使用的同步对象，如果整个进程及其同步对象会一起被销毁，那么这些等待队列中的 TCB 引用会随着对象自身释放而消失，通常不需要像全局队列那样逐个单独摘除。

   但如果同步对象是跨进程共享或全局对象，那就必须显式把对应线程从等待队列中清走，否则同样会留下悬空引用。

总而言之，挂在「全局共享结构」里的引用都需要在进程退出时主动清理；而挂在「随进程一起销毁的私有结构」里的引用，可以随着拥有者对象的释放一并回收。

> 对比以下两种 `Mutex` 中的实现，二者有什么区别？这些区别可能会导致什么问题？
>
> ```rust
> impl Mutex for Mutex1 {
>     fn lock(&self) {
>         loop {
>             let mut mutex_inner = self.inner.exclusive_access();
>             if mutex_inner.locked {
>                 mutex_inner.wait_queue.push_back(current_task().unwrap());
>                 drop(mutex_inner);
>                 block_current_and_run_next();
>             } else {
>                 mutex_inner.locked = true;
>                 break;
>             }
>         }
>     }
>
>     fn unlock(&self) {
>         let mut mutex_inner = self.inner.exclusive_access();
>         assert!(mutex_inner.locked);
>         mutex_inner.locked = false;
>         if let Some(waking_task) = mutex_inner.wait_queue.pop_front() {
>             add_task(waking_task);
>         }
>     }
> }
>
> impl Mutex for Mutex2 {
>     fn lock(&self) {
>         let mut mutex_inner = self.inner.exclusive_access();
>         if mutex_inner.locked {
>             mutex_inner.wait_queue.push_back(current_task().unwrap());
>             drop(mutex_inner);
>             block_current_and_run_next();
>         } else {
>             mutex_inner.locked = true;
>         }
>     }
>
>     fn unlock(&self) {
>         let mut mutex_inner = self.inner.exclusive_access();
>         assert!(mutex_inner.locked);
>         if let Some(waking_task) = mutex_inner.wait_queue.pop_front() {
>             add_task(waking_task);
>         } else {
>             mutex_inner.locked = false;
>         }
>     }
> }
> ```

二者最核心的区别在于：`Mutex1` 采用「唤醒后重新竞争锁」的语义，而 `Mutex2` 采用「解锁时直接把锁转交给等待者」的语义。

`Mutex1` 的特点：

- `unlock` 时先把 `locked` 直接置为 `false`，再唤醒一个等待线程；
- 被唤醒线程回到 `lock` 后，需要再次进入 `loop` 检查锁是否真的可用；
- 因此，唤醒并不等于获得锁，线程只是重新获得了一次「参与竞争」的机会。

`Mutex2` 的特点：

- `unlock` 时如果存在等待线程，就不把 `locked` 置为 `false`，而是直接唤醒一个等待者；
- 被唤醒线程从 `block_current_and_run_next` 返回后，会直接继续执行 `lock` 函数并返回，相当于「锁的所有权被显式转交给它」；
- 只有在没有等待线程时，`unlock` 才真正把 `locked` 设为 `false`。

可能导致的问题如下：

- `Mutex1` 的主要问题是效率和公平性。它虽然通常仍然正确，但会造成额外调度开销，并可能让等待线程反复被唤醒又睡回去。
- `Mutex2` 的主要问题是它对语义要求更强：它默认「被唤醒就意味着已经接过锁」。因此它依赖于等待队列、唤醒机制和 `unlock` 逻辑完全匹配，不能出现伪唤醒、重复唤醒或错误清锁。
  一旦这些前提被破坏，被唤醒线程就可能在实际上并未持锁的情况下继续执行，从而直接破坏互斥性。

## 荣誉准则
1. 在完成本次实验的过程（含此前学习的过程）中，我曾分别与 **以下各位** 就（与本次实验相关的）以下方面做过交流，还在代码中对应的位置以注释形式记录了具体的交流对象及内容：

   > 无。

2. 此外，我也参考了 **以下资料** ，还在代码中对应的位置以注释形式记录了具体的参考来源及内容：

   > Google AI 模式。

3. 我独立完成了本次实验除以上方面之外的所有工作，包括代码与文档。 我清楚地知道，从以上方面获得的信息在一定程度上降低了实验难度，可能会影响起评分。

4. 我从未使用过他人的代码，不管是原封不动地复制，还是经过了某些等价转换。 我未曾也不会向他人（含此后各届同学）复制或公开我的实验代码，我有义务妥善保管好它们。 我提交至本实验的评测系统的代码，均无意于破坏或妨碍任何计算机系统的正常运转。 我清楚地知道，以上情况均为本课程纪律所禁止，若违反，对应的实验成绩将按「-100」分计。

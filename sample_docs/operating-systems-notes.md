# Operating Systems — Semester Notes

## Process vs thread

A process is a program in execution with its own address space, program counter, registers, and resources. A thread is the smallest unit of execution scheduled by the CPU. Threads in the same process share the code section, data section, and open files, but each thread has its own stack, registers, and program counter.

Context switching between threads in the same process is usually cheaper than switching between processes because the address space does not need to change. However, threads introduce race conditions and require synchronization.

## Process states

A process typically moves through new, ready, running, waiting, and terminated states. The scheduler selects a ready process to run. A running process can be preempted back to ready, or it can block and enter the waiting state while performing I/O.

## CPU scheduling

- First Come First Served (FCFS): simple but can cause the convoy effect.
- Shortest Job First (SJF): optimal average waiting time for a known burst time, but burst times are usually not known in advance.
- Round Robin: gives each process a fixed time quantum, which improves response time and fairness.
- Priority scheduling: selects the highest-priority ready process; aging prevents starvation.

The turnaround time is completion time minus arrival time. Waiting time is turnaround time minus burst time.

## Synchronization

A critical section is a piece of code that accesses shared data. A correct solution must provide mutual exclusion, progress, and bounded waiting.

A mutex provides mutual exclusion. A semaphore is an integer variable accessed through atomic wait and signal operations. A binary semaphore behaves like a mutex, while a counting semaphore can control access to a pool of resources.

The producer-consumer problem uses a bounded buffer. Producers wait when the buffer is full, and consumers wait when it is empty. Semaphores or condition variables can coordinate them.

## Deadlock

A deadlock requires all four Coffman conditions:

1. Mutual exclusion: at least one resource is held in a non-shareable mode.
2. Hold and wait: a process holds a resource while waiting for another.
3. No preemption: resources cannot be forcibly taken away.
4. Circular wait: a cycle of processes each waiting for a resource held by the next.

Deadlock prevention breaks one of the four conditions. Deadlock avoidance uses safe-state algorithms such as Banker's algorithm. Deadlock detection builds a resource-allocation graph and looks for cycles, then recovers by terminating or rolling back processes.

## Virtual memory and paging

Virtual memory lets a process use more logical address space than physical memory. Pages are fixed-size blocks of virtual memory; frames are fixed-size blocks of physical memory. The page table maps virtual page numbers to physical frame numbers. A translation lookaside buffer (TLB) caches recent translations.

A page fault occurs when a referenced page is not in memory. The operating system loads it from disk. If no free frame exists, a page replacement algorithm evicts a victim page.

- FIFO can suffer Belady's anomaly, where adding frames increases page faults.
- LRU evicts the least recently used page and is generally effective but expensive to implement exactly.
- Optimal replacement evicts the page used farthest in the future; it is a theoretical benchmark, not implementable online.

Thrashing occurs when a process spends more time paging than executing. It can be controlled with working-set models or page-fault-frequency control.

## Fragmentation

Internal fragmentation is wasted space inside an allocated block. External fragmentation is free memory split into small non-contiguous holes. Paging eliminates external fragmentation but can cause internal fragmentation in the last page. Segmentation can cause external fragmentation. Compaction can reduce external fragmentation when relocation is possible.
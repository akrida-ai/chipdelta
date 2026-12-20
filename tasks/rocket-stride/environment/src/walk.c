/* A fixed multi-stream benchmark: four independent pointer chains. Each hop
 * fetches a new record and updates an unsigned aggregate. No OS or interrupts. */
typedef unsigned int u32;
typedef unsigned long u64;
asm(".text\n.globl _start\n_start:\ncsrr a0,mhartid\nli sp,0x80700000\nslli t0,a0,16\nadd sp,sp,t0\nj walk\n");
__attribute__((noreturn)) void walk(u64 id) {
    const volatile u32 *pool=(const volatile u32 *)(0x80100000ul+(id<<20));
    u64 acc=1+id;
    u32 row=0;
    do {
        const volatile u32 *v=pool+16*row;
        row=v[0];
        acc=acc*33+(v[1]^v[3]);
    } while(row!=0xffffffffu);
    asm volatile("fence rw,rw":::"memory");
    *(volatile u64*)(0x10008000ul+8*id)=acc;
    for (;;) asm volatile("nop");
}

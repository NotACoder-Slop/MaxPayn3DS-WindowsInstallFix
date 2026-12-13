#ifndef AUDIT_3DS_H
#define AUDIT_3DS_H
#include <stdint.h>
#include <stdlib.h>
#include <stdbool.h>
typedef uint64_t u64;
#define SYSCLOCK_ARM11 268123480
static inline void*linearAlloc(size_t n){return malloc(n);}
static inline void linearFree(void*p){free(p);}
static inline void GSPGPU_FlushDataCache(void*p,size_t n){(void)p;(void)n;}
static inline u64 svcGetSystemTick(void){return 0;}
#endif

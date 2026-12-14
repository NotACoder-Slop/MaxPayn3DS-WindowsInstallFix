#ifndef MP_WEAPON_TIMING_H
#define MP_WEAPON_TIMING_H
#include <math.h>
#include <stdbool.h>

// Keep a single input edge while the current action owns the animation.
// The outgoing clip may spend its round on a later frame, so check the
// magazine only when the request can actually start.
static inline bool reload_requested(int *pending,int equipped,bool pressed,bool available,
                                    bool busy,bool reloading){
    if(!available || equipped<0 || reloading){*pending=-1;return false;}
    if(*pending!=equipped)*pending=-1;
    if(pressed)*pending=equipped;
    if(*pending<0 || busy)return false;
    *pending=-1;
    return true;
}
// Weapon attributes define how much player fire timing resists slow motion.
// World simulation, NPC weapons and locomotion keep their own scaled clocks.
static inline float weapon_time_step(float world,float real,float resistance){
    return world+fmaxf(0,real-world)*resistance;
}
// Return only this frame's overrun, never accumulated time spent idle.
static inline float weapon_cooldown_step(float *remaining,float dt){
    float late=*remaining>0?fmaxf(0,dt-*remaining):0;
    *remaining=fmaxf(0,*remaining-dt);
    return late;
}
static inline float weapon_cooldown_start(float *remaining,float interval,float late){
    late=fminf(late,interval);
    *remaining=interval-late;
    return late;
}
#endif

#ifndef MP_PARTICLE_TRACK_H
#define MP_PARTICLE_TRACK_H
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// RGB and opacity have independent, evenly spaced keys in the RPS template.
typedef struct {
    uint8_t colors,opacities;
    uint8_t rgb[16][3],alpha[32];
} ParticleTint;
_Static_assert(sizeof(ParticleTint)==82,"FXA1 tint layout");
typedef struct {
    ParticleTint *tint;
    uint16_t *offsets,*frames;
} ParticleTracks;

static inline void particle_tracks_close(ParticleTracks *tracks){
    free(tracks->tint);
    free(tracks->offsets);
    free(tracks->frames);
    *tracks=(ParticleTracks){0};
}

static inline bool particle_tracks_read(FILE *file,ParticleTracks *tracks,unsigned layers,
                                        unsigned sequences,unsigned pages){
    char tag[4];uint32_t total;
    size_t n=fread(tag,1,4,file);
    if(!n)return feof(file) && !ferror(file); // legacy, tint already baked into each frame
    if(n!=4 || memcmp(tag,"FXA1",4) || fread(&total,sizeof total,1,file)!=1 ||
       !total || total>UINT16_MAX || total<sequences)return false;
    ParticleTracks t={calloc(layers,sizeof *t.tint),calloc(sequences+1,sizeof *t.offsets),
                      calloc(total,sizeof *t.frames)};
    bool ok=t.tint && t.offsets && t.frames && fread(t.tint,sizeof *t.tint,layers,file)==layers &&
        fread(t.offsets,sizeof *t.offsets,sequences+1,file)==sequences+1 &&
        fread(t.frames,sizeof *t.frames,total,file)==total && fgetc(file)==EOF && !ferror(file) &&
        !t.offsets[0] && t.offsets[sequences]==total;
    for(unsigned i=0;ok && i<layers;i++)
        ok=t.tint[i].colors && t.tint[i].colors<=16 && t.tint[i].opacities && t.tint[i].opacities<=32;
    for(unsigned i=0;ok && i<sequences;i++)ok=t.offsets[i]<t.offsets[i+1];
    for(unsigned i=0;ok && i<total;i++)ok=t.frames[i]<64*pages;
    if(!ok){particle_tracks_close(&t);return false;}
    *tracks=t;
    return true;
}

// Some flashes start at zero size and end at zero opacity in under 20 ms.
// If the next render would already be past the peak, expose the midpoint
// immediately. Otherwise the normal step will reach the rising part.
static inline float particle_first_step(float life,float dt,bool immediate){
    if(dt>=life || (immediate && dt>=life*.5f))return life*.5f;
    return immediate?0:dt;
}

// The same variant plays from birth to death. Clamp a rounded last sample
// at its own boundary so it cannot pick up the first frame of another sprite.
static inline unsigned particle_frame(const ParticleTracks *tracks,unsigned variant,float t){
    unsigned first=tracks->offsets[variant],length=tracks->offsets[variant+1]-first;
    unsigned index=(unsigned)(t*length);
    return tracks->frames[first+(index<length?index:length-1)];
}
static inline uint8_t particle_channel(uint8_t a,uint8_t b,float mix){
    return (uint8_t)(a+(b-a)*mix+.5f);
}
static inline uint32_t particle_tint(const ParticleTint *curve,float t){
    float key=t*(curve->colors-1);
    unsigned i=(unsigned)key,j=i+1<curve->colors?i+1:i;
    float mix=key-i;
    const uint8_t *a=curve->rgb[i],*b=curve->rgb[j];
    key=t*(curve->opacities-1);
    i=(unsigned)key;j=i+1<curve->opacities?i+1:i;
    return particle_channel(a[0],b[0],mix) |
        ((uint32_t)particle_channel(a[1],b[1],mix)<<8) |
        ((uint32_t)particle_channel(a[2],b[2],mix)<<16) |
        ((uint32_t)particle_channel(curve->alpha[i],curve->alpha[j],key-i)<<24);
}
#endif

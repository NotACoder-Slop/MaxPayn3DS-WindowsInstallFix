#ifndef MP_COMIC_PANELS_H
#define MP_COMIC_PANELS_H

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { PAGE_WIDTH=400, PAGE_HEIGHT=240, MAX_PANELS=5, FADE_KEYS=8 };
typedef struct { uint16_t ms,level; } ComicKey;
typedef struct { uint16_t count; ComicKey keys[FADE_KEYS]; } ComicFade;
typedef struct {
    uint16_t left,top,right,bottom;
    ComicFade fade;
    unsigned brightness;
} ComicPanel;
typedef struct {
    uint16_t count;
    ComicFade background;
    ComicPanel panels[MAX_PANELS];
} ComicPage;

static inline bool comic_read_fade(FILE *file,ComicFade *fade){
    if(fread(&fade->count,2,1,file)!=1 || !fade->count || fade->count>FADE_KEYS ||
       fread(fade->keys,4,fade->count,file)!=fade->count || fade->keys[0].ms)return false;
    for(unsigned i=0;i<fade->count;i++)
        if(fade->keys[i].level>255 || (i && fade->keys[i].ms<=fade->keys[i-1].ms))return false;
    return fade->keys[fade->count-1].level==255;
}

static inline bool comic_read_panels(FILE *file,ComicPage *page){
    char magic[4];
    if(fread(magic,1,4,file)!=4 || memcmp(magic,"GNP1",4) ||
       fread(&page->count,2,1,file)!=1 || !page->count || page->count>MAX_PANELS ||
       !comic_read_fade(file,&page->background))return false;
    unsigned area=0;
    for(unsigned i=0;i<page->count;i++){
        ComicPanel *p=page->panels+i;
        uint16_t rect[4];
        if(fread(rect,2,4,file)!=4 || rect[0]>=rect[2] || rect[2]>PAGE_WIDTH ||
           rect[1]>=rect[3] || rect[3]>PAGE_HEIGHT || !comic_read_fade(file,&p->fade))return false;
        p->left=rect[0];p->top=rect[1];p->right=rect[2];p->bottom=rect[3];
        for(unsigned j=0;j<i;j++){
            const ComicPanel *q=page->panels+j;
            if(p->left<q->right && p->right>q->left && p->top<q->bottom && p->bottom>q->top)return false;
        }
        area+=(p->right-p->left)*(p->bottom-p->top);
    }
    return area==PAGE_WIDTH*PAGE_HEIGHT && fgetc(file)==EOF && !ferror(file);
}

static inline unsigned comic_level(const ComicFade *fade,unsigned ms){
    for(unsigned i=1;i<fade->count;i++){
        const ComicKey *a=fade->keys+i-1,*b=a+1;
        if(ms<b->ms)return (a->level*(b->ms-ms)+b->level*(ms-a->ms))/(b->ms-a->ms);
    }
    return 255;
}

static inline bool comic_advance(ComicPage *page,unsigned ms,bool *dirty){
    bool pending=false;
    unsigned background=comic_level(&page->background,ms);
    for(unsigned i=0;i<page->count;i++){
        ComicPanel *p=page->panels+i;
        unsigned value=background*comic_level(&p->fade,ms);
        unsigned brightness=(value*32+32512)/65025;
        if(brightness!=p->brightness)*dirty=true;
        p->brightness=brightness;
        if(value<65025)pending=true;
    }
    return pending;
}

// RGB565 columns run bottom to top. Clip in the displayed viewport so a
// zoomed, panned page follows the same timeline as its overview.
static inline void comic_shade(uint16_t *screen,const ComicPage *page,int scale,int x,int y){
    for(unsigned i=0;i<page->count;i++){
        const ComicPanel *p=page->panels+i;
        if(p->brightness==32)continue;
        int left=p->left*scale-x,right=p->right*scale-x;
        int top=p->top*scale-y,bottom=p->bottom*scale-y;
        if(left<0)left=0;
        if(top<0)top=0;
        if(right>PAGE_WIDTH)right=PAGE_WIDTH;
        if(bottom>PAGE_HEIGHT)bottom=PAGE_HEIGHT;
        if(left>=right || top>=bottom)continue;
        for(int column=left;column<right;column++){
            uint16_t *pixel=screen+column*PAGE_HEIGHT+PAGE_HEIGHT-bottom;
            if(!p->brightness){memset(pixel,0,(bottom-top)*2);continue;}
            for(int j=top;j<bottom;j++,pixel++){
                // Separate G from R/B for one multiply and round per pixel.
                uint32_t mask=0x07e0f81fu;
                uint32_t v=(*pixel|((uint32_t)*pixel<<16))&mask;
                v=((v*p->brightness+0x02008010u)>>5)&mask;
                *pixel=(uint16_t)(v|(v>>16));
            }
        }
    }
}
#endif

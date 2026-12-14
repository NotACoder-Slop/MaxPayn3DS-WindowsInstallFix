#include "campaign_file.h"
#include "comic.h"
#include "comic_panels.h"
#include "ui.h"
#include "audio_bank.h"
#include <3ds.h>
#include <stdlib.h>
#include <string.h>

enum { CHANNEL=3, BUFFERS=3, SAMPLES=2048, RATE=22050, PAGE_BYTES=2*PAGE_WIDTH*PAGE_HEIGHT };
typedef struct {
    FILE *file;
    int16_t *pcm;
    ndspWaveBuf wave[BUFFERS];
    unsigned next,queued,start[BUFFERS];
} Narration;

static void fill_audio(Narration *voice) {
    while (voice->file && !feof(voice->file) && !ferror(voice->file)) {
        unsigned i=voice->next;
        ndspWaveBuf *wave=&voice->wave[i];
        if (wave->status==NDSP_WBUF_QUEUED || wave->status==NDSP_WBUF_PLAYING) break;
        int16_t *samples=voice->pcm+i*SAMPLES;
        size_t count=fread(samples,sizeof(*samples),SAMPLES,voice->file);
        if (!count) break;
        DSP_FlushDataCache(samples,count*sizeof(*samples));
        *wave=(ndspWaveBuf){.data_pcm16=samples,.nsamples=count};
        voice->start[i]=voice->queued;
        voice->queued+=count;
        ndspChnWaveBufAdd(CHANNEL,wave);
        voice->next=(i+1)%BUFFERS;
    }
}

static unsigned page_time(const Narration *voice,u64 begin,unsigned previous){
    if(voice->file && voice->queued){
        unsigned played=voice->queued;
        unsigned sequence=ndspChnGetWaveBufSeq(CHANNEL);
        for(unsigned i=0;i<BUFFERS;i++){
            const ndspWaveBuf *wave=voice->wave+i;
            unsigned status=wave->status;
            if(status!=NDSP_WBUF_PLAYING && status!=NDSP_WBUF_QUEUED)continue;
            unsigned at=voice->start[i];
            if(status==NDSP_WBUF_PLAYING && wave->sequence_id==sequence){
                unsigned pos=ndspChnGetSamplePos(CHANNEL);
                if(pos<=wave->nsamples && sequence==ndspChnGetWaveBufSeq(CHANNEL))at+=pos;
            }
            if(at<played)played=at;
        }
        // A refill can briefly leave only queued buffers. Do not jump ahead
        // of the dialogue on slow SD reads or immediately after a zoom.
        if(played<voice->queued || (!feof(voice->file) && !ferror(voice->file))){
            unsigned ms=(u64)played*1000/RATE;
            return ms>previous?ms:previous;
        }
    }
    // Title cards have no narration. Keep them playable without a DSP too.
    unsigned ms=(svcGetSystemTick()-begin)*1000/SYSCLOCK_ARM11;
    return ms>previous?ms:previous;
}

static bool show_page(FILE *file) {
    return fread(gfxGetFramebuffer(GFX_TOP,GFX_LEFT,NULL,NULL),2,PAGE_WIDTH*PAGE_HEIGHT,file)==PAGE_WIDTH*PAGE_HEIGHT;
}
static void show_zoom(const uint16_t *pixels,int x,int y) {
    uint16_t *screen=(uint16_t *)gfxGetFramebuffer(GFX_TOP,GFX_LEFT,NULL,NULL);
    // Both assets store pixels in bottom-up columns, just like the 3DS LCD.
    const uint16_t *first=pixels+x*(2*PAGE_HEIGHT)+PAGE_HEIGHT-y;
    for(unsigned column=0;column<PAGE_WIDTH;column++)
        memcpy(screen+column*PAGE_HEIGHT,first+column*(2*PAGE_HEIGHT),PAGE_HEIGHT*2);
}
static int pan(int position,int change,int end) {
    position+=change;
    return position<0?0:position>end?end:position;
}

static FILE *page_asset(const char *folder,const char *name) {
    char path[144];
    snprintf(path,sizeof path,"%s/%s.565",folder,name);
    return campaign_file(path);
}

static bool read_pages(unsigned first,unsigned last,const char *const *names,FILE *journal) {
    gfxSetScreenFormat(GFX_TOP,GSP_RGB565_OES);
    bool audio=R_SUCCEEDED(ndspInit());
    Narration voice={0};
    if (audio) {
        voice.pcm=linearAlloc(BUFFERS*SAMPLES*sizeof(*voice.pcm));
        ndspChnReset(CHANNEL);
        ndspChnSetFormat(CHANNEL,NDSP_FORMAT_MONO_PCM16);
        ndspChnSetRate(CHANNEL,RATE);
        float gain=.85f*ui_settings.volume/4.f,mix[12]={gain,gain};
        ndspChnSetMix(CHANNEL,mix);
    }
    bool ok=true,closed=false;
    gfxSet3D(false);
    for (unsigned page=first;page<=last && !closed;page++) {
        char path[144];
        if(names) {
            const char *name=names[page];
            if(strlen(name)>50 || strspn(name,"abcdefghijklmnopqrstuvwxyz0123456789_-")!=strlen(name)){ok=false;break;}
            snprintf(path,sizeof path,"pages/%s.565",name);
        } else snprintf(path,sizeof path,"romfs:/page%u.565",page);
        FILE *image=names?campaign_file(path):fopen(path,"rb");
        ok=image && show_page(image);
        if (image) fclose(image);
        if (!ok) break;
        char layout[96];
        if(names)snprintf(layout,sizeof layout,"pages/%s.pan",names[page]);
        else snprintf(layout,sizeof layout,"pages/p1l0a_%03u.pan",page);
        ComicPage panels={0};
        FILE *timeline=campaign_file(layout);
        uint16_t *base=NULL;
        if(timeline){
            if(comic_read_panels(timeline,&panels)){
                base=malloc(PAGE_BYTES);
                if(base)memcpy(base,gfxGetFramebuffer(GFX_TOP,GFX_LEFT,NULL,NULL),PAGE_BYTES);
            }
            fclose(timeline);
        }
        // A missing legacy timeline or low memory falls back to the full page.
        if(!base)panels.count=0;
        bool dirty=true,opening=true;
        bool revealing=comic_advance(&panels,0,&dirty);
        FILE *zoom=names?page_asset("pages-zoom",names[page]):NULL;
        uint16_t *pixels=NULL;
        int x=0,y=0;
        ComicView view=zoom?COMIC_ZOOM_AVAILABLE:COMIC_PAGE;
        if (voice.pcm) {
            strcpy(strrchr(path,'.'),".pcm");
            voice.file=names?bank_voice_file(path):fopen(path,"rb");
            voice.next=voice.queued=0;
            for (unsigned i=0;i<BUFFERS;i++) voice.wave[i]=(ndspWaveBuf){0};
            fill_audio(&voice);
        }
        u64 begin=svcGetSystemTick();
        unsigned ms=0;
        ui_comic(page==last,first==last,view,revealing);
        if (journal) {fprintf(journal,"COMIC page=%u voice=%u panels=%u\n",page,voice.file!=NULL,panels.count);fflush(journal);}
        while (ok) {
            if (!aptMainLoop()) {closed=true;break;}
            fill_audio(&voice);bank_tick();
            if(dirty){
                bool enlarged=view==COMIC_ZOOM;
                uint16_t *screen=(uint16_t *)gfxGetFramebuffer(GFX_TOP,GFX_LEFT,NULL,NULL);
                if(enlarged)show_zoom(pixels,x,y);
                else if(base)memcpy(screen,base,PAGE_BYTES);
                else if(!opening){
                    FILE *original=page_asset("pages",names[page]);
                    ok=original && show_page(original);
                    if(original)fclose(original);
                    if(!ok)break;
                }
                if(revealing)comic_shade(screen,&panels,enlarged?2:1,enlarged?x:0,enlarged?y:0);
                gfxFlushBuffers();gfxScreenSwapBuffers(GFX_TOP,false);
                dirty=opening=false;
            }
            gspWaitForVBlank();
            hidScanInput();
            u32 down=hidKeysDown();
            if(down&KEY_TOUCH) {
                touchPosition tap;hidTouchRead(&tap);
                if(tap.px>=10 && tap.px<310 && tap.py>=128 && tap.py<168) down|=KEY_A;
                if(tap.px>=10 && tap.px<310 && tap.py>=180 && tap.py<220) down|=KEY_B;
                if(zoom && tap.py>=223)down|=KEY_X;
            }
            if(down&KEY_B){closed=true;break;}
            bool was_revealing=revealing;
            ComicView previous=view;
            if(zoom && (down&KEY_X)){
                if(!pixels){
                    const size_t count=4*PAGE_WIDTH*PAGE_HEIGHT;
                    pixels=malloc(count*sizeof(*pixels));
                    if(!pixels || fread(pixels,sizeof(*pixels),count,zoom)!=count){
                        free(pixels);pixels=NULL;
                        fclose(zoom);zoom=NULL;
                    }
                }
                if(view==COMIC_ZOOM)view=COMIC_ZOOM_AVAILABLE;
                else view=pixels?COMIC_ZOOM:COMIC_PAGE;
                if(pixels)dirty=true;
                down&=~KEY_A;
            }else if(view==COMIC_ZOOM){
                u32 held=hidKeysHeld();
                int nx=pan(x,6*(!!(held&KEY_DRIGHT)-!!(held&KEY_DLEFT)),PAGE_WIDTH);
                int ny=pan(y,6*(!!(held&KEY_DDOWN)-!!(held&KEY_DUP)),PAGE_HEIGHT);
                if(nx!=x || ny!=y){
                    x=nx;y=ny;dirty=true;
                }
            }
            if(down&KEY_A){
                if(!revealing)break;
                revealing=false;dirty=true;
            }else if(revealing){
                ms=page_time(&voice,begin,ms);
                revealing=comic_advance(&panels,ms,&dirty);
            }
            if(previous!=view || was_revealing!=revealing)
                ui_comic(page==last,first==last,view,revealing);
        }
        if (zoom) fclose(zoom);
        free(base);
        free(pixels);
        if (audio) ndspChnWaveBufClear(CHANNEL);
        if (voice.file) {fclose(voice.file);voice.file=NULL;}
        if (!ok) break;
    }
    if (audio) ndspExit();
    if (voice.pcm) linearFree(voice.pcm);
    return ok;
}

bool comic_read(unsigned first,unsigned last,FILE *journal) {return read_pages(first,last,NULL,journal);}
bool comic_campaign(const char *const *names,unsigned count,FILE *journal) {
    return !count || read_pages(0,count-1,names,journal);
}

#include "../source/native/presentation.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

FILE *campaign_file(const char *name){
    assert(!strcmp(name,"stages.idx"));
    FILE *f=tmpfile();
    assert(f);
    unsigned count=1;
    struct {char stage[32],chapter[64];uint32_t enabled,color;float near,far;} row={.stage="test"};
    assert(fwrite("MPSI",4,1,f)==1 && fwrite(&count,sizeof count,1,f)==1 && fwrite(&row,sizeof row,1,f)==1);
    rewind(f);
    return f;
}
static void wide(const char *value,const char *seconds){
    const char *args[]={value,seconds};
    presentation_event("gm_enablewidescreen",args,2,false);
}
int main(void){
    char chapter[64];
    for(unsigned hz=20;hz<=60;hz+=10){
        assert(presentation_open("test",chapter));
        assert(presentation_bar_pixels()==0);
        wide("true",".5");
        for(unsigned i=0;i<hz/2;i++)presentation_tick(1.f/hz);
        assert(presentation_bar_pixels()==30);
        wide("0",".5");
        presentation_tick(.25f);
        assert(presentation_bar_pixels()==15);
        Presentation saved=presentation_snapshot();
        wide("0","0");
        presentation_restore(saved,false);
        assert(presentation_bar_pixels()==15);
        wide("1","0.25");
        presentation_tick(.125f);
        assert(presentation_bar_pixels()==23);
    }
    presentation_restore((Presentation){0},true);
    assert(presentation_bar_pixels()==30);
    assert(presentation_open("test",chapter) && presentation_bar_pixels()==0);
    puts("Retail widescreen timing, interrupted fades and old checkpoints passed");
}

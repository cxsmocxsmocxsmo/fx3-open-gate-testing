#include "dummy_menu.h"
extern u32 backend_busy(void),backend_fault(void),backend_failed(void),backend_success(void),backend_phase(void),backend_mode(void),backend_can_change(void),backend_can_action(u32),backend_request(u32),backend_action(u32);
extern u32 backend_ready(void);
extern u32 backend_applied(void),backend_warm_stock(void),backend_refusal(void);
static struct og_state g;
API void og_check_publish(u32 bit){(void)bit;__atomic_store_n(&g.values[3],1,__ATOMIC_RELEASE);__atomic_add_fetch(&g.revision,1,__ATOMIC_ACQ_REL);}
API void og_backend_publish(u32 value,u32 result){if(value<=1){__atomic_store_n(&g.values[0],value,__ATOMIC_RELEASE);__atomic_add_fetch(&g.revision,1,__ATOMIC_ACQ_REL);}__atomic_store_n(&g.last_result,result,__ATOMIC_RELEASE);}
API u32 og_current_value(u32 row){return row<OG_ROWS?__atomic_load_n(&g.values[row],__ATOMIC_ACQUIRE):0;}
API void og_reset(void){g.version=1;for(u32 i=0;i<OG_ROWS;i++)g.values[i]=0;g.picker_open=g.picker_row=g.pending=g.recording=g.callbacks=g.revision=g.last_result=0;}
API const struct og_state *og_snapshot(void){return &g;}
static const char *status(void){if(backend_busy()){u32 p=backend_phase();return p==0x820?"Switching to Photo":p==0x840?"Returning to Movie":(p==0x880||p==0x881)?"Checking Movie buffer capacity":p>=0x500&&p<0x600?"Applying profile - do not operate":"NOT READY - close MENU";}if(backend_fault()||backend_failed())return "FAILED - collect before cold boot";if(backend_refusal())return "Request refused - collect";if(backend_applied()==1)return backend_ready()?"READY - Open Gate 3.8K":"NOT READY - do not REC";return backend_ready()?"READY - native 16:9":"Off - select On from Movie";}
API const char *og_row_label(u32 row){return row==0?"Open Gate 3.8K":row==1?"Live status":row==2?"Detected system mode":row==3?"Recover V12 card journal":row==4?"Required Movie settings":"";}
API u32 og_count(u32 row){return row<OG_ROWS?(row==0||row==3?2:1):0;}
API const char *og_choice_label(u32 row,u32 c){if(row>=OG_ROWS||c>=og_count(row))return "";if(row==0)return c?"On":"Off";if(row==1)return status();if(row==2){u32 m=backend_mode();return m==2?"Photo":m==3?"Movie":m==4?"Playback / USB":"Other";}if(row==3)return c?(og_current_value(3)?"Recovered":"Read saved log"):"Not read";return "S-I 4K / 23.98 / Proxy SS Off";}
API const char *og_value_label(u32 row){return og_choice_label(row,og_current_value(row));}
API u32 og_begin(u32 row){if(row!=0&&row!=3)return OG_UNSUPPORTED;if(g.picker_open||!(row==0?backend_can_change():backend_can_action(row)))return OG_BUSY;g.picker_row=row;g.pending=og_current_value(row);g.picker_open=1;return OG_OK;}
API u32 og_choose(u32 c){if(!g.picker_open)return OG_NOT_OPEN;if(c>=og_count(g.picker_row))return OG_BAD_CHOICE;g.pending=c;return OG_OK;}
API u32 og_commit(void){if(!g.picker_open)return OG_NOT_OPEN;if(g.picker_row==0){if(g.pending!=og_current_value(0)&&!backend_request(g.pending))return OG_BUSY;}else if(g.pending==1&&!backend_action(3))return OG_BUSY;g.picker_open=0;return OG_OK;}
API u32 og_back(void){if(!g.picker_open)return OG_NOT_OPEN;g.picker_open=0;return OG_OK;}
API void og_set_recording(u32 v){g.recording=v!=0;}API u32 og_can_restore(void){return !g.picker_open&&!g.callbacks&&!backend_busy();}

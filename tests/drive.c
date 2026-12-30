/* Line-command driver around jni/psxlink.c for headless tests with the real game. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <jni.h>
int __android_log_vprint(int p, const char *t, const char *f, va_list ap){ if (getenv("VERBOSE")) { fprintf(stderr,"[%s] ",t); vfprintf(stderr,f,ap); fputc('\n',stderr);} return 0; }
int __android_log_print(int p, const char *t, const char *f, ...){ va_list ap; va_start(ap,f); __android_log_vprint(p,t,f,ap); va_end(ap); return 0; }
#include "../app/jni/psxlink.c"
typedef struct { int len; void *data; } Arr;
typedef struct { void *p; jlong cap; } Buf;
static const char* JNICALL gsu(JNIEnv*e,jstring s,jboolean*c){ return (const char*)s; }
static void JNICALL rsu(JNIEnv*e,jstring s,const char*c){}
static void* JNICALL gdba(JNIEnv*e,jobject b){ return ((Buf*)b)->p; }
static jlong JNICALL gdbc(JNIEnv*e,jobject b){ return ((Buf*)b)->cap; }
static void JNICALL siar(JNIEnv*e,jintArray a,jsize s,jsize n,const jint*v){ memcpy((jint*)((Arr*)a)->data+s,v,n*4); }
static void JNICALL giar(JNIEnv*e,jintArray a,jsize s,jsize n,jint*v){ memcpy(v,(jint*)((Arr*)a)->data+s,n*4); }
static jsize JNICALL gal(JNIEnv*e,jarray a){ return ((Arr*)a)->len; }
static jshort* JNICALL gsae(JNIEnv*e,jshortArray a,jboolean*c){ return ((Arr*)a)->data; }
static void JNICALL rsae(JNIEnv*e,jshortArray a,jshort*p,jint m){}
static jbyteArray JNICALL nba(JNIEnv*e,jsize n){ static Arr a; static char buf[1<<23]; if(n>(jsize)sizeof buf)return NULL; a.len=n; a.data=buf; return (jbyteArray)&a; }   /* 8 MB: a save state is ~4.4 MB */
static void JNICALL sbar(JNIEnv*e,jbyteArray a,jsize s,jsize n,const jbyte*v){ memcpy((jbyte*)((Arr*)a)->data+s,v,n); }
static void JNICALL gbar(JNIEnv*e,jbyteArray a,jsize s,jsize n,jbyte*v){ memcpy(v,(jbyte*)((Arr*)a)->data+s,n); }
static jstring JNICALL nsu(JNIEnv*e,const char*s){ static char b[16384]; snprintf(b,sizeof b,"%s",s); return (jstring)b; }
static uint16_t fb[2048*1024]; static short au[16384];
int main(void) {
   struct JNINativeInterface_ fn; memset(&fn,0,sizeof fn);
   fn.GetStringUTFChars=gsu; fn.ReleaseStringUTFChars=rsu; fn.GetDirectBufferAddress=gdba; fn.GetDirectBufferCapacity=gdbc;
   fn.SetIntArrayRegion=siar; fn.GetIntArrayRegion=giar; fn.GetArrayLength=gal; fn.GetShortArrayElements=gsae;
   fn.ReleaseShortArrayElements=rsae; fn.NewByteArray=nba; fn.SetByteArrayRegion=sbar; fn.GetByteArrayRegion=gbar; fn.NewStringUTF=nsu;
   const struct JNINativeInterface_ *envp=&fn; JNIEnv *e=(JNIEnv*)&envp; jclass c=NULL;
   char line[8192], a1[4096], a2[4096]; Buf b={fb,sizeof fb}; jint seqv=0; Arr seq={1,&seqv}; Arr aa={16384,au};
   setvbuf(stdout,NULL,_IOLBF,0);
   while (fgets(line,sizeof line,stdin)) {
      char cmd[32]={0}; long x=0,y=0,z=0,w=0; a1[0]=a2[0]=0;
      sscanf(line,"%31s",cmd);
      if (!strcmp(cmd,"init")) { sscanf(line,"%*s %s %s",a1,a2); J(init)(e,c,(jstring)a1,(jstring)a2); puts("ok"); }
      else if (!strcmp(cmd,"var")) { sscanf(line,"%*s %s %s",a1,a2); J(setVariable)(e,c,(jstring)a1,(jstring)a2); puts("ok"); }
      else if (!strcmp(cmd,"load")) { sscanf(line,"%*s %s %s %ld",a1,a2,&x); printf("%d %s\n", J(loadGame)(e,c,(jstring)a1,(jstring)a2,(jint)x), CdromId); }
      else if (!strcmp(cmd,"run")) { sscanf(line,"%*s %ld",&x); for(long i=0;i<x;i++){ J(runFrame)(e,c); J(readAudio)(e,c,(jshortArray)&aa);} puts("ok"); }
      else if (!strcmp(cmd,"btn")) { sscanf(line,"%*s %lx",&x); J(setButtons)(e,c,0,(jint)x); puts("ok"); }
      else if (!strcmp(cmd,"axes")) { sscanf(line,"%*s %ld %ld %ld %ld",&x,&y,&z,&w); J(setAxes)(e,c,0,x,y,z,w); puts("ok"); }
      else if (!strcmp(cmd,"analog")) { sscanf(line,"%*s %ld",&x); J(setAnalogMode)(e,c,(jboolean)x); puts("ok"); }
      else if (!strcmp(cmd,"stickdpad")) { sscanf(line,"%*s %ld",&x); J(setStickDpad)(e,c,(jboolean)x,13000); puts("ok"); }
      else if (!strcmp(cmd,"cheat")) { char *p=strchr(line,' '); p=p?p+1:line; long en=0; int i=0; sscanf(p,"%d %ld %[^\n]",&i,&en,a1); J(setCheat)(e,c,i,(jboolean)en,(jstring)a1); puts("ok"); }
      else if (!strcmp(cmd,"diag")) { const char *r=(const char*)J(diagnostics)(e,c); fputs(r,stdout); puts("<<end>>"); }
      else if (!strcmp(cmd,"write")) { char hx[512] = ""; sscanf(line,"%*s %lx %511s",&x,hx); int n = (int)strlen(hx) / 2; uint8_t *q = ram_ptr((uint32_t)x, (uint32_t)n); if (q) for (int i = 0; i < n; i++) { unsigned v; sscanf(hx + i * 2, "%2x", &v); q[i] = (uint8_t)v; } puts(q ? "ok" : "-1"); }
    else if (!strcmp(cmd,"spell")) { sscanf(line,"%*s %ld",&x); J(castSpell)(e,c,(jint)x); puts("ok"); }
    else if (!strcmp(cmd,"relicgot")) { printf("%d\n", (int)J(relicGot)(e,c)); }
    else if (!strcmp(cmd,"spellstate")) { printf("%d\n", (int)J(spellState)(e,c)); fflush(stdout); }
    else if (!strcmp(cmd,"borders")) { sscanf(line,"%*s %ld",&x); J(setWideBorders)(e,c,(jint)x); puts("ok"); }   /* 0 black, 1 the bronze line, 2 the game's graphics */
    else if (!strcmp(cmd,"borderart")) { static char pic[1<<17]; Arr pa={0,pic}; FILE *f; sscanf(line,"%*s %ld %s",&x,a1); if ((f=fopen(a1,"rb"))) { pa.len=(int)fread(pic,1,sizeof pic,f); fclose(f); } J(setBorderArt)(e,c,(jint)x,f?(jbyteArray)&pa:NULL); printf("%d\n", pa.len); }   /* borderart 1|2 FILE; no file: none */
else if (!strcmp(cmd,"framed")) { sscanf(line,"%*s %ld",&x); J(setWideFramed)(e,c,(jboolean)x); puts("ok"); }
else if (!strcmp(cmd,"rewind")) { sscanf(line,"%*s %ld %ld %ld",&x,&y,&z); J(rewind)(e,c,(jboolean)x,(jint)y,(jint)z); puts("ok"); }
else if (!strcmp(cmd,"rwhold")) { sscanf(line,"%*s %ld",&x); J(rewindHold)(e,c,(jboolean)x); puts("ok"); }
else if (!strcmp(cmd,"rwinfo")) { static jint ri[10]; static Arr ra_; ra_.data=ri; ra_.len=10; J(rewindInfo)(e,c,(jintArray)&ra_); for(int i=0;i<10;i++) printf("%d ",ri[i]); puts(""); }
else if (!strcmp(cmd,"wide")) { sscanf(line,"%*s %ld %ld",&x,&y); J(setWide)(e,c,(jint)x,(jboolean)y); printf("%d\n",J(wideState)(e,c)); }
else if (!strcmp(cmd,"fx")) { sscanf(line,"%*s %ld",&x); J(setFx)(e,c,(jboolean)x); puts("ok"); }
else if (!strcmp(cmd,"fxshot")) { static uint8_t fxb[FX_HEAD + 512 * 240 * 4]; sscanf(line,"%*s %s",a1); jobject was = NULL; (void)was; pthread_mutex_lock(&g_fb_lock); int n = 0; if (g_fx_ok) { const int32_t *hd = (const int32_t *)g_fx; n = FX_HEAD + hd[1] * hd[2] * 4; memcpy(fxb, g_fx, n); } pthread_mutex_unlock(&g_fb_lock); if (n) { FILE *f = fopen(a1,"wb"); fwrite(fxb,1,n,f); fclose(f); } printf("%d\n", n); }
else if (!strcmp(cmd,"aspect")) { printf("%.4f\n",J(aspect)(e,c)); }
      else if (!strcmp(cmd,"clearcheats")) { J(clearCheats)(e,c); puts("ok"); }
      else if (!strcmp(cmd,"read")) { sscanf(line,"%*s %lx %ld",&x,&y); Arr *r=(Arr*)J(readRam)(e,c,(jint)x,(jint)y); if(!r){puts("-1");continue;} char *hx=malloc(2*y+2); for(long i=0;i<y;i++) { unsigned char v=((unsigned char*)r->data)[i]; hx[2*i]="0123456789abcdef"[v>>4]; hx[2*i+1]="0123456789abcdef"[v&15]; } hx[2*y]='\n'; fwrite(hx,1,2*y+1,stdout); free(hx); }
      else if (!strcmp(cmd,"save")) { sscanf(line,"%*s %s",a1); printf("%d\n",J(saveState)(e,c,(jstring)a1)); }
      else if (!strcmp(cmd,"loadstate")) { sscanf(line,"%*s %s",a1); printf("%d\n",J(loadState)(e,c,(jstring)a1)); }
      else if (!strcmp(cmd,"shot")) { sscanf(line,"%*s %s",a1); jint wh=J(copyFrame)(e,c,(jobject)&b,-1,(jintArray)&seq); int W=wh>>16,H=wh&0xffff; FILE*f=fopen(a1,"wb"); fprintf(f,"P6 %d %d 255\n",W,H);
           for(int i=0;i<W*H;i++){unsigned p=fb[i]; unsigned char px[3]={(p>>11)<<3,((p>>5)&63)<<2,(p&31)<<3}; fwrite(px,1,3,f);} fclose(f); printf("%d %d\n",W,H); }
      else if (!strcmp(cmd,"cardstatus")) { printf("%d\n", J(cardStatus)(e,c)); }
      else if (!strcmp(cmd,"reset")) { J(reset)(e,c); puts("ok"); }
      else if (!strcmp(cmd,"gameid")) { puts(CdromId); }
      /* RetroAchievements' view of memory (0.49): main RAM is the core's, the scratchpad came through SET_MEMORY_MAPS;
         prints whether each is there, whether RAM is the core's own, and how many of the scratchpad's bytes aren't 0 */
      else if (!strcmp(cmd,"ramap")) { const uint8_t *r = xg_mem_ram(), *s = xg_mem_scratch(); int nz = 0;
           if (s) for (int i = 0; i < 0x400; i++) nz += s[i] != 0;
           printf("ram %d (%d) scratch %d nonzero %d\n", r != NULL, r == retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM), s != NULL, nz); }
      /* pokefile ADDR FILE [OFF LEN]: write a file (or part of it) into main RAM at ADDR, as a save load would (flag_replay / hint_walk) */
      else if (!strcmp(cmd,"pokefile")) { long off=0,len=-1; sscanf(line,"%*s %lx %s %lx %lx",&x,a1,&off,&len); uint8_t *r=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM); FILE*f=fopen(a1,"rb"); if(!f||!r){puts("-1");if(f)fclose(f);continue;}
         fseek(f,0,SEEK_END); long n=ftell(f); if(len<0||off+len>n) len=n-off; fseek(f,off,SEEK_SET); long a=x&0x1FFFFF; if(a+len>0x200000) len=0x200000-a; long got=len>0?(long)fread(r+a,1,len,f):0; fclose(f); printf("%ld\n",got); }
      /* poke ADDR HEX: write bytes given as hex */
      else if (!strcmp(cmd,"poke")) { sscanf(line,"%*s %lx %4095s",&x,a1); uint8_t *r=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM); long a=x&0x1FFFFF,n=0; for(char*p=a1;p[0]&&p[1]&&a+n<0x200000;p+=2){unsigned v;sscanf(p,"%2x",&v);r[a+n++]=v;} printf("%ld\n",n); }
      else if (!strcmp(cmd,"dumpram")) { sscanf(line,"%*s %s",a1); uint8_t *r=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM); FILE*f=fopen(a1,"wb"); fwrite(r,1,0x200000,f); fclose(f); puts("ok"); }
      /* stateBytes, as the safety save uses it: written to a file here so it can be loaded back with loadstate */
      else if (!strcmp(cmd,"statebytes")) { sscanf(line,"%*s %s",a1); Arr *r=(Arr*)J(stateBytes)(e,c); if(!r){puts("-1");continue;} FILE*f=fopen(a1,"wb"); fwrite(r->data,1,r->len,f); fclose(f); printf("%d\n",r->len); }
      else if (!strcmp(cmd,"quit")) { J(unload)(e,c); puts("bye"); break; }
#ifdef DRIVE_MORE
      DRIVE_MORE                                            /* tests/playthrough/watch.c adds a command */
#endif
      else puts("?");
   }
   return 0;
}

/* MAVERIC-QNX demo target: 50 Hz control loop with a seeded 20 ms deadline bug.
 * Portable POSIX: builds on QNX 8.0 (qcc) and Linux (gcc).
 * Usage: deadline_demo <seed> <cycles> <variant>
 *   variant 0 = BUGGY  (control loop shares a mutex with a slow logger)
 *   variant 1 = FIX A  (priority-inheritance mutex)
 *   variant 2 = FIX B  (logger works on a copy; short critical section)
 *   variant 3 = FIX C  (lock-free snapshot, no mutex in control loop)
 *   variant 4 = FIX D  (QNX only: logger fed by non-blocking QNX pulses, no lock shared;
 *                       on non-QNX hosts this behaves like variant 3)
 * Output: one JSON line per cycle: {"cycle":N,"latency_us":X,"miss":0|1}
 */
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#ifdef __QNX__
#include <sys/neutrino.h>
#endif

#define PERIOD_NS   20000000LL   /* 20 ms period = deadline */
#define CTRL_WORK_US 4000        /* normal control work */

static pthread_mutex_t lock;
static volatile int running = 1;
static volatile uint64_t shared_state = 0;
static uint64_t seed, cycles; static int variant;

static uint64_t rng(uint64_t *s){ *s ^= *s<<13; *s ^= *s>>7; *s ^= *s<<17; return *s; }
static int64_t now_ns(void){ struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec*1000000000LL+t.tv_nsec; }
static void busy_us(int64_t us){ int64_t e=now_ns()+us*1000; while(now_ns()<e){} }

static void try_rt(int prio){
  struct sched_param p; p.sched_priority=prio;
  pthread_setschedparam(pthread_self(), SCHED_FIFO, &p); /* ignored if not permitted */
}

/* Low-priority logger: periodically holds the lock for a long, seed-driven time. */
static void *logger(void *a){
  (void)a; try_rt(5);
  uint64_t s = seed*2654435761u+1;
  while(running){
    struct timespec ts={0,7000000}; nanosleep(&ts,NULL);
    int64_t hold = 2000 + (int64_t)(rng(&s)%26000);   /* 2..28 ms of "flash write" */
    if(variant>=3){ busy_us(hold); continue; }        /* works on private copy */
    if(variant==2){ pthread_mutex_lock(&lock); uint64_t c=shared_state; pthread_mutex_unlock(&lock); (void)c; busy_us(hold); continue; }
    pthread_mutex_lock(&lock); busy_us(hold); shared_state++; pthread_mutex_unlock(&lock);
  }
  return NULL;
}

#ifdef __QNX__
/* Variant 4: QNX message passing. The control loop sends a non-blocking pulse
 * (MsgSendPulse never blocks the sender); this logger receives it with MsgReceive
 * and does the slow work at its own low priority. No lock is shared. */
static int chid = -1, coid = -1;
static void *logger_msg(void *a){
  (void)a; try_rt(5);
  uint64_t s = seed*2654435761u+1;
  struct _pulse pl;
  while(running){
    int rc = MsgReceive(chid, &pl, sizeof(pl), NULL);
    if(rc != 0 || !running) continue;                 /* only pulses (rcvid 0) are used */
    int64_t hold = 2000 + (int64_t)(rng(&s)%26000);   /* same 2..28 ms of "flash write" */
    busy_us(hold);
  }
  return NULL;
}
#endif

/* Medium-priority noise thread: makes priority inversion visible. */
static void *noise(void *a){ (void)a; try_rt(30); uint64_t s=seed^0x9e3779b97f4a7c15ULL; while(running){ busy_us(1000+rng(&s)%3000); struct timespec ts={0,3000000}; nanosleep(&ts,NULL);} return NULL; }

int main(int argc,char**argv){
  seed = argc>1? strtoull(argv[1],0,10):1;
  cycles = argc>2? strtoull(argv[2],0,10):500;
  variant = argc>3? atoi(argv[3]):0;
  pthread_mutexattr_t at; pthread_mutexattr_init(&at);
  if(variant==1) pthread_mutexattr_setprotocol(&at, PTHREAD_PRIO_INHERIT);
  pthread_mutex_init(&lock,&at);
  pthread_t lt,nt;
#ifdef __QNX__
  if(variant==4){
    chid = ChannelCreate(0);
    coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    if(chid<0 || coid<0){ fprintf(stderr,"channel setup failed\n"); return 1; }
    pthread_create(&lt,NULL,logger_msg,NULL);
  } else
#endif
  pthread_create(&lt,NULL,logger,NULL);
  pthread_create(&nt,NULL,noise,NULL);
  try_rt(50);
  int64_t next = now_ns()+PERIOD_NS;
  for(uint64_t i=0;i<cycles;i++){
    struct timespec t={next/1000000000LL,next%1000000000LL};
    clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&t,NULL);
    int64_t start=now_ns();
    busy_us(CTRL_WORK_US);
    if(variant==0||variant==1||variant==2){ pthread_mutex_lock(&lock); shared_state++; pthread_mutex_unlock(&lock); }
#ifdef __QNX__
    if(variant==4) MsgSendPulse(coid, 5, _PULSE_CODE_MINAVAIL, 0);  /* non-blocking, low priority */
#endif
    int64_t lat=(now_ns()-start)/1000;
    int miss = lat > 16000;  /* work+wait must finish inside 20ms window with margin */
    printf("{\"cycle\":%llu,\"latency_us\":%lld,\"miss\":%d}\n",(unsigned long long)i,(long long)lat,miss);
    next += PERIOD_NS;
  }
  running=0;
#ifdef __QNX__
  if(variant==4) MsgSendPulse(coid, 5, _PULSE_CODE_MINAVAIL+1, 0);  /* wake the logger so it can exit */
#endif
  pthread_join(lt,NULL); pthread_join(nt,NULL);
  return 0;
}

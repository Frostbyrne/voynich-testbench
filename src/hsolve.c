/* hsolve: many-to-one (homophonic) substitution solver with held-out scoring,
 * optional NULL letter (unit emits nothing) for verbose ciphers.
 *
 * Ciphertext = sequence of integer unit ids (any tokenisation).  A key maps
 * every unit id to one plaintext letter (or to NULL if HS_NULL=1).  The
 * plaintext stream (no spaces, nulls removed) is scored with an order-N
 * character LM (dense table of conditional log-probs).
 *
 * The key is fitted by simulated annealing on TRAIN only; then applied to the
 * held-out TEST block and scored.  Scores = mean log-prob per plaintext char
 * (with nulls, also reported per cipher unit: total/len(cipher)).
 *
 * usage: hsolve LM.bin TRAIN TEST restarts iters seed [keyout]
 * env:   HS_T0 initial temperature (default 0.1*N*n/units)
 *        HS_NULL=1 allow NULL mapping;  HS_NULLPEN per-null penalty (default
 *        = mean logp of LM, i.e. a null costs what an average char costs, so
 *        deleting text is never free).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>

static int A, N, NUL;
static float *LM, *LU;
static double KLW = 1.0;
static int *lcount;  /* plaintext letter counts (non-null) */
/* frequency penalty: -KLW * sum_l c_l log(c_l/(m p_l)) ; m = total */
static inline double ft(int c, int m, int l){ return c>0 ? -KLW*c*(log((double)c/m) - LU[l]) : 0.0; }
static double freqterm(int m){ double s=0; for(int l=0;l<A;l++) s+=ft(lcount[l],m,l); return s; }
static uint64_t rs;
static inline uint64_t rnd(void){ rs ^= rs<<13; rs ^= rs>>7; rs ^= rs<<17; return rs; }
static inline double urand(void){ return (rnd()>>11)*(1.0/9007199254740992.0); }

static int *readseq(const char *fn, int *n, int *maxid){
  FILE *f=fopen(fn,"r"); if(!f){perror(fn);exit(1);}
  int cap=1<<16, k=0, *v=malloc(cap*sizeof(int)), x;
  while(fscanf(f,"%d",&x)==1){ if(k==cap){cap*=2;v=realloc(v,cap*sizeof(int));} v[k++]=x; if(x>*maxid)*maxid=x; }
  fclose(f); *n=k; return v;
}
static inline float win(const int *p, int i){
  int64_t idx=0; for(int j=0;j<N;j++) idx=idx*A+p[i+j];
  return LM[idx];
}
/* build compact plaintext q from cipher c under key; cpos[i] = index in q or -1 */
static int compact(const int *c, int n, const int *key, int *q, int *cpos){
  int m=0; for(int i=0;i<n;i++){ int l=key[c[i]]; if(l==NUL){cpos[i]=-1;} else {cpos[i]=m; q[m++]=l;} }
  return m;
}
static double score_q(const int *q, int m){ double s=0; for(int i=0;i+N<=m;i++) s+=win(q,i); return s; }
static double nullpen;
static double total(const int *c,int n,const int *key,int *q,int *cpos,int *mout){
  int m=compact(c,n,key,q,cpos); *mout=m;
  for(int l=0;l<A;l++) lcount[l]=0; for(int i=0;i<m;i++) lcount[q[i]]++;
  return score_q(q,m) - nullpen*(n-m) + freqterm(m);
}

int main(int argc, char **argv){
  if(argc<7){fprintf(stderr,"usage: hsolve LM.bin TRAIN TEST restarts iters seed [keyout]\n");return 1;}
  FILE *f=fopen(argv[1],"rb"); if(!f){perror(argv[1]);return 1;}
  int hdr[2]; if(fread(hdr,4,2,f)!=2) return 1; A=hdr[0]; N=hdr[1];
  int64_t sz=1; for(int i=0;i<N;i++) sz*=A;
  LM=malloc(sz*sizeof(float)); if(fread(LM,4,sz,f)!=(size_t)sz){fprintf(stderr,"lm short\n");return 1;}
  LU=malloc(A*sizeof(float)); if(fread(LU,4,A,f)!=(size_t)A){ for(int i=0;i<A;i++) LU[i]=-logf((float)A); }
  fclose(f);
  int usenull = getenv("HS_NULL") && atoi(getenv("HS_NULL"));
  if(getenv("HS_KLW")) KLW=atof(getenv("HS_KLW"));
  lcount=calloc(A+1,sizeof(int));
  NUL = usenull ? A : -1;
  int L = A + (usenull?1:0);
  { double m=0; for(int64_t i=0;i<sz;i++) m+=LM[i]*expf(LM[i]); m/= (double)(sz/A); /* entropy-ish avg logp */
    nullpen = getenv("HS_NULLPEN")? atof(getenv("HS_NULLPEN")) : -m;
    if(!usenull || !isfinite(nullpen)) nullpen = usenull ? 2.5 : 0.0; }
  int n, nt, U=0;
  int *c=readseq(argv[2],&n,&U), *ct=readseq(argv[3],&nt,&U); U++;
  int R=atoi(argv[4]); long iters=atol(argv[5]);
  rs=0x9E3779B97F4A7C15ULL ^ (uint64_t)atoll(argv[6])*2654435761ULL; if(!rs) rs=1;
  for(int i=0;i<20;i++) rnd();
  int *cnt=calloc(U,sizeof(int)), **occ=malloc(U*sizeof(int*));
  for(int i=0;i<n;i++) cnt[c[i]]++;
  for(int u=0;u<U;u++){ occ[u]=malloc((cnt[u]+1)*sizeof(int)); cnt[u]=0; }
  for(int i=0;i<n;i++){ int u=c[i]; occ[u][cnt[u]++]=i; }
  int *present=malloc(U*sizeof(int)), np=0; for(int u=0;u<U;u++) if(cnt[u]) present[np++]=u;
  int nn = n>nt?n:nt;
  int *q=malloc(nn*sizeof(int)), *cpos=malloc(nn*sizeof(int)), *stamp=calloc(nn,sizeof(int)), st=0, *wl=malloc(nn*sizeof(int));
  int *key=malloc(U*sizeof(int)), *best=malloc(U*sizeof(int)), *bk=malloc(U*sizeof(int));
  double gbest=-1e300; double *rsc=malloc(R*sizeof(double));
  double T0 = getenv("HS_T0")? atof(getenv("HS_T0")) : 0.1*N*(double)n/(double)np;
  int m;
  for(int r=0;r<R;r++){
    for(int u=0;u<U;u++) key[u]=rnd()%A;   /* start with no nulls */
    double s=total(c,n,key,q,cpos,&m), bs=s; memcpy(bk,key,U*sizeof(int));
    for(long it=0; it<iters; it++){
      double T = T0*(1.0-(double)it/iters) + 1e-3;
      int u=present[rnd()%np]; int old=key[u]; int nw=rnd()%L; if(nw==old) continue;
      double d;
      if(old!=NUL && nw!=NUL){
        st++; int mm=0;
        for(int k=0;k<cnt[u];k++){ int pos=cpos[occ[u][k]];
          int lo=pos-N+1; if(lo<0) lo=0; int hi=pos; if(hi>m-N) hi=m-N;
          for(int w=lo; w<=hi; w++) if(stamp[w]!=st){stamp[w]=st; wl[mm++]=w;} }
        d=0; for(int k=0;k<mm;k++) d-=win(q,wl[k]);
        for(int k=0;k<cnt[u];k++) q[cpos[occ[u][k]]]=nw;
        for(int k=0;k<mm;k++) d+=win(q,wl[k]);
        int co=lcount[old], cn=lcount[nw], cu=cnt[u];
        double fd = ft(co-cu,m,old)+ft(cn+cu,m,nw)-ft(co,m,old)-ft(cn,m,nw);
        d+=fd;
        if(d>=0 || urand()<exp(d/T)){ key[u]=nw; s+=d; lcount[old]-=cu; lcount[nw]+=cu; }
        else { for(int k=0;k<cnt[u];k++) q[cpos[occ[u][k]]]=old; continue; }
      } else {
        key[u]=nw; double s2=total(c,n,key,q,cpos,&m); d=s2-s;
        if(d>=0 || urand()<exp(d/T)){ s=s2; }
        else { key[u]=old; s=total(c,n,key,q,cpos,&m); continue; }
      }
      if(s>bs){bs=s; memcpy(bk,key,U*sizeof(int));}
    }
    /* greedy polish: incremental for letter->letter moves */
    memcpy(key,bk,U*sizeof(int)); s=total(c,n,key,q,cpos,&m);
    for(int pass=0, improved=1; improved && pass<30; pass++){ improved=0;
      for(int a=0;a<np;a++){ int u=present[a]; int old=key[u];
        if(old==NUL) continue;
        st++; int mm=0;
        for(int k=0;k<cnt[u];k++){ int pos=cpos[occ[u][k]];
          int lo=pos-N+1; if(lo<0) lo=0; int hi=pos; if(hi>m-N) hi=m-N;
          for(int w=lo; w<=hi; w++) if(stamp[w]!=st){stamp[w]=st; wl[mm++]=w;} }
        double base=0; for(int k=0;k<mm;k++) base+=win(q,wl[k]);
        int bl=old; double bd=0;
        for(int l=0;l<A;l++){ if(l==old) continue;
          for(int k=0;k<cnt[u];k++) q[cpos[occ[u][k]]]=l;
          double t=0; for(int k=0;k<mm;k++) t+=win(q,wl[k]);
          int cu=cnt[u];
          t += ft(lcount[old]-cu,m,old)+ft(lcount[l]+cu,m,l)-ft(lcount[old],m,old)-ft(lcount[l],m,l);
          if(t-base>bd+1e-9){bd=t-base; bl=l;} }
        for(int k=0;k<cnt[u];k++) q[cpos[occ[u][k]]]=bl;
        if(bl!=old){ key[u]=bl; s+=bd; improved=1; lcount[old]-=cnt[u]; lcount[bl]+=cnt[u]; }
      }
    }
    s=total(c,n,key,q,cpos,&m);
    rsc[r]=s;
    if(s>gbest){ gbest=s; memcpy(best,key,U*sizeof(int)); }
  }
  /* train stats */
  double trs=total(c,n,best,q,cpos,&m); int mtr=m; double trlm=score_q(q,m);
  int *lc=calloc(L,sizeof(int)); for(int i=0;i<n;i++) lc[best[c[i]]]++;
  int ml=0; for(int l=1;l<A;l++) if(lc[l]>lc[ml]) ml=l;
  int unseen=0; for(int i=0;i<nt;i++) if(ct[i]>=U || cnt[ct[i]]==0) unseen++;
  for(int u=0;u<U;u++) if(!cnt[u]) best[u]=ml;
  double tes=total(ct,nt,best,q,cpos,&m); double telm=score_q(q,m);
  printf("{\"train\":%.6f,\"test\":%.6f,\"train_unit\":%.6f,\"test_unit\":%.6f,\"n_train\":%d,\"n_test\":%d,"
         "\"plain_train\":%d,\"plain_test\":%d,\"units\":%d,\"test_unseen\":%d,\"restarts\":[",
         trlm/(mtr-N+1), telm/(m-N+1), trs/n, tes/nt, n, nt, mtr, m, np, unseen);
  for(int r=0;r<R;r++) printf("%s%.5f", r?",":"", rsc[r]/n);
  printf("]}\n");
  if(argc>7){ FILE *g=fopen(argv[7],"w"); for(int u=0;u<U;u++) fprintf(g,"%d %d\n",u,best[u]); fclose(g); }
  return 0;
}

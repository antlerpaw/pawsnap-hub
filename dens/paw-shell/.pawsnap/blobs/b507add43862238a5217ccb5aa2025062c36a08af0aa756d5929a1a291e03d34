/* Paw Shell - developed by Antler & Paw Labs.
   A fully original shell: own lexer, parser, expander, executor,
   line editor and builtins. Not bash, not fish, not zsh, no GNU
   shell code, no wrapper around a foreign shell. The only outside
   layer is POSIX process and file syscalls, which is the honest
   transitional stage until PawLang and Paw OS tools replace it. */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <ctype.h>
#include <dirent.h>
#include <fnmatch.h>
#include <termios.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>

#define PAW_VERSION "0.1.0"
static int last_status = 0;
static int shell_exit = 0;
static int exit_code = 0;
static int interactive = 0;

/* ---------- small dynamic helpers (own code) ---------- */
static void *xmalloc(size_t n){ void *p=malloc(n?n:1); if(!p){perror("paw"); exit(1);} return p; }
static void *xrealloc(void *p,size_t n){ void *q=realloc(p,n?n:1); if(!q){perror("paw"); exit(1);} return q; }
static char *xstrdup(const char *s){ char *p=strdup(s?s:""); if(!p){perror("paw"); exit(1);} return p; }
static char *xstrndup(const char *s,size_t n){ char *p=xmalloc(n+1); memcpy(p,s,n); p[n]=0; return p; }

typedef struct { char **v; int n, cap; } StrVec;
static void sv_push(StrVec *s, char *item){
  if(s->n+2 > s->cap){ s->cap = s->cap? s->cap*2 : 16; s->v=xrealloc(s->v, sizeof(char*)*s->cap); }
  s->v[s->n++]=item; s->v[s->n]=NULL;
}
static void sv_free(StrVec *s){ for(int i=0;i<s->n;i++) free(s->v[i]); free(s->v); memset(s,0,sizeof *s); }

typedef struct { char *buf; size_t len, cap; } Str;
static void str_putc(Str *s, char c){
  if(s->len+2 > s->cap){ s->cap=s->cap? s->cap*2:64; s->buf=xrealloc(s->buf,s->cap); }
  s->buf[s->len++]=c; s->buf[s->len]=0;
}
static void str_puts(Str *s, const char *t){ while(*t) str_putc(s,*t++); }

/* ---------- variables, aliases, history, jobs ---------- */
typedef struct KV { char *k,*v; struct KV *next; } KV;
static KV *vars=NULL, *aliases=NULL;
static const char *kv_get(KV *list,const char *k){ for(KV *p=list;p;p=p->next) if(!strcmp(p->k,k)) return p->v; return NULL; }
static void kv_set(KV **list,const char *k,const char *v){
  for(KV *p=*list;p;p=p->next) if(!strcmp(p->k,k)){ free(p->v); p->v=xstrdup(v); return; }
  KV *p=xmalloc(sizeof *p); p->k=xstrdup(k); p->v=xstrdup(v); p->next=*list; *list=p;
}
static int kv_unset(KV **list,const char *k){
  KV **pp=list; while(*pp){ if(!strcmp((*pp)->k,k)){ KV *d=*pp; *pp=d->next; free(d->k); free(d->v); free(d); return 1; } pp=&(*pp)->next; }
  return 0;
}
static const char *var_get(const char *k){
  const char *v=kv_get(vars,k); if(v) return v; v=getenv(k); return v?v:"";
}

static StrVec history={0};
static char *history_path(void){
  const char *h=getenv("PAW_HISTORY"); if(h&&*h) return xstrdup(h);
  const char *home=getenv("HOME"); if(!home) home=".";
  Str s={0}; str_puts(&s,home); str_puts(&s,"/.paw_history"); return s.buf;
}
static void history_load(void){
  char *path=history_path(); FILE *f=fopen(path,"r"); free(path); if(!f) return;
  char *line=NULL; size_t cap=0; ssize_t r;
  while((r=getline(&line,&cap,f))>0){ while(r>0&&(line[r-1]=='\n'||line[r-1]=='\r')) line[--r]=0; if(r) sv_push(&history,xstrdup(line)); }
  free(line); fclose(f);
}
static void history_add(const char *line){
  if(!*line) return;
  if(history.n && !strcmp(history.v[history.n-1],line)) return;
  sv_push(&history,xstrdup(line));
  char *path=history_path(); FILE *f=fopen(path,"a"); free(path);
  if(f){ fprintf(f,"%s\n",line); fclose(f); }
}

typedef struct Job { int id; pid_t pid; char *cmd; int done; int status; struct Job *next; } Job;
static Job *jobs=NULL; static int next_job=1;
static Job *job_add(pid_t pid,const char *cmd){
  Job *j=xmalloc(sizeof *j); j->id=next_job++; j->pid=pid; j->cmd=xstrdup(cmd); j->done=0; j->status=0;
  j->next=jobs; jobs=j; return j;
}
static void jobs_reap(int report){
  for(Job *j=jobs;j;j=j->next){
    if(j->done) continue; int st; pid_t r=waitpid(j->pid,&st,WNOHANG);
    if(r==j->pid){ j->done=1; j->status=WIFEXITED(st)?WEXITSTATUS(st):128+(WIFSIGNALED(st)?WTERMSIG(st):0);
      if(report&&interactive) fprintf(stderr,"[%d] done (%d) %s\n",j->id,j->status,j->cmd); }
  }
}

/* ---------- lexer ---------- */
typedef enum { T_WORD,T_PIPE,T_SEMI,T_AND,T_OR,T_BG,T_GT,T_GTGT,T_LT,T_ERRGT,T_ERRGTGT,T_BOTHGT,T_EOF } TokKind;
typedef struct { TokKind kind; char *text; } Tok;
typedef struct { Tok *v; int n,cap,pos; } Lexer;
static void lex_push(Lexer *l,TokKind k,char *t){
  if(l->n+1>l->cap){ l->cap=l->cap?l->cap*2:32; l->v=xrealloc(l->v,sizeof(Tok)*l->cap); }
  l->v[l->n].kind=k; l->v[l->n].text=t; l->n++;
}
/* Word text keeps quote markers \x01..\x02 for single-quoted spans so the
   expander knows not to expand inside them. */
static int lex_line(const char *s, Lexer *l){
  memset(l,0,sizeof *l); size_t i=0;
  while(s[i]){
    char c=s[i];
    if(c==' '||c=='\t'||c=='\r'){ i++; continue; }
    if(c=='#'){ while(s[i]&&s[i]!='\n') i++; continue; }
    if(c=='\n'||c==';'){ lex_push(l,T_SEMI,NULL); i++; continue; }
    if(c=='|'&&s[i+1]=='|'){ lex_push(l,T_OR,NULL); i+=2; continue; }
    if(c=='|'){ lex_push(l,T_PIPE,NULL); i++; continue; }
    if(c=='&'&&s[i+1]=='&'){ lex_push(l,T_AND,NULL); i+=2; continue; }
    if(c=='&'&&s[i+1]=='>'){ lex_push(l,T_BOTHGT,NULL); i+=2; continue; }
    if(c=='&'){ lex_push(l,T_BG,NULL); i++; continue; }
    if(c=='2'&&s[i+1]=='>'&&s[i+2]=='>'){ lex_push(l,T_ERRGTGT,NULL); i+=3; continue; }
    if(c=='2'&&s[i+1]=='>'){ lex_push(l,T_ERRGT,NULL); i+=2; continue; }
    if(c=='>'&&s[i+1]=='>'){ lex_push(l,T_GTGT,NULL); i+=2; continue; }
    if(c=='>'){ lex_push(l,T_GT,NULL); i++; continue; }
    if(c=='<'){ lex_push(l,T_LT,NULL); i++; continue; }
    Str w={0};
    while(s[i]&&!strchr(" \t\r\n;|&<>",s[i])){
      if(s[i]=='#'&&w.len==0) break;
      if(s[i]=='\''){
        i++; str_putc(&w,1);
        while(s[i]&&s[i]!='\'') str_putc(&w,s[i++]);
        if(!s[i]){ fprintf(stderr,"paw: unterminated single quote\n"); free(w.buf); return -1; }
        i++; str_putc(&w,2); continue;
      }
      if(s[i]=='"'){
        i++; str_putc(&w,3);
        while(s[i]&&s[i]!='"'){
          if(s[i]=='\\'&&(s[i+1]=='"'||s[i+1]=='\\'||s[i+1]=='$')){ str_putc(&w,4); str_putc(&w,s[i+1]); i+=2; }
          else str_putc(&w,s[i++]);
        }
        if(!s[i]){ fprintf(stderr,"paw: unterminated double quote\n"); free(w.buf); return -1; }
        i++; str_putc(&w,5); continue;
      }
      if(s[i]=='\\'&&s[i+1]){ str_putc(&w,4); str_putc(&w,s[i+1]); i+=2; continue; }
      if(s[i]=='$'&&s[i+1]=='('){
        int depth=0; size_t start=i;
        while(s[i]){ if(s[i]=='(')depth++; else if(s[i]==')'){depth--; if(!depth){i++;break;}} i++; }
        if(depth){ fprintf(stderr,"paw: unterminated $(...)\n"); free(w.buf); return -1; }
        for(size_t k=start;k<i;k++) str_putc(&w,s[k]);
        continue;
      }
      str_putc(&w,s[i++]);
    }
    if(w.len==0){ free(w.buf); i++; continue; }
    lex_push(l,T_WORD,w.buf?w.buf:xstrdup(""));
  }
  lex_push(l,T_EOF,NULL);
  return 0;
}
static void lex_free(Lexer *l){ for(int i=0;i<l->n;i++) free(l->v[i].text); free(l->v); }

/* ---------- expansion: variables, $?, tilde, $(...), globs ---------- */
static int run_line(const char *line);
static char *expand_word(const char *w, int *had_glob);
static char *command_substitute(const char *inner){
  int pipefd[2]; if(pipe(pipefd)!=0) return xstrdup("");
  pid_t pid=fork();
  if(pid==0){ dup2(pipefd[1],1); close(pipefd[0]); close(pipefd[1]);
    int st=run_line(inner); fflush(NULL); _exit(st); }
  close(pipefd[1]); Str out={0}; char buf[1024]; ssize_t r;
  while((r=read(pipefd[0],buf,sizeof buf))>0) for(ssize_t k=0;k<r;k++) str_putc(&out,buf[k]);
  close(pipefd[0]); int st; waitpid(pid,&st,0);
  while(out.len&&(out.buf[out.len-1]=='\n'||out.buf[out.len-1]=='\r')) out.buf[--out.len]=0;
  return out.buf?out.buf:xstrdup("");
}
static char *expand_word(const char *w, int *had_glob){
  Str out={0}; int quoted=0; if(had_glob)*had_glob=0;
  for(size_t i=0;w[i];i++){
    unsigned char c=(unsigned char)w[i];
    if(c==1){ quoted=1; continue; }
    if(c==2){ quoted=0; continue; }
    if(c==3||c==5) continue;
    if(c==4){ if(w[i+1]) str_putc(&out,w[++i]); continue; }
    if(!quoted&&c=='~'&&i==0&&(w[i+1]=='/'||w[i+1]==0)){ str_puts(&out,var_get("HOME")); continue; }
    if(c=='*'||c=='?'||c=='['){ if(!quoted&&had_glob)*had_glob=1; str_putc(&out,c); continue; }
    if(c=='$'&&!quoted){
      if(w[i+1]=='?'){ char tmp[32]; snprintf(tmp,sizeof tmp,"%d",last_status); str_puts(&out,tmp); i++; continue; }
      if(w[i+1]=='$'){ char tmp[32]; snprintf(tmp,sizeof tmp,"%ld",(long)getpid()); str_puts(&out,tmp); i++; continue; }
      if(w[i+1]=='('){
        int depth=0; size_t start=i+2, j=i+1;
        while(w[j]){ if(w[j]=='(')depth++; else if(w[j]==')'){depth--; if(!depth)break;} j++; }
        char *inner=xstrndup(w+start,j-start);
        char *res=command_substitute(inner); free(inner);
        str_puts(&out,res); free(res); i=j; continue;
      }
      if(w[i+1]=='{'){
        size_t j=i+2; while(w[j]&&w[j]!='}') j++;
        char *name=xstrndup(w+i+2,j-(i+2)); str_puts(&out,var_get(name)); free(name); i=j; continue;
      }
      if(isalpha((unsigned char)w[i+1])||w[i+1]=='_'){
        size_t j=i+1; while(isalnum((unsigned char)w[j])||w[j]=='_') j++;
        char *name=xstrndup(w+i+1,j-(i+1)); str_puts(&out,var_get(name)); free(name); i=j-1; continue;
      }
    }
    str_putc(&out,c);
  }
  return out.buf?out.buf:xstrdup("");
}
static int cmp_str(const void *a,const void *b){ return strcmp(*(char*const*)a,*(char*const*)b); }
static void expand_glob(StrVec *argv, const char *pattern){
  const char *slash=strrchr(pattern,'/');
  char *dir = slash? xstrndup(pattern,slash-pattern?slash-pattern:1) : xstrdup(".");
  const char *pat = slash? slash+1 : pattern;
  DIR *d=opendir(dir); StrVec hits={0};
  if(d){ struct dirent *e;
    while((e=readdir(d))){
      if(e->d_name[0]=='.'&&pat[0]!='.') continue;
      if(fnmatch(pat,e->d_name,0)==0){
        Str s={0}; if(slash){ str_puts(&s,dir); str_putc(&s,'/'); } str_puts(&s,e->d_name);
        sv_push(&hits,s.buf);
      }
    }
    closedir(d);
  }
  free(dir);
  if(!hits.n){ sv_push(argv,xstrdup(pattern)); return; }
  qsort(hits.v,hits.n,sizeof(char*),cmp_str);
  for(int i=0;i<hits.n;i++) sv_push(argv,hits.v[i]);
  free(hits.v);
}

/* ---------- parser: pipeline of simple commands ---------- */
typedef struct {
  StrVec argv;          /* expanded words */
  char *in_file,*out_file,*err_file; int out_append,err_append,both;
  StrVec assigns;       /* NAME=value before command */
} Cmd;
typedef struct { Cmd *v; int n,cap; } Pipeline;
static void cmd_free(Cmd *c){ sv_free(&c->argv); sv_free(&c->assigns); free(c->in_file); free(c->out_file); free(c->err_file); memset(c,0,sizeof *c); }

static int is_assign(const char *w){
  if(!(isalpha((unsigned char)w[0])||w[0]=='_')) return 0;
  for(int i=1;w[i];i++){ if(w[i]=='=') return 1; if(!(isalnum((unsigned char)w[i])||w[i]=='_')) return 0; }
  return 0;
}

/* ---------- builtins ---------- */
static const char *builtin_names[]={"cd","pwd","echo","export","unset","alias","unalias","history","help","exit","jobs","fg","bg","wait","type","set","true","false","pawlang","pawnu","version",NULL};
static int is_builtin(const char *n){ for(int i=0;builtin_names[i];i++) if(!strcmp(n,builtin_names[i])) return 1; return 0; }

static int builtin_run(Cmd *c){
  char **a=c->argv.v; int n=c->argv.n; const char *cmd=a[0];
  if(!strcmp(cmd,"true")) return 0;
  if(!strcmp(cmd,"false")) return 1;
  if(!strcmp(cmd,"version")){ printf("paw shell %s - developed by Antler & Paw Labs\n",PAW_VERSION); return 0; }
  if(!strcmp(cmd,"pwd")){ char buf[4096]; if(getcwd(buf,sizeof buf)) puts(buf); return 0; }
  if(!strcmp(cmd,"cd")){
    const char *dir=n>1?a[1]:var_get("HOME");
    if(n>1&&!strcmp(dir,"-")) dir=var_get("OLDPWD");
    char old[4096]; if(!getcwd(old,sizeof old)) old[0]=0;
    if(chdir(dir)!=0){ fprintf(stderr,"paw: cd: %s: %s\n",dir,strerror(errno)); return 1; }
    kv_set(&vars,"OLDPWD",old); char now[4096]; if(getcwd(now,sizeof now)) kv_set(&vars,"PWD",now);
    return 0;
  }
  if(!strcmp(cmd,"echo")){
    int i=1, nl=1;
    if(n>1&&!strcmp(a[1],"-n")){ nl=0; i=2; }
    for(;i<n;i++){ if(i>(nl?1:2)) putchar(' '); fputs(a[i],stdout); }
    if(nl) putchar('\n'); fflush(stdout); return 0;
  }
  if(!strcmp(cmd,"export")){
    if(n==1){ for(KV *p=vars;p;p=p->next) printf("export %s=%s\n",p->k,p->v); return 0; }
    for(int i=1;i<n;i++){
      char *eq=strchr(a[i],'=');
      if(eq){ char *k=xstrndup(a[i],eq-a[i]); kv_set(&vars,k,eq+1); setenv(k,eq+1,1); free(k); }
      else { const char *v=var_get(a[i]); kv_set(&vars,a[i],v); setenv(a[i],v,1); }
    }
    return 0;
  }
  if(!strcmp(cmd,"unset")){ for(int i=1;i<n;i++){ kv_unset(&vars,a[i]); unsetenv(a[i]); } return 0; }
  if(!strcmp(cmd,"set")){ for(KV *p=vars;p;p=p->next) printf("%s=%s\n",p->k,p->v); return 0; }
  if(!strcmp(cmd,"alias")){
    if(n==1){ for(KV *p=aliases;p;p=p->next) printf("alias %s='%s'\n",p->k,p->v); return 0; }
    for(int i=1;i<n;i++){ char *eq=strchr(a[i],'=');
      if(eq){ char *k=xstrndup(a[i],eq-a[i]); kv_set(&aliases,k,eq+1); free(k); }
      else { const char *v=kv_get(aliases,a[i]); if(v) printf("alias %s='%s'\n",a[i],v); else { fprintf(stderr,"paw: alias: %s: not found\n",a[i]); return 1; } } }
    return 0;
  }
  if(!strcmp(cmd,"unalias")){ for(int i=1;i<n;i++) kv_unset(&aliases,a[i]); return 0; }
  if(!strcmp(cmd,"history")){ for(int i=0;i<history.n;i++) printf("%5d  %s\n",i+1,history.v[i]); return 0; }
  if(!strcmp(cmd,"jobs")){ jobs_reap(0);
    for(Job *j=jobs;j;j=j->next) printf("[%d] %s (%ld) %s\n",j->id,j->done?"done":"running",(long)j->pid,j->cmd);
    return 0; }
  if(!strcmp(cmd,"wait")||!strcmp(cmd,"fg")){
    Job *target=NULL;
    if(n>1){ int id=atoi(a[1][0]=='%'?a[1]+1:a[1]); for(Job *j=jobs;j;j=j->next) if(j->id==id) target=j; }
    else for(Job *j=jobs;j;j=j->next) if(!j->done){ target=j; break; }
    if(!target){ if(n>1) fprintf(stderr,"paw: %s: no such job\n",cmd); return n>1?1:0; }
    if(!target->done){ int st; waitpid(target->pid,&st,0);
      target->done=1; target->status=WIFEXITED(st)?WEXITSTATUS(st):128+(WIFSIGNALED(st)?WTERMSIG(st):0); }
    return target->status;
  }
  if(!strcmp(cmd,"bg")){ jobs_reap(0); printf("paw: background jobs keep running; use jobs/fg/wait\n"); return 0; }
  if(!strcmp(cmd,"type")){
    if(n<2) return 1;
    if(is_builtin(a[1])){ printf("%s is a paw shell builtin\n",a[1]); return 0; }
    const char *al=kv_get(aliases,a[1]); if(al){ printf("%s is aliased to '%s'\n",a[1],al); return 0; }
    char *path=xstrdup(var_get("PATH")); char *save=NULL;
    for(char *dir=strtok_r(path,":",&save);dir;dir=strtok_r(NULL,":",&save)){
      Str s={0}; str_puts(&s,dir); str_putc(&s,'/'); str_puts(&s,a[1]);
      if(access(s.buf,X_OK)==0){ printf("%s is %s\n",a[1],s.buf); free(s.buf); free(path); return 0; }
      free(s.buf);
    }
    free(path); fprintf(stderr,"paw: type: %s: not found\n",a[1]); return 1;
  }
  if(!strcmp(cmd,"pawlang")){
    extern int pawlang_repl(void); extern int pawlang_eval_once(const char*);
    if(n>1&&!strcmp(a[1],"repl")) return pawlang_repl();
    if(n>2&&!strcmp(a[1],"eval")) return pawlang_eval_once(a[2]);
    if(n==1) return pawlang_repl();
    const char *pl=getenv("PAWLANG");
    if(pl&&*pl){ Cmd sub={0}; sv_push(&sub.argv,xstrdup(pl));
      for(int i=1;i<n;i++) sv_push(&sub.argv,xstrdup(a[i]));
      extern int exec_pipeline(Pipeline*,int,const char*);
      Pipeline p={0}; p.v=&sub; p.n=1; int st=exec_pipeline(&p,0,"pawlang"); cmd_free(&sub); return st; }
    printf("pawlang: staged integration. Paw Shell core is original C today;\n");
    printf("pawlang/shell.paw holds the PawLang spec pieces with parity tests.\n");
    printf("Set PAWLANG=/path/to/pawlang to run PawLang programs from paw>.\n");
    return 0;
  }
  if(!strcmp(cmd,"pawnu")){
    /* PawNU: original Antler & Paw Labs core/text utilities instead
       of GNU. $PAWNU points at the multicall binary; otherwise a
       pawnu on PATH is used. No arguments prints the catalog. */
    const char *pn=getenv("PAWNU");
    if(!pn||!*pn) pn="pawnu";
    Cmd sub={0}; sv_push(&sub.argv,xstrdup(pn));
    if(n==1) sv_push(&sub.argv,xstrdup("--list"));
    for(int i=1;i<n;i++) sv_push(&sub.argv,xstrdup(a[i]));
    /* Direct fork+exec: going through exec_pipeline would hit this
       same builtin again when the binary is plain "pawnu" on PATH. */
    fflush(NULL);
    pid_t pid=fork(); int st=127;
    if(pid==0){ execvp(sub.argv.v[0],sub.argv.v); _exit(errno==ENOENT?127:126); }
    if(pid>0){ int wst; waitpid(pid,&wst,0);
      st=WIFEXITED(wst)?WEXITSTATUS(wst):128+(WIFSIGNALED(wst)?WTERMSIG(wst):0); }
    cmd_free(&sub);
    if(st==127&&n==1){
      printf("PawNU tools (original, no GNU): cat ls cp mv rm mkdir echo pwd touch head tail wc grep sed awk find sort uniq cut tr\n");
      printf("Build antlerpaw/pawnu, install its symlinks on PATH, or set PAWNU=/path/to/pawnu.\n");
      return 0;
    }
    return st;
  }
  if(!strcmp(cmd,"help")){
    printf("Paw Shell %s - developed by Antler & Paw Labs\n",PAW_VERSION);
    printf("Own lexer, parser, expander, executor and line editor. Not bash/fish/zsh.\n\n");
    printf("Builtins:");
    for(int i=0;builtin_names[i];i++) printf(" %s",builtin_names[i]);
    printf("\nSyntax: pipes |, redirects > >> < 2> 2>> &>, ; && ||, background &,\n");
    printf("variables $NAME ${NAME} $?, quotes '...' \"...\", globs * ? [...],\n");
    printf("command substitution $(...), aliases, history, tab completion, .pawsh scripts.\n");
    printf("PawNU tools (no GNU): cat ls cp mv rm mkdir touch head tail wc grep sed awk find sort uniq cut tr - try: pawnu --list\n");
    return 0;
  }
  if(!strcmp(cmd,"exit")){ shell_exit=1; exit_code=n>1?atoi(a[1]):last_status; return exit_code; }
  return 127;
}

/* ---------- executor ---------- */
static int apply_redirects(Cmd *c){
  if(c->in_file){ int fd=open(c->in_file,O_RDONLY); if(fd<0){ fprintf(stderr,"paw: %s: %s\n",c->in_file,strerror(errno)); return -1; } dup2(fd,0); close(fd); }
  if(c->out_file){ int fd=open(c->out_file,O_WRONLY|O_CREAT|(c->out_append?O_APPEND:O_TRUNC),0644);
    if(fd<0){ fprintf(stderr,"paw: %s: %s\n",c->out_file,strerror(errno)); return -1; }
    dup2(fd,1); if(c->both) dup2(fd,2); close(fd); }
  if(c->err_file){ int fd=open(c->err_file,O_WRONLY|O_CREAT|(c->err_append?O_APPEND:O_TRUNC),0644);
    if(fd<0){ fprintf(stderr,"paw: %s: %s\n",c->err_file,strerror(errno)); return -1; } dup2(fd,2); close(fd); }
  return 0;
}
static void apply_assigns_env(Cmd *c){
  for(int i=0;i<c->assigns.n;i++){ char *eq=strchr(c->assigns.v[i],'=');
    if(eq){ char *k=xstrndup(c->assigns.v[i],eq-c->assigns.v[i]); setenv(k,eq+1,1); free(k); } }
}
int exec_pipeline(Pipeline *p, int background, const char *cmdline){
  if(p->n==0) return 0;
  /* single builtin or pure assignment runs in-process so cd/export stick */
  if(p->n==1&&!background){
    Cmd *c=&p->v[0];
    if(c->argv.n==0&&c->assigns.n){
      for(int i=0;i<c->assigns.n;i++){ char *eq=strchr(c->assigns.v[i],'=');
        char *k=xstrndup(c->assigns.v[i],eq-c->assigns.v[i]); kv_set(&vars,k,eq+1); free(k); }
      return 0;
    }
    if(c->argv.n&&is_builtin(c->argv.v[0])){
      int saved_in=dup(0),saved_out=dup(1),saved_err=dup(2);
      if(apply_redirects(c)!=0){ dup2(saved_in,0); dup2(saved_out,1); dup2(saved_err,2);
        close(saved_in); close(saved_out); close(saved_err); return 1; }
      int st=builtin_run(c); fflush(NULL);
      dup2(saved_in,0); dup2(saved_out,1); dup2(saved_err,2);
      close(saved_in); close(saved_out); close(saved_err);
      return st;
    }
  }
  int prev_read=-1; pid_t last_pid=0; pid_t *pids=xmalloc(sizeof(pid_t)*p->n);
  for(int i=0;i<p->n;i++){
    Cmd *c=&p->v[i]; int pipefd[2]={-1,-1};
    if(i<p->n-1&&pipe(pipefd)!=0){ perror("paw: pipe"); free(pids); return 1; }
    pid_t pid=fork();
    if(pid==0){
      signal(SIGINT,SIG_DFL); signal(SIGQUIT,SIG_DFL); signal(SIGTSTP,SIG_DFL);
      if(prev_read>=0){ dup2(prev_read,0); close(prev_read); }
      if(pipefd[1]>=0){ dup2(pipefd[1],1); close(pipefd[0]); close(pipefd[1]); }
      if(apply_redirects(c)!=0) _exit(1);
      apply_assigns_env(c);
      if(c->argv.n==0) _exit(0);
      if(is_builtin(c->argv.v[0])){ int st=builtin_run(c); fflush(NULL); _exit(st); }
      execvp(c->argv.v[0],c->argv.v);
      fprintf(stderr,"paw: %s: %s\n",c->argv.v[0],errno==ENOENT?"command not found":strerror(errno));
      _exit(errno==ENOENT?127:126);
    }
    pids[i]=pid; last_pid=pid;
    if(prev_read>=0) close(prev_read);
    if(pipefd[1]>=0) close(pipefd[1]);
    prev_read=pipefd[0];
  }
  if(background){
    Job *j=job_add(last_pid,cmdline?cmdline:"");
    if(interactive) fprintf(stderr,"[%d] %ld\n",j->id,(long)last_pid);
    free(pids); return 0;
  }
  int status=0;
  for(int i=0;i<p->n;i++){ int st; waitpid(pids[i],&st,0);
    if(i==p->n-1) status=WIFEXITED(st)?WEXITSTATUS(st):128+(WIFSIGNALED(st)?WTERMSIG(st):0); }
  free(pids); jobs_reap(1);
  return status;
}

/* parse one pipeline starting at lexer pos; stops at ; && || & EOF */
static int parse_pipeline(Lexer *l, Pipeline *p){
  memset(p,0,sizeof *p);
  while(1){
    Cmd c; memset(&c,0,sizeof c);
    int saw=0;
    while(l->pos<l->n){
      Tok *t=&l->v[l->pos];
      if(t->kind==T_WORD){
        l->pos++; saw=1;
        if(c.argv.n==0&&is_assign(t->text)){ char *e=expand_word(t->text,NULL); sv_push(&c.assigns,e); continue; }
        /* alias expansion for first word, once */
        if(c.argv.n==0&&c.assigns.n==0){
          char *plain=expand_word(t->text,NULL);
          const char *al=kv_get(aliases,plain);
          if(al){ free(plain);
            Lexer sub; if(lex_line(al,&sub)==0){
              for(int k=0;k<sub.n&&sub.v[k].kind==T_WORD;k++){
                int g=0; char *e=expand_word(sub.v[k].text,&g);
                if(g) expand_glob(&c.argv,e), free(e); else sv_push(&c.argv,e);
              }
              lex_free(&sub); continue;
            }
          } else { int g=0; char *e=expand_word(t->text,&g);
            if(g) expand_glob(&c.argv,e), free(e); else sv_push(&c.argv,e);
            free(plain); continue; }
        }
        int g=0; char *e=expand_word(t->text,&g);
        if(g) expand_glob(&c.argv,e), free(e); else sv_push(&c.argv,e);
        continue;
      }
      if(t->kind==T_GT||t->kind==T_GTGT||t->kind==T_LT||t->kind==T_ERRGT||t->kind==T_ERRGTGT||t->kind==T_BOTHGT){
        TokKind k=t->kind; l->pos++;
        if(l->pos>=l->n||l->v[l->pos].kind!=T_WORD){ fprintf(stderr,"paw: redirect needs a file\n"); cmd_free(&c); return -1; }
        char *f=expand_word(l->v[l->pos].text,NULL); l->pos++; saw=1;
        if(k==T_LT){ free(c.in_file); c.in_file=f; }
        else if(k==T_ERRGT||k==T_ERRGTGT){ free(c.err_file); c.err_file=f; c.err_append=(k==T_ERRGTGT); }
        else { free(c.out_file); c.out_file=f; c.out_append=(k==T_GTGT); c.both=(k==T_BOTHGT); }
        continue;
      }
      break;
    }
    if(!saw&&c.argv.n==0&&c.assigns.n==0){ cmd_free(&c); break; }
    if(p->n+1>p->cap){ p->cap=p->cap?p->cap*2:4; p->v=xrealloc(p->v,sizeof(Cmd)*p->cap); }
    p->v[p->n++]=c;
    if(l->pos<l->n&&l->v[l->pos].kind==T_PIPE){ l->pos++; continue; }
    break;
  }
  return 0;
}
static void pipeline_free(Pipeline *p){ for(int i=0;i<p->n;i++) cmd_free(&p->v[i]); free(p->v); }

int run_line(const char *line){
  Lexer l; if(lex_line(line,&l)!=0){ lex_free(&l); last_status=2; return 2; }
  int status=last_status;
  while(l.pos<l.n&&l.v[l.pos].kind!=T_EOF&&!shell_exit){
    if(l.v[l.pos].kind==T_SEMI){ l.pos++; continue; }
    Pipeline p;
    if(parse_pipeline(&l,&p)!=0){ pipeline_free(&p); status=2; break; }
    int background=0; TokKind sep=T_EOF;
    if(l.pos<l.n){ sep=l.v[l.pos].kind;
      if(sep==T_BG){ background=1; l.pos++; }
      else if(sep==T_SEMI||sep==T_AND||sep==T_OR) l.pos++; }
    if(p.n){ status=exec_pipeline(&p,background,line); last_status=status; }
    pipeline_free(&p);
    if(sep==T_AND&&status!=0){
      /* skip next pipeline */
      Pipeline skip; if(parse_pipeline(&l,&skip)==0) pipeline_free(&skip);
      if(l.pos<l.n&&(l.v[l.pos].kind==T_SEMI||l.v[l.pos].kind==T_AND||l.v[l.pos].kind==T_OR||l.v[l.pos].kind==T_BG)) l.pos++;
    } else if(sep==T_OR&&status==0){
      Pipeline skip; if(parse_pipeline(&l,&skip)==0) pipeline_free(&skip);
      if(l.pos<l.n&&(l.v[l.pos].kind==T_SEMI||l.v[l.pos].kind==T_AND||l.v[l.pos].kind==T_OR||l.v[l.pos].kind==T_BG)) l.pos++;
    }
  }
  lex_free(&l);
  return status;
}

/* ---------- own line editor: history arrows, tab completion ---------- */
static struct termios orig_termios;
static void term_raw(void){
  tcgetattr(0,&orig_termios); struct termios raw=orig_termios;
  raw.c_lflag&=~(ECHO|ICANON); raw.c_cc[VMIN]=1; raw.c_cc[VTIME]=0;
  tcsetattr(0,TCSANOW,&raw);
}
static void term_restore(void){ tcsetattr(0,TCSANOW,&orig_termios); }
static void redraw(const char *prompt, Str *line, size_t cur){
  printf("\r\033[K%s%s",prompt,line->buf?line->buf:"");
  size_t back=(line->len-cur);
  if(back) printf("\033[%zuD",back);
  fflush(stdout);
}
static void complete_word(Str *line, size_t *cur){
  size_t start=*cur;
  while(start>0&&line->buf[start-1]!=' '&&line->buf[start-1]!='\t') start--;
  char *prefix=xstrndup(line->buf+start,*cur-start);
  StrVec hits={0};
  if(start==0){ for(int i=0;builtin_names[i];i++) if(!strncmp(builtin_names[i],prefix,strlen(prefix))) sv_push(&hits,xstrdup(builtin_names[i])); }
  const char *slash=strrchr(prefix,'/');
  char *dir=slash?xstrndup(prefix,slash-prefix?slash-prefix:1):xstrdup(".");
  const char *base=slash?slash+1:prefix;
  DIR *d=opendir(dir);
  if(d){ struct dirent *e;
    while((e=readdir(d))){ if(!strncmp(e->d_name,base,strlen(base))){
      Str s={0}; if(slash){ str_puts(&s,dir); str_putc(&s,'/'); } str_puts(&s,e->d_name);
      struct stat st; if(stat(s.buf,&st)==0&&S_ISDIR(st.st_mode)) str_putc(&s,'/');
      sv_push(&hits,s.buf); } }
    closedir(d);
  }
  free(dir);
  if(hits.n==1){
    /* replace prefix with the single hit plus a space */
    Str nl={0};
    for(size_t i=0;i<start;i++) str_putc(&nl,line->buf[i]);
    str_puts(&nl,hits.v[0]);
    if(!hits.v[0][strlen(hits.v[0])-1]||hits.v[0][strlen(hits.v[0])-1]!='/') str_putc(&nl,' ');
    size_t newcur=nl.len;
    for(size_t i=*cur;i<line->len;i++) str_putc(&nl,line->buf[i]);
    free(line->buf); *line=nl; *cur=newcur;
  } else if(hits.n>1){
    printf("\n"); for(int i=0;i<hits.n;i++) printf("%s  ",hits.v[i]); printf("\n");
  }
  sv_free(&hits); free(prefix);
}
static char *read_line_editor(const char *prompt){
  printf("%s",prompt); fflush(stdout);
  Str line={0}; size_t cur=0; int hist_idx=history.n;
  char *saved=NULL;
  term_raw();
  while(1){
    char ch; ssize_t r=read(0,&ch,1);
    if(r<=0){ term_restore(); free(line.buf); free(saved); return NULL; }
    if(ch=='\n'||ch=='\r'){ printf("\n"); break; }
    if(ch==4){ if(line.len==0){ term_restore(); free(line.buf); free(saved); printf("\n"); return NULL; } continue; }
    if(ch==3){ printf("^C\n"); line.len=0; if(line.buf)line.buf[0]=0; cur=0; printf("%s",prompt); fflush(stdout); continue; }
    if(ch==1){ cur=0; redraw(prompt,&line,cur); continue; }
    if(ch==5){ cur=line.len; redraw(prompt,&line,cur); continue; }
    if(ch==11){ line.len=cur; if(line.buf)line.buf[cur]=0; redraw(prompt,&line,cur); continue; }
    if(ch==21){ line.len=0; if(line.buf)line.buf[0]=0; cur=0; redraw(prompt,&line,cur); continue; }
    if(ch==12){ printf("\033[H\033[2J"); redraw(prompt,&line,cur); continue; }
    if(ch=='\t'){ complete_word(&line,&cur); redraw(prompt,&line,cur); continue; }
    if(ch==27){
      char seq[2]; if(read(0,&seq[0],1)<=0) continue; if(read(0,&seq[1],1)<=0) continue;
      if(seq[0]=='['&&seq[1]=='A'){ /* up */
        if(hist_idx>0){ if(hist_idx==history.n){ free(saved); saved=xstrdup(line.buf?line.buf:""); }
          hist_idx--; free(line.buf); line.buf=xstrdup(history.v[hist_idx]); line.len=strlen(line.buf); line.cap=line.len+1; cur=line.len; }
      } else if(seq[0]=='['&&seq[1]=='B'){ /* down */
        if(hist_idx<history.n){ hist_idx++;
          free(line.buf);
          line.buf=xstrdup(hist_idx==history.n?(saved?saved:""):history.v[hist_idx]);
          line.len=strlen(line.buf); line.cap=line.len+1; cur=line.len; }
      } else if(seq[0]=='['&&seq[1]=='C'){ if(cur<line.len)cur++; }
      else if(seq[0]=='['&&seq[1]=='D'){ if(cur>0)cur--; }
      else if(seq[0]=='['&&seq[1]=='H'){ cur=0; }
      else if(seq[0]=='['&&seq[1]=='F'){ cur=line.len; }
      redraw(prompt,&line,cur); continue;
    }
    if(ch==127||ch==8){
      if(cur>0){ memmove(line.buf+cur-1,line.buf+cur,line.len-cur+1); line.len--; cur--; }
      redraw(prompt,&line,cur); continue;
    }
    if((unsigned char)ch>=32){
      if(line.len+2>line.cap){ line.cap=line.cap?line.cap*2:64; line.buf=xrealloc(line.buf,line.cap); }
      memmove(line.buf+cur+1,line.buf+cur,line.len-cur+1);
      line.buf[cur]=ch; line.len++; cur++;
      redraw(prompt,&line,cur); continue;
    }
  }
  term_restore(); free(saved);
  return line.buf?line.buf:xstrdup("");
}

/* ---------- main ---------- */
static int run_script(const char *path){
  FILE *f=fopen(path,"r");
  if(!f){ fprintf(stderr,"paw: %s: %s\n",path,strerror(errno)); return 127; }
  char *line=NULL; size_t cap=0; ssize_t r; int st=0;
  while(!shell_exit&&(r=getline(&line,&cap,f))>0){
    while(r>0&&line[r-1]=='\n') line[--r]=0;
    if(r>1&&line[0]=='#'&&line[1]=='!') continue;
    st=run_line(line);
  }
  free(line); fclose(f);
  return shell_exit?exit_code:st;
}
int main(int argc,char **argv){
  signal(SIGINT,SIG_IGN); signal(SIGQUIT,SIG_IGN); signal(SIGTSTP,SIG_IGN);
  kv_set(&vars,"PAW_SHELL",PAW_VERSION);
  char cwd[4096]; if(getcwd(cwd,sizeof cwd)) kv_set(&vars,"PWD",cwd);
  history_load();
  if(argc>1&&!strcmp(argv[1],"--version")){ printf("paw shell %s - developed by Antler & Paw Labs\n",PAW_VERSION); return 0; }
  if(argc>1&&!strcmp(argv[1],"--help")){
    printf("Usage: paw [--version] [-c command] [script.pawsh]\n");
    printf("Paw Shell - developed by Antler & Paw Labs. Own shell, not bash/fish/zsh.\n");
    return 0;
  }
  if(argc>2&&!strcmp(argv[1],"-c")){ int st=run_line(argv[2]); return shell_exit?exit_code:st; }
  if(argc>1) return run_script(argv[1]);
  interactive=isatty(0);
  if(interactive) printf("Paw Shell %s - developed by Antler & Paw Labs. Type help.\n",PAW_VERSION);
  while(!shell_exit){
    jobs_reap(1);
    char *line;
    if(interactive) line=read_line_editor("paw> ");
    else { char *buf=NULL; size_t cap=0; ssize_t r=getline(&buf,&cap,stdin);
      if(r<0){ free(buf); break; } while(r>0&&buf[r-1]=='\n') buf[--r]=0; line=buf; }
    if(!line) break;
    history_add(line);
    last_status=run_line(line);
    free(line);
  }
  return shell_exit?exit_code:last_status;
}

/* PawLang REPL - developed by Antler & Paw Labs.
   Fully original interactive PawLang evaluator: own lexer, parser
   and tree-walking interpreter for the PawLang subset used at the
   prompt (int/string/bool, let, assignment, if/else, while, fn,
   recursion, print/say/task/spawn and string builtins).
   Honest gap: this is not the self-hosted pawc compiler and does
   not cover arrays or file IO yet; compiled PawLang programs still
   go through pawc. No GNU code, no foreign REPL engine. */
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <unistd.h>

typedef enum { V_INT,V_STR,V_BOOL,V_VOID } VType;
typedef struct { VType t; long i; char *s; } Val;
static Val v_int(long i){ Val v={V_INT,i,NULL}; return v; }
static Val v_bool(int i){ Val v={V_BOOL,!!i,NULL}; return v; }
static Val v_str(const char *s){ Val v={V_STR,0,strdup(s?s:"")}; return v; }
static Val v_void(void){ Val v={V_VOID,0,NULL}; return v; }
static void v_free(Val *v){ free(v->s); v->s=NULL; }
static Val v_clone(Val v){ if(v.t==V_STR) return v_str(v.s); return v; }
static void v_print(Val v){
  if(v.t==V_INT) printf("%ld",v.i);
  else if(v.t==V_BOOL) printf("%s",v.i?"true":"false");
  else if(v.t==V_STR) printf("%s",v.s);
}

/* environment: stack of scopes */
typedef struct Var { char *name; Val val; struct Var *next; } Var;
typedef struct Scope { Var *vars; struct Scope *next; } Scope;
static Scope *scope=NULL;
static void scope_push(void){ Scope *s=calloc(1,sizeof *s); s->next=scope; scope=s; }
static void scope_pop(void){ Scope *s=scope; scope=s->next;
  while(s->vars){ Var *n=s->vars->next; free(s->vars->name); v_free(&s->vars->val); free(s->vars); s->vars=n; }
  free(s); }
static Var *var_find(const char *name){ for(Scope *s=scope;s;s=s->next) for(Var *v=s->vars;v;v=v->next) if(!strcmp(v->name,name)) return v; return NULL; }
static void var_set_local(const char *name,Val val){
  for(Var *v=scope->vars;v;v=v->next) if(!strcmp(v->name,name)){ v_free(&v->val); v->val=v_clone(val); return; }
  Var *v=calloc(1,sizeof *v); v->name=strdup(name); v->val=v_clone(val); v->next=scope->vars; scope->vars=v;
}
static int var_assign(const char *name,Val val){ Var *v=var_find(name); if(!v) return 0; v_free(&v->val); v->val=v_clone(val); return 1; }

/* lexer */
typedef enum { TK_EOF,TK_INT,TK_STR,TK_ID,TK_SYM } TkKind;
typedef struct { TkKind kind; long i; char *text; } Token;
typedef struct { Token *v; int n,cap,pos; } Tokens;
static char repl_error[256];
static int failed=0;
static void fail(const char *msg){ if(!failed){ snprintf(repl_error,sizeof repl_error,"%s",msg); failed=1; } }
static void tok_push(Tokens *t,TkKind k,long i,char *text){
  if(t->n+1>t->cap){ t->cap=t->cap?t->cap*2:64; t->v=realloc(t->v,sizeof(Token)*t->cap); }
  t->v[t->n].kind=k; t->v[t->n].i=i; t->v[t->n].text=text; t->n++;
}
static int lex_paw(const char *s,Tokens *t){
  memset(t,0,sizeof *t);
  for(size_t i=0;s[i];){
    if(isspace((unsigned char)s[i])){ i++; continue; }
    if(s[i]=='/'&&s[i+1]=='/'){ while(s[i]&&s[i]!='\n') i++; continue; }
    if(isdigit((unsigned char)s[i])){ char *end; long v=strtol(s+i,&end,10); tok_push(t,TK_INT,v,NULL); i=end-s; continue; }
    if(s[i]=='"'){ i++; size_t cap=32,len=0; char *buf=malloc(cap);
      while(s[i]&&s[i]!='"'){ char c=s[i++];
        if(c=='\\'&&s[i]){ char e=s[i++]; c=e=='n'?'\n':e=='t'?'\t':e; }
        if(len+2>cap){cap*=2;buf=realloc(buf,cap);} buf[len++]=c; }
      if(!s[i]){ free(buf); fail("unterminated string"); return -1; }
      i++; buf[len]=0; tok_push(t,TK_STR,0,buf); continue; }
    if(isalpha((unsigned char)s[i])||s[i]=='_'){ size_t st=i; while(isalnum((unsigned char)s[i])||s[i]=='_') i++;
      tok_push(t,TK_ID,0,strndup(s+st,i-st)); continue; }
    const char *two[]={"->","==","!=","<=",">=","&&","||",NULL};
    int matched=0;
    for(int k=0;two[k];k++) if(s[i]==two[k][0]&&s[i+1]==two[k][1]){ tok_push(t,TK_SYM,0,strdup(two[k])); i+=2; matched=1; break; }
    if(matched) continue;
    if(strchr("(){}[];,:=<>+-*/%!.",s[i])){ char tmp[2]={s[i],0}; tok_push(t,TK_SYM,0,strdup(tmp)); i++; continue; }
    fail("unexpected character"); return -1;
  }
  tok_push(t,TK_EOF,0,NULL); return 0;
}
static void tok_free(Tokens *t){ for(int i=0;i<t->n;i++) free(t->v[i].text); free(t->v); }
static Token *peek(Tokens *t){ return &t->v[t->pos<t->n?t->pos:t->n-1]; }
static int accept_sym(Tokens *t,const char *s){ Token *p=peek(t); if(p->kind==TK_SYM&&p->text&&!strcmp(p->text,s)){ t->pos++; return 1; } return 0; }
static int accept_id(Tokens *t,const char *s){ Token *p=peek(t); if(p->kind==TK_ID&&p->text&&!strcmp(p->text,s)){ t->pos++; return 1; } return 0; }
static int expect_sym(Tokens *t,const char *s){ if(accept_sym(t,s)) return 1; char buf[128]; snprintf(buf,sizeof buf,"expected '%s'",s); fail(buf); return 0; }

/* functions: stored token ranges in a kept token stream */
typedef struct Func { char *name; char **params; int nparams; Tokens body; struct Func *next; } Func;
static Func *funcs=NULL;
static Func *func_find(const char *n){ for(Func *f=funcs;f;f=f->next) if(!strcmp(f->name,n)) return f; return NULL; }

static Val eval_expr(Tokens *t);
static int exec_block(Tokens *t, Val *ret); /* returns 1 if return hit */
static int exec_stmt(Tokens *t, Val *ret, int *echoed);

static Val call_builtin(const char *name, Val *args, int n, int *handled){
  *handled=1;
  if(!strcmp(name,"print")||!strcmp(name,"say")||!strcmp(name,"task")||!strcmp(name,"spawn")){
    if(!strcmp(name,"say")) printf("[say] ");
    if(!strcmp(name,"task")) printf("[task] ");
    if(!strcmp(name,"spawn")) printf("[spawn] ");
    for(int i=0;i<n;i++){ if(i) printf(" "); v_print(args[i]); }
    printf("\n"); return v_void();
  }
  if(!strcmp(name,"len")&&n==1&&args[0].t==V_STR) return v_int((long)strlen(args[0].s));
  if(!strcmp(name,"int_to_str")&&n==1){ char buf[64]; snprintf(buf,sizeof buf,"%ld",args[0].i); return v_str(buf); }
  if(!strcmp(name,"str_to_int")&&n==1) return v_int(strtol(args[0].s,NULL,10));
  if(!strcmp(name,"chr")&&n==1){ char buf[2]={(char)args[0].i,0}; return v_str(buf); }
  if(!strcmp(name,"char_at")&&n==2&&args[0].t==V_STR){ long i=args[1].i;
    if(i<0||i>=(long)strlen(args[0].s)){ fail("char_at out of bounds"); return v_void(); }
    return v_int((unsigned char)args[0].s[i]); }
  if(!strcmp(name,"substr")&&n==3&&args[0].t==V_STR){
    long start=args[1].i,len=args[2].i,total=(long)strlen(args[0].s);
    if(start<0)start=0; if(start>total)start=total; if(len<0)len=0; if(start+len>total)len=total-start;
    char *out=strndup(args[0].s+start,len); Val v={V_STR,0,out}; return v; }
  *handled=0; return v_void();
}
static Val eval_primary(Tokens *t){
  Token *p=peek(t);
  if(p->kind==TK_INT){ t->pos++; return v_int(p->i); }
  if(p->kind==TK_STR){ t->pos++; return v_str(p->text); }
  if(accept_sym(t,"(")){ Val v=eval_expr(t); expect_sym(t,")"); return v; }
  if(accept_sym(t,"!")){ Val v=eval_primary(t); int r=!v.i; v_free(&v); return v_bool(r); }
  if(accept_sym(t,"-")){ Val v=eval_primary(t); long r=-v.i; v_free(&v); return v_int(r); }
  if(p->kind==TK_ID){
    char *name=strdup(p->text); t->pos++;
    if(!strcmp(name,"true")){ free(name); return v_bool(1); }
    if(!strcmp(name,"false")){ free(name); return v_bool(0); }
    if(accept_sym(t,"(")){
      Val args[16]; int n=0;
      if(!accept_sym(t,")")){
        while(1){ if(n<16) args[n++]=eval_expr(t); else { Val tmp=eval_expr(t); v_free(&tmp); }
          if(accept_sym(t,",")) continue; expect_sym(t,")"); break; }
      }
      int handled=0; Val r=call_builtin(name,args,n,&handled);
      if(!handled){
        Func *f=func_find(name);
        if(!f){ char buf[160]; snprintf(buf,sizeof buf,"unknown function '%s'",name); fail(buf); r=v_void(); }
        else {
          scope_push();
          for(int i=0;i<f->nparams;i++) var_set_local(f->params[i], i<n?args[i]:v_int(0));
          Tokens body=f->body; body.pos=0; Val ret=v_void();
          exec_block(&body,&ret);
          scope_pop(); r=ret;
        }
      }
      for(int i=0;i<n;i++) v_free(&args[i]);
      free(name); return r;
    }
    Var *v=var_find(name);
    if(!v){ char buf[160]; snprintf(buf,sizeof buf,"unknown variable '%s'",name); fail(buf); free(name); return v_void(); }
    Val r=v_clone(v->val); free(name); return r;
  }
  fail("expected expression"); t->pos++; return v_void();
}
static Val eval_mul(Tokens *t){
  Val l=eval_primary(t);
  while(peek(t)->kind==TK_SYM&&peek(t)->text&&(!strcmp(peek(t)->text,"*")||!strcmp(peek(t)->text,"/")||!strcmp(peek(t)->text,"%"))){
    char op=peek(t)->text[0]; t->pos++; Val r=eval_primary(t);
    if(op=='*') l.i*=r.i;
    else if(r.i==0){ fail("division by zero"); }
    else if(op=='/') l.i/=r.i; else l.i%=r.i;
    v_free(&r);
  }
  return l;
}
static Val eval_add(Tokens *t){
  Val l=eval_mul(t);
  while(peek(t)->kind==TK_SYM&&peek(t)->text&&(!strcmp(peek(t)->text,"+")||!strcmp(peek(t)->text,"-"))){
    char op=peek(t)->text[0]; t->pos++; Val r=eval_mul(t);
    if(op=='+'&&l.t==V_STR&&r.t==V_STR){
      char *joined=malloc(strlen(l.s)+strlen(r.s)+1); strcpy(joined,l.s); strcat(joined,r.s);
      v_free(&l); l.t=V_STR; l.s=joined;
    } else if(op=='+') l.i+=r.i; else l.i-=r.i;
    v_free(&r);
  }
  return l;
}
static Val eval_cmp(Tokens *t){
  Val l=eval_add(t);
  while(peek(t)->kind==TK_SYM&&peek(t)->text){
    const char *op=peek(t)->text;
    if(strcmp(op,"==")&&strcmp(op,"!=")&&strcmp(op,"<")&&strcmp(op,">")&&strcmp(op,"<=")&&strcmp(op,">=")) break;
    char opbuf[3]; snprintf(opbuf,sizeof opbuf,"%s",op); t->pos++; Val r=eval_add(t);
    int res;
    if(l.t==V_STR&&r.t==V_STR){ int c=strcmp(l.s,r.s);
      res=!strcmp(opbuf,"==")?c==0:!strcmp(opbuf,"!=")?c!=0:!strcmp(opbuf,"<")?c<0:!strcmp(opbuf,">")?c>0:!strcmp(opbuf,"<=")?c<=0:c>=0;
    } else res=!strcmp(opbuf,"==")?l.i==r.i:!strcmp(opbuf,"!=")?l.i!=r.i:!strcmp(opbuf,"<")?l.i<r.i:!strcmp(opbuf,">")?l.i>r.i:!strcmp(opbuf,"<=")?l.i<=r.i:l.i>=r.i;
    v_free(&l); v_free(&r); l=v_bool(res);
  }
  return l;
}
static Val eval_expr(Tokens *t){
  Val l=eval_cmp(t);
  while(peek(t)->kind==TK_SYM&&peek(t)->text&&(!strcmp(peek(t)->text,"&&")||!strcmp(peek(t)->text,"||"))){
    int is_and=!strcmp(peek(t)->text,"&&"); t->pos++; Val r=eval_cmp(t);
    int res=is_and?(l.i&&r.i):(l.i||r.i); v_free(&l); v_free(&r); l=v_bool(res);
  }
  return l;
}
static void skip_type(Tokens *t){
  if(peek(t)->kind==TK_ID) t->pos++;
  if(accept_sym(t,"[")) expect_sym(t,"]");
}
static int exec_stmt(Tokens *t, Val *ret, int *echoed){
  if(echoed)*echoed=0;
  if(accept_sym(t,";")) return 0;
  if(accept_id(t,"let")){
    Token *name=peek(t); if(name->kind!=TK_ID){ fail("let needs a name"); return 0; }
    char *n=strdup(name->text); t->pos++;
    if(accept_sym(t,":")) skip_type(t);
    Val v=v_int(0);
    if(accept_sym(t,"=")) v=eval_expr(t);
    expect_sym(t,";"); var_set_local(n,v); v_free(&v); free(n); return 0;
  }
  if(accept_id(t,"if")){
    expect_sym(t,"("); Val c=eval_expr(t); expect_sym(t,")");
    int cond=c.i; v_free(&c);
    if(cond){ if(exec_block(t,ret)) { /* still need to skip else below */ 
        if(accept_id(t,"else")){ Tokens skip=*t; (void)skip; 
          /* skip else block by brace counting */
          if(accept_sym(t,"{")){ int depth=1; while(depth&&peek(t)->kind!=TK_EOF){ if(accept_sym(t,"{"))depth++; else if(accept_sym(t,"}"))depth--; else t->pos++; } }
        } return 1; } }
    else {
      /* skip then-block */
      if(accept_sym(t,"{")){ int depth=1; while(depth&&peek(t)->kind!=TK_EOF){ if(accept_sym(t,"{"))depth++; else if(accept_sym(t,"}"))depth--; else t->pos++; } }
      if(accept_id(t,"else")) return exec_block(t,ret);
      return 0;
    }
    if(accept_id(t,"else")){
      if(accept_sym(t,"{")){ int depth=1; while(depth&&peek(t)->kind!=TK_EOF){ if(accept_sym(t,"{"))depth++; else if(accept_sym(t,"}"))depth--; else t->pos++; } }
    }
    return 0;
  }
  if(accept_id(t,"while")){
    int cond_start=t->pos;
    while(1){
      t->pos=cond_start; expect_sym(t,"("); Val c=eval_expr(t); expect_sym(t,")");
      int cond=c.i; v_free(&c);
      if(!cond){
        if(accept_sym(t,"{")){ int depth=1; while(depth&&peek(t)->kind!=TK_EOF){ if(accept_sym(t,"{"))depth++; else if(accept_sym(t,"}"))depth--; else t->pos++; } }
        break;
      }
      int body_start=t->pos;
      if(exec_block(t,ret)) return 1;
      if(failed) break;
      (void)body_start;
    }
    return 0;
  }
  if(accept_id(t,"return")){
    if(!accept_sym(t,";")){ *ret=eval_expr(t); expect_sym(t,";"); }
    return 1;
  }
  if(accept_id(t,"fn")){
    Token *name=peek(t); if(name->kind!=TK_ID){ fail("fn needs a name"); return 0; }
    char *n=strdup(name->text); t->pos++;
    expect_sym(t,"(");
    char **params=NULL; int np=0;
    if(!accept_sym(t,")")){
      while(1){ Token *pn=peek(t); if(pn->kind==TK_ID){ params=realloc(params,sizeof(char*)*(np+1)); params[np++]=strdup(pn->text); t->pos++; }
        if(accept_sym(t,":")) skip_type(t);
        if(accept_sym(t,",")) continue; expect_sym(t,")"); break; }
    }
    if(accept_sym(t,"->")) skip_type(t);
    /* capture body tokens including braces */
    Tokens body={0}; int depth=0;
    do { Token *tk=peek(t);
      if(tk->kind==TK_SYM&&tk->text&&!strcmp(tk->text,"{")) depth++;
      if(tk->kind==TK_SYM&&tk->text&&!strcmp(tk->text,"}")) depth--;
      tok_push(&body,tk->kind,tk->i,tk->text?strdup(tk->text):NULL); t->pos++;
    } while(depth>0&&peek(t)->kind!=TK_EOF);
    tok_push(&body,TK_EOF,0,NULL);
    Func *old=func_find(n);
    if(old){ old->params=params; old->nparams=np; old->body=body; }
    else { Func *f=calloc(1,sizeof *f); f->name=n; f->params=params; f->nparams=np; f->body=body; f->next=funcs; funcs=f; n=NULL; }
    free(n);
    printf("fn defined\n");
    return 0;
  }
  /* assignment lookahead */
  if(peek(t)->kind==TK_ID&&t->pos+1<t->n&&t->v[t->pos+1].kind==TK_SYM&&t->v[t->pos+1].text&&!strcmp(t->v[t->pos+1].text,"=")){
    char *n=strdup(peek(t)->text); t->pos+=2; Val v=eval_expr(t); expect_sym(t,";");
    if(!var_assign(n,v)) var_set_local(n,v);
    v_free(&v); free(n); return 0;
  }
  Val v=eval_expr(t);
  int had_semi=accept_sym(t,";");
  if(v.t!=V_VOID&&!had_semi){ v_print(v); printf("\n"); if(echoed)*echoed=1; }
  v_free(&v);
  return 0;
}
static int exec_block(Tokens *t, Val *ret){
  if(!accept_sym(t,"{")){ int e=0; return exec_stmt(t,ret,&e); }
  scope_push();
  int returned=0;
  while(peek(t)->kind!=TK_EOF&&!(peek(t)->kind==TK_SYM&&peek(t)->text&&!strcmp(peek(t)->text,"}"))){
    int e=0; if(exec_stmt(t,ret,&e)){ returned=1; break; }
    if(failed) break;
  }
  expect_sym(t,"}");
  scope_pop();
  return returned;
}
static int repl_eval(const char *src){
  Tokens t; failed=0; repl_error[0]=0;
  if(lex_paw(src,&t)!=0){ fprintf(stderr,"pawlang error: %s\n",repl_error); tok_free(&t); return 1; }
  Val ret=v_void();
  while(peek(&t)->kind!=TK_EOF&&!failed){
    int echoed=0;
    if(exec_stmt(&t,&ret,&echoed)) break;
  }
  if(failed) fprintf(stderr,"pawlang error: %s\n",repl_error);
  v_free(&ret); tok_free(&t);
  return failed?1:0;
}
static int brace_balance(const char *s){
  int depth=0,in_str=0;
  for(size_t i=0;s[i];i++){
    if(in_str){ if(s[i]=='"') in_str=0; continue; }
    if(s[i]=='"') in_str=1;
    else if(s[i]=='{') depth++;
    else if(s[i]=='}') depth--;
  }
  return depth;
}
int pawlang_repl(void){
  if(!scope) scope_push();
  int tty=isatty(0);
  if(tty){
    printf("PawLang REPL - developed by Antler & Paw Labs\n");
    printf("Original evaluator, not the pawc compiler. :help for commands, :quit to leave.\n");
  }
  char *acc=NULL; size_t acc_len=0;
  char *line=NULL; size_t cap=0;
  while(1){
    if(tty){ printf(acc?"...> ":"pawlang> "); fflush(stdout); }
    ssize_t r=getline(&line,&cap,stdin);
    if(r<0) break;
    while(r>0&&(line[r-1]=='\n'||line[r-1]=='\r')) line[--r]=0;
    if(!acc&&line[0]==':'){
      if(!strcmp(line,":quit")||!strcmp(line,":exit")) break;
      if(!strcmp(line,":help")){
        printf(":help :quit :vars :clear\n");
        printf("Try: let x: int = 40;  x + 2  print(\"hi\")  fn f(n: int) -> int { return n * 2; }  f(21)\n");
        printf("Multiline: open a { block and keep typing until it closes.\n");
        continue;
      }
      if(!strcmp(line,":vars")){
        for(Scope *s=scope;s;s=s->next) for(Var *v=s->vars;v;v=v->next){ printf("%s = ",v->name); v_print(v->val); printf("\n"); }
        continue;
      }
      if(!strcmp(line,":clear")){ printf("\033[H\033[2J"); continue; }
      printf("unknown REPL command, try :help\n"); continue;
    }
    size_t need=acc_len+strlen(line)+2;
    acc=realloc(acc,need); if(!acc_len) acc[0]=0;
    strcat(acc,line); strcat(acc,"\n"); acc_len=strlen(acc);
    if(brace_balance(acc)>0) continue;
    repl_eval(acc);
    free(acc); acc=NULL; acc_len=0;
  }
  free(acc); free(line);
  if(tty) printf("\n");
  return 0;
}
int pawlang_eval_once(const char *src){
  if(!scope) scope_push();
  return repl_eval(src);
}

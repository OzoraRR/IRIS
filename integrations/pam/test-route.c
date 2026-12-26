// Isolated PAM simulation. Does not touch a system service or real credentials.
#include <security/pam_appl.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
static int answer(int n,const struct pam_message **m,struct pam_response **out,void *data) {
    if(n!=1 || m[0]->msg_style!=PAM_PROMPT_ECHO_OFF) return PAM_CONV_ERR;
    *out=calloc(1,sizeof(**out));
    (*out)->resp=strdup(data);
    return PAM_SUCCESS;
}
int main(int argc,char **argv) {
    if(argc!=2) return 1;
    for(int i=0;i<8;i++) {
        struct pam_conv conv={answer,(i&1)?"example":""};
        pam_handle_t *p=NULL;
        int rc=pam_start_confdir((i&2)?"face":"password",(i&4)?"other":"iris_demo",&conv,argv[1],&p);
        if(rc!=PAM_SUCCESS) return 2;
        rc=pam_authenticate(p,0);
        int expected=((i&2)!=0)==((i&5)==0);
        if((rc==PAM_SUCCESS)!=expected) {fprintf(stderr,"Route test %d failed (%d)\n",i,rc);return 3;}
        pam_end(p,rc);
    }
    puts("8 isolated PAM routing tests passed");
}

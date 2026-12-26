// SDDM-only selector. No credential comparison, logging or authorization.
// PAM ignores SUCCESS here and still requires a successful Howdy check.
// Nonempty input stays in PAM for system-login's try_first_pass.
#include <security/pam_modules.h>
#include <security/pam_ext.h>
#include <string.h>
PAM_EXTERN int pam_sm_authenticate(pam_handle_t *pamh, int flags, int argc, const char **argv) {
    (void)flags; (void)argc; (void)argv;
    const char *user = NULL;
    const char *token = NULL;
    if (pam_get_user(pamh, &user, NULL) != PAM_SUCCESS || !user || strcmp(user, "iris_demo"))
        return PAM_IGNORE;
    if (pam_get_authtok(pamh, PAM_AUTHTOK, &token, NULL) != PAM_SUCCESS || !token || token[0])
        return PAM_IGNORE;
    return PAM_SUCCESS;
}
PAM_EXTERN int pam_sm_setcred(pam_handle_t *pamh, int flags, int argc, const char **argv) {
    (void)pamh; (void)flags; (void)argc; (void)argv;
    return PAM_SUCCESS;
}

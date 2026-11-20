"""Request private macOS device-owner authentication for one review."""

import os
import pwd
from threading import Event


def authenticate_review(reason: str) -> str | None:
    import LocalAuthentication as authentication

    uid = os.geteuid()
    if not uid or os.stat("/dev/console").st_uid != uid:
        return None
    context = authentication.LAContext.alloc().init()
    policy = authentication.LAPolicyDeviceOwnerAuthentication
    context.setTouchIDAuthenticationAllowableReuseDuration_(0)
    try:
        available, _ = context.canEvaluatePolicy_error_(policy, None)
        if not available:
            return None
        finished = Event()
        authenticated = False

        def completion(success: bool, _error: object) -> None:
            nonlocal authenticated
            authenticated = success
            finished.set()

        context.evaluatePolicy_localizedReason_reply_(policy, reason, completion)
        if not finished.wait(90) or not authenticated or os.stat("/dev/console").st_uid != uid:
            return None
        return f"{pwd.getpwuid(uid).pw_name} (macOS UID {uid})"
    finally:
        context.invalidate()

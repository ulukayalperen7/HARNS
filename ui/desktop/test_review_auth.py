"""Device authentication can supply only the current local account."""

import sys
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

if sys.platform == "darwin":
    import review_auth


@skipUnless(sys.platform == "darwin", "macOS device authentication")
class ReviewAuthenticationTests(TestCase):
    def test_missing_native_authentication_fails_closed(self):
        with patch.dict(sys.modules, {"LocalAuthentication": None}):
            assert review_auth.authenticate_review("Reject this study.") is None

    def test_policy_result_is_bound_to_the_active_console_account(self):
        class Context:
            def __init__(self, allowed):
                self.allowed = allowed
                self.methods = []

            def setTouchIDAuthenticationAllowableReuseDuration_(self, duration):
                assert duration == 0

            def canEvaluatePolicy_error_(self, policy, error):
                return policy == 1 and error is None, None

            def evaluatePolicy_localizedReason_reply_(self, policy, reason, reply):
                self.methods.append((policy, reason))
                reply(self.allowed, None)

            def invalidate(self):
                self.methods.append("invalidated")

        for allowed, before, after, result in (
            (True, 501, 501, "reviewer (macOS UID 501)"),
            (False, 501, 501, None),
            (True, 502, 502, None),
            (True, 501, 502, None),
            (True, 501, None, None),
        ):
            with self.subTest(allowed=allowed, before=before, after=after):
                context = Context(allowed)
                allocation = SimpleNamespace(init=lambda context=context: context)
                wrapper = SimpleNamespace(
                    LAContext=SimpleNamespace(alloc=lambda allocation=allocation: allocation),
                    LAPolicyDeviceOwnerAuthentication=1,
                )
                users = iter((before, after))

                def console_owner(_path, users=users):
                    user = next(users)
                    if user is None:
                        raise FileNotFoundError("/dev/console")
                    return SimpleNamespace(st_uid=user)

                os = SimpleNamespace(
                    geteuid=lambda: 501,
                    stat=console_owner,
                )
                pwd = SimpleNamespace(getpwuid=lambda _uid: SimpleNamespace(pw_name="reviewer"))
                with (
                    patch.dict(sys.modules, {"LocalAuthentication": wrapper}),
                    patch.object(review_auth, "os", os),
                    patch.object(review_auth, "pwd", pwd),
                ):
                    assert review_auth.authenticate_review("Reject this study.") == result
                assert context.methods == (
                    [(1, "Reject this study."), "invalidated"] if before == 501 else []
                )

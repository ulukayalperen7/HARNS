"""Windows Hello can authorize only the current console account."""

import sys
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

if sys.platform == "win32":
    import windows_review_auth as auth


@skipUnless(sys.platform == "win32", "Windows Hello desktop interop")
class WindowsReviewAuthenticationTests(TestCase):
    def test_unsupported_windows_never_offers_native_review(self):
        with patch.object(sys, "getwindowsversion", return_value=SimpleNamespace(build=21999)):
            assert auth.windows_authenticator(lambda: None) is None

    def test_identity_requires_verification_and_unchanged_console_account(self):
        first = (3, "S-1-5-21-100-200-300-1001", 42)
        other_user = (3, "S-1-5-21-100-200-300-1002", 43)
        for initial, final, verified, expected in (
            (first, first, True, f"Windows SID {first[1]}"),
            (first, first, False, None),
            (first, other_user, True, None),
            (first, (3, first[1], 43), True, None),
            (first, (4, first[1], 42), True, None),
            (first, None, True, None),
            (None, None, True, None),
        ):
            with (
                self.subTest(initial=initial, final=final, verified=verified),
                patch.object(auth, "_window_handle", return_value=99),
                patch.object(auth, "_console_owner", side_effect=[initial, final]),
                patch.object(auth, "_verified", return_value=verified) as prompt,
            ):
                verify = auth.windows_authenticator(lambda: None)
                assert verify("Save this review.") == expected
                if initial is not None:
                    prompt.assert_called_once_with(99, "Save this review.")
                else:
                    prompt.assert_not_called()

    def test_failed_prompt_releases_slot_and_concurrent_prompt_is_denied(self):
        identity = (3, "S-1-5-21-100-200-300-1001", 42)
        verify = auth.windows_authenticator(lambda: None)

        def competing_prompt(_hwnd, _reason):
            assert verify("Second request.") is None
            raise OSError("Windows Hello unavailable")

        with (
            patch.object(auth, "_window_handle", return_value=99),
            patch.object(auth, "_console_owner", return_value=identity),
            patch.object(auth, "_verified", side_effect=competing_prompt) as prompt,
        ):
            assert verify("First request.") is None
            prompt.assert_called_once()
            prompt.side_effect = None
            prompt.return_value = True
            assert verify("Try again.") == f"Windows SID {identity[1]}"

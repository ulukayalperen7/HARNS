"""Verify one review with the current console user's Windows Hello prompt."""

import ctypes as c
import os
import sys
from collections.abc import Callable
from contextlib import ExitStack
from threading import Lock
from time import monotonic, sleep
from uuid import UUID

import win32api
import win32con
import win32gui
import win32process
import win32security
import win32ts

_SYSTEM32 = 0x800  # LOAD_LIBRARY_SEARCH_SYSTEM32
_USERCONSENT = "Windows.Security.Credentials.UI.UserConsentVerifier"
_INTEROP = UUID("39e050c3-4e74-441a-8dc0-b81104df949c")
_CONSENT_OPERATION = UUID("fd596ffd-2318-558f-9dbe-d21df43764a5")
_ASYNC_INFO = UUID("00000036-0000-0000-c000-000000000046")
_STARTED, _COMPLETED = 0, 1
_VERIFIED = 0
_PROMPT_SECONDS = 90


def _checked(status: int) -> None:
    if status < 0:
        raise OSError(f"Windows Hello request failed (HRESULT 0x{status & 0xFFFFFFFF:08x})")


def _guid(value: UUID):
    return (c.c_uint32 * 4).from_buffer_copy(value.bytes_le)


def _method(instance, index, returns, *parameters):
    if not instance:
        raise OSError("Windows Hello returned no interface")
    vtable = c.cast(instance, c.POINTER(c.POINTER(c.c_void_p)))[0]
    return c.WINFUNCTYPE(returns, c.c_void_p, *parameters)(vtable[index])


def _release(instance) -> None:
    _method(instance, 2, c.c_ulong)(instance)  # IUnknown::Release


def _runtime():
    runtime = c.WinDLL("combase.dll", winmode=_SYSTEM32)
    runtime.RoInitialize.argtypes = [c.c_int]
    runtime.RoInitialize.restype = c.c_long
    runtime.RoUninitialize.argtypes = []
    runtime.RoUninitialize.restype = None
    runtime.WindowsCreateString.argtypes = [c.c_wchar_p, c.c_uint32, c.POINTER(c.c_void_p)]
    runtime.WindowsCreateString.restype = c.c_long
    runtime.WindowsDeleteString.argtypes = [c.c_void_p]
    runtime.WindowsDeleteString.restype = c.c_long
    runtime.RoGetActivationFactory.argtypes = [c.c_void_p, c.c_void_p, c.POINTER(c.c_void_p)]
    runtime.RoGetActivationFactory.restype = c.c_long
    return runtime


def _hstring(runtime, cleanup: ExitStack, text: str):
    value = c.c_void_p()
    _checked(runtime.WindowsCreateString(text, len(text.encode("utf-16-le")) // 2, c.byref(value)))
    cleanup.callback(runtime.WindowsDeleteString, value)
    return value


def _activate(runtime, cleanup: ExitStack):
    name = _hstring(runtime, cleanup, _USERCONSENT)
    factory = c.c_void_p()
    _checked(runtime.RoGetActivationFactory(name, c.byref(_guid(_INTEROP)), c.byref(factory)))
    cleanup.callback(_release, factory)
    return factory


def _verified(hwnd: int, reason: str) -> bool:
    runtime = _runtime()
    _checked(runtime.RoInitialize(1))  # RO_INIT_MULTITHREADED on the bridge worker
    with ExitStack() as cleanup:
        cleanup.callback(runtime.RoUninitialize)
        factory = _activate(runtime, cleanup)
        message = _hstring(runtime, cleanup, reason)
        operation = c.c_void_p()
        # IUserConsentVerifierInterop::RequestVerificationForWindowAsync
        request = _method(
            factory, 6, c.c_long, c.c_void_p, c.c_void_p, c.c_void_p, c.POINTER(c.c_void_p)
        )
        _checked(
            request(factory, hwnd, message, c.byref(_guid(_CONSENT_OPERATION)), c.byref(operation))
        )
        cleanup.callback(_release, operation)
        info = c.c_void_p()
        query = _method(operation, 0, c.c_long, c.c_void_p, c.POINTER(c.c_void_p))
        _checked(query(operation, c.byref(_guid(_ASYNC_INFO)), c.byref(info)))
        cleanup.callback(_release, info)
        status = c.c_int()
        get_status = _method(info, 7, c.c_long, c.POINTER(c.c_int))
        deadline = monotonic() + _PROMPT_SECONDS
        try:
            _checked(get_status(info, c.byref(status)))
            while status.value == _STARTED and monotonic() < deadline and win32gui.IsWindow(hwnd):
                sleep(0.1)
                _checked(get_status(info, c.byref(status)))
            if status.value != _COMPLETED or monotonic() >= deadline:
                return False
            result = c.c_int(-1)
            get_results = _method(operation, 8, c.c_long, c.POINTER(c.c_int))
            _checked(get_results(operation, c.byref(result)))
            return result.value == _VERIFIED
        finally:
            if status.value == _STARTED:
                _method(info, 9, c.c_long)(info)  # IAsyncInfo::Cancel
            else:
                _method(info, 10, c.c_long)(info)  # IAsyncInfo::Close


def _token_identity(process) -> tuple[int, str, object]:
    token = win32security.OpenProcessToken(process, win32con.TOKEN_QUERY)
    try:
        sid, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
        session = win32security.GetTokenInformation(token, win32security.TokenSessionId)
        logon = win32security.GetTokenInformation(token, win32security.TokenStatistics)
        return session, win32security.ConvertSidToStringSid(sid), logon["AuthenticationId"]
    finally:
        token.Close()


def _console_owner(hwnd: int) -> tuple[int, str, object] | None:
    if not hwnd or not win32gui.IsWindow(hwnd) or not win32gui.IsWindowVisible(hwnd):
        return None
    _, window_pid = win32process.GetWindowThreadProcessId(hwnd)
    if window_pid != os.getpid():
        return None
    identity = _token_identity(win32api.GetCurrentProcess())
    if not identity[0] or identity[0] != win32ts.WTSGetActiveConsoleSessionId():
        return None
    user32 = c.WinDLL("user32.dll", winmode=_SYSTEM32)
    user32.GetShellWindow.argtypes = []
    user32.GetShellWindow.restype = c.c_void_p
    shell = user32.GetShellWindow()
    if not shell:
        return None
    _, shell_pid = win32process.GetWindowThreadProcessId(shell)
    process = win32api.OpenProcess(0x1000, False, shell_pid)
    try:
        shell_identity = _token_identity(process)
    finally:
        process.Close()
    return identity if identity == shell_identity else None


def _window_handle(window) -> int:
    from System import Func, Int64

    native = window.native
    if native is None:
        return 0

    def handle():
        return native.Handle.ToInt64() if native.IsHandleCreated else 0

    return int(native.Invoke(Func[Int64](handle)))


def windows_authenticator(window: Callable[[], object]) -> Callable[[str], str | None] | None:
    if sys.getwindowsversion().build < 22000:
        return None
    prompt = Lock()

    def authenticate(reason: str) -> str | None:
        if not prompt.acquire(blocking=False):
            return None
        try:
            hwnd = _window_handle(window())
            owner = _console_owner(hwnd)
            if owner is None or not _verified(hwnd, reason) or _console_owner(hwnd) != owner:
                return None
            return f"Windows SID {owner[1]}"
        except Exception:
            return None
        finally:
            prompt.release()

    return authenticate

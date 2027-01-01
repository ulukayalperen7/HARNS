"""Per-user API keys in Windows Credential Manager and macOS Keychain."""

import os
import sys
from hashlib import sha256
from pathlib import Path

from harns.application.providers import provider_key, provider_name
from harns.data.twelve_data import TWELVE_DATA

_SERVICE = "com.harns.provider"
_ERROR = "The OS credential store is unavailable. Unlock it or check your account permissions."


class CredentialUnavailable(ValueError):
    def __init__(self):
        super().__init__(_ERROR)


class NativeProviderCredentials:
    def __init__(self, workspace: Path):
        # A copied workspace does not inherit the original workspace's credential binding.
        self._workspace = sha256(
            os.fsencode(os.path.normcase(str(workspace.resolve())))
        ).hexdigest()

    def _account(self, provider):
        name = TWELVE_DATA if provider == TWELVE_DATA else provider_name(provider)
        return f"{name}:{self._workspace}"

    def has(self, provider):
        return self._operate("has", provider)

    def read(self, provider):
        key = self._operate("read", provider)
        if key is None:
            raise ValueError("Add an API key for this provider in Settings.")
        return provider_key(key)

    def write(self, provider, key):
        self._operate("write", provider, provider_key(key))

    def remove(self, provider):
        self._operate("remove", provider)

    def _operate(self, operation, provider, key=None):
        account = self._account(provider)
        try:
            if sys.platform == "win32":
                return _windows(operation, account, key)
            if sys.platform == "darwin":
                return _macos(operation, account, key)
        except Exception:
            # OS error detail can contain credentials or account identifiers.
            raise CredentialUnavailable() from None
        raise CredentialUnavailable()


def _windows(operation, account, key):
    import pywintypes
    import win32cred
    import winerror

    target = f"{_SERVICE}:{account}"
    kind = win32cred.CRED_TYPE_GENERIC
    try:
        if operation == "write":
            win32cred.CredWrite(
                {
                    "Type": kind,
                    "TargetName": target,
                    "UserName": account,
                    "CredentialBlob": key,
                    "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
                },
                0,
            )
            return None
        if operation == "remove":
            win32cred.CredDelete(target, kind, 0)
            return None
        record = win32cred.CredRead(target, kind, 0)
        if operation == "has":
            return True
        blob = record["CredentialBlob"]
        return blob if isinstance(blob, str) else bytes(blob).decode("utf-16-le").rstrip("\0")
    except pywintypes.error as error:
        if operation == "write" or error.winerror != winerror.ERROR_NOT_FOUND:
            raise
        return False if operation == "has" else None


def _macos(operation, account, key):
    import Security as security

    query = {
        security.kSecClass: security.kSecClassGenericPassword,
        security.kSecAttrService: _SERVICE,
        security.kSecAttrAccount: account,
    }
    if operation == "write":
        data = {security.kSecValueData: key.encode("ascii")}
        status = security.SecItemUpdate(query, data)
        if status == security.errSecItemNotFound:
            status, _ = security.SecItemAdd(query | data, None)
        if status != security.errSecSuccess:
            raise CredentialUnavailable()
        return None
    if operation == "remove":
        status = security.SecItemDelete(query)
        if status not in {security.errSecItemNotFound, security.errSecSuccess}:
            raise CredentialUnavailable()
        return None

    include = security.kSecReturnAttributes if operation == "has" else security.kSecReturnData
    status, data = security.SecItemCopyMatching(query | {include: True}, None)
    if status == security.errSecItemNotFound:
        return False if operation == "has" else None
    if status != security.errSecSuccess:
        raise CredentialUnavailable()
    return True if operation == "has" else bytes(data).decode("ascii")

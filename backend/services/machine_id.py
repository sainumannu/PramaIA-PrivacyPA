"""
Fingerprint della macchina per le licenze PramaIA (uguale in tutte le app).

Si basa sull'UUID di sistema del firmware (SMBIOS tipo 1): è della scheda madre, quindi
non cambia sostituendo schede di rete o dischi, rinominando il PC o reinstallando le app.
In una macchina virtuale è l'UUID della VM. Se il firmware non ne dà uno valido si usa
l'identificativo dell'installazione del sistema operativo (MachineGuid su Windows,
/etc/machine-id su Linux), che cambia solo reinstallando il sistema.

Il "Processor ID" della CPU non si usa: è la firma del modello, uguale su tutte le CPU
dello stesso tipo, e non distingue due server.

Le licenze emesse prima di questo modulo portano il fingerprint vecchio (nome macchina,
MAC, sistema operativo): fingerprint_matches lo accetta ancora, così non si bloccano.
"""
from __future__ import annotations

import hashlib
import platform
import uuid
from functools import lru_cache
from typing import Optional, Tuple

# UUID che alcuni firmware riportano al posto di quello vero
_INVALID_UUIDS = {
    "00000000-0000-0000-0000-000000000000",
    "ffffffff-ffff-ffff-ffff-ffffffffffff",
    "03000200-0400-0500-0006-000700080009",
}


def _clean_uuid(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        text = str(uuid.UUID(value.strip()))
    except ValueError:
        return None
    return None if text in _INVALID_UUIDS else text


def _parse_smbios_uuid(raw: bytes) -> Optional[str]:
    """UUID di sistema da una tabella SMBIOS grezza (formato di GetSystemFirmwareTable)."""
    if len(raw) < 8:
        return None
    major, minor = raw[1], raw[2]
    length = int.from_bytes(raw[4:8], "little")
    data = raw[8:8 + length]
    i = 0
    while i + 4 <= len(data):
        stype, slen = data[i], data[i + 1]
        if slen < 4:
            return None
        if stype == 1 and slen >= 0x19 and i + 24 <= len(data):
            b = bytes(data[i + 8:i + 24])
            # Da SMBIOS 2.6 i primi tre campi sono little-endian
            value = uuid.UUID(bytes_le=b) if (major, minor) >= (2, 6) else uuid.UUID(bytes=b)
            return _clean_uuid(str(value))
        if stype == 127:  # fine tabella
            return None
        j = i + slen  # dopo la parte formattata vengono stringhe terminate da un doppio zero
        while j + 1 < len(data) and not (data[j] == 0 and data[j + 1] == 0):
            j += 1
        i = j + 2
    return None


def _windows_smbios_uuid() -> Optional[str]:
    import ctypes

    rsmb = int.from_bytes(b"RSMB", "big")
    k32 = ctypes.windll.kernel32
    k32.GetSystemFirmwareTable.restype = ctypes.c_uint
    k32.GetSystemFirmwareTable.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    size = k32.GetSystemFirmwareTable(rsmb, 0, None, 0)
    if not size:
        return None
    buf = ctypes.create_string_buffer(size)
    if k32.GetSystemFirmwareTable(rsmb, 0, buf, size) != size:
        return None
    return _parse_smbios_uuid(buf.raw)


def _windows_machine_guid() -> Optional[str]:
    import winreg

    flags = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, flags) as key:
        return _clean_uuid(winreg.QueryValueEx(key, "MachineGuid")[0])


def _read_file(path: str) -> Optional[str]:
    try:
        with open(path, encoding="ascii") as f:
            return f.read().strip() or None
    except OSError:
        return None


@lru_cache(maxsize=1)
def machine_identity() -> Tuple[str, str]:
    """(fonte, identificativo): fonte è "smbios_uuid", "os_install_id" o "legacy"."""
    system = platform.system()
    readers = []
    if system == "Windows":
        readers = [("smbios_uuid", _windows_smbios_uuid), ("os_install_id", _windows_machine_guid)]
    elif system == "Linux":
        readers = [
            ("smbios_uuid", lambda: _clean_uuid(_read_file("/sys/class/dmi/id/product_uuid"))),
            ("os_install_id", lambda: _read_file("/etc/machine-id")),
        ]
    for source, read in readers:
        try:
            value = read()
        except Exception:  # firmware o registro non leggibili: si prova la fonte successiva
            value = None
        if value:
            return source, value.lower()
    return "legacy", ""


def legacy_fingerprint() -> str:
    """La formula usata fino al 12/2026: nome macchina, MAC, sistema operativo."""
    raw = f"{platform.node()}|{hex(uuid.getnode())}|{platform.system()}"
    return hashlib.sha256(raw.encode()).hexdigest()


def machine_fingerprint() -> str:
    source, value = machine_identity()
    if source == "legacy":
        return legacy_fingerprint()
    return hashlib.sha256(f"pramaia-machine-v2|{source}|{value}".encode()).hexdigest()


def fingerprint_matches(licensed: str, local: Optional[str] = None) -> bool:
    """Il fingerprint della licenza è di questa macchina (formula nuova o vecchia)."""
    licensed = (licensed or "").strip().lower()
    if not licensed:
        return False
    accepted = {(local or machine_fingerprint()).lower(), legacy_fingerprint()}
    return licensed in accepted


def fingerprint_info() -> dict:
    """I dati che accompagnano il fingerprint in GET /api/system/fingerprint."""
    source, _ = machine_identity()
    return {
        "platform": platform.system(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python_version": platform.python_version(),
        "mac_address_hash": hashlib.sha256(str(uuid.getnode()).encode()).hexdigest()[:16],
        "fingerprint_source": source,
    }

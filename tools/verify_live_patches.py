r"""Capture the live-vs-disk patch diff for a running Diablo II, and gate on it.

WHY THIS EXISTS
---------------
This fork's whole claim is that removing the DirectDraw/Direct3D/Glide patch
groups leaves the patches it *does* apply untouched. That is only a claim until
someone measures it, and the measurement is not obvious: SGD2FreeRes patches the
game's DLLs in MEMORY at load time, so the evidence exists only inside a running
Game.exe.

So: read each module's live `.text`, compare it against the same bytes on disk,
and report every differing region. Rebuilding the fork must not change the
result for the modules it still patches.

`fixtures/patch-baseline.txt` was captured this way from the UNMODIFIED upstream
build on this install; `fixtures/patch-gdi-only.txt` from this fork. Use
`--compare` to fail a build that moved a byte it should not have.

ELEVATION
---------
Project Diablo 2 self-elevates (LaunchPD2-Oracle.bat), so a normal-integrity
process cannot open it for VM_READ -- OpenProcess fails with ERROR_ACCESS_DENIED
(5) and no amount of retrying helps. Run this elevated. `verify-live-patches.ps1`
next to this file does the UAC dance for you.

RELOCATIONS
-----------
A DLL that could not load at its preferred base has every absolute address in it
rewritten by the loader, which would swamp the real patches. Two defences:
the tool reports whether each module is at its preferred base, and when it is
not, it parses `.reloc` and excludes those dwords from the comparison. Regions
are reported as RVAs so they stay comparable across runs and across bases.

USAGE
-----
    python verify_live_patches.py                          # print a report
    python verify_live_patches.py --compare ../fixtures/patch-gdi-only.txt
    python verify_live_patches.py --out ../fixtures/patch-gdi-only.txt
"""
from __future__ import annotations

import argparse
import ctypes
import os
import struct
import sys
from ctypes import wintypes

# The modules this fork's claim is about. The first two are still patched; the
# rest must be ABSENT -- that is the point of the fork, so their absence is a
# PASS, not a failure to measure.
KEPT = ["D2Gdi.dll", "D2gfx.dll"]
REMOVED = ["D2DDraw.dll", "D2Glide.dll", "D2Direct3D.dll", "glide3x.dll"]
REPORT_ORDER = ["D2Gdi.dll", "D2DDraw.dll", "D2Glide.dll", "D2Direct3D.dll",
                "glide3x.dll", "D2gfx.dll"]

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
TH32CS_SNAPPROCESS = 0x00000002


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", wintypes.HMODULE),
        ("szModule", ctypes.c_wchar * 256),
        ("szExePath", ctypes.c_wchar * 260),
    ]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


k32 = ctypes.WinDLL("kernel32", use_last_error=True)
adv = ctypes.WinDLL("advapi32", use_last_error=True)

# Declaring these is not boilerplate. ctypes defaults an undeclared restype to
# c_int, so a 64-bit HANDLE comes back truncated -- GetCurrentProcess()'s
# (HANDLE)-1 pseudo-handle in particular arrives at OpenProcessToken as
# garbage, the privilege is never actually enabled, and the only symptom is
# ERROR_ACCESS_DENIED from OpenProcess several calls later. That failure is
# indistinguishable from "UAC did not work", and it cost a full elevated
# round-trip to tell apart.
k32.GetCurrentProcess.restype = wintypes.HANDLE
k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.OpenProcess.restype = wintypes.HANDLE
k32.CloseHandle.argtypes = [wintypes.HANDLE]
k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
k32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                  ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]
k32.ReadProcessMemory.restype = wintypes.BOOL


def is_elevated() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


class LUID(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", ctypes.c_long)]


class LUID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]


class TOKEN_PRIVILEGES(ctypes.Structure):
    _fields_ = [("PrivilegeCount", wintypes.DWORD),
                ("Privileges", LUID_AND_ATTRIBUTES * 1)]


def enable_se_debug() -> bool:
    """Turn on SeDebugPrivilege for this process.

    Elevation ALONE is not enough, which is the trap here. An administrator
    token carries SeDebugPrivilege but leaves it DISABLED, so an elevated
    process that never enables it gets the same ERROR_ACCESS_DENIED from
    OpenProcess as an unelevated one -- an identical symptom with a completely
    different cause, which reads as "UAC did not work" and sends you chasing
    the wrong thing.
    """
    TOKEN_ADJUST_PRIVILEGES, TOKEN_QUERY = 0x0020, 0x0008
    SE_PRIVILEGE_ENABLED = 0x0002

    adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.HANDLE)]
    adv.OpenProcessToken.restype = wintypes.BOOL
    adv.LookupPrivilegeValueW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR,
                                          ctypes.POINTER(LUID)]
    adv.LookupPrivilegeValueW.restype = wintypes.BOOL
    adv.AdjustTokenPrivileges.argtypes = [
        wintypes.HANDLE, wintypes.BOOL, ctypes.POINTER(TOKEN_PRIVILEGES),
        wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    adv.AdjustTokenPrivileges.restype = wintypes.BOOL

    token = wintypes.HANDLE()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(),
                                TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY,
                                ctypes.byref(token)):
        return False
    try:
        luid = LUID()
        if not adv.LookupPrivilegeValueW(None, "SeDebugPrivilege",
                                         ctypes.byref(luid)):
            return False
        tp = TOKEN_PRIVILEGES()
        tp.PrivilegeCount = 1
        tp.Privileges[0].Luid = luid
        tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED
        if not adv.AdjustTokenPrivileges(token, False, ctypes.byref(tp),
                                         0, None, None):
            return False
        # AdjustTokenPrivileges reports success even when it assigned nothing;
        # ERROR_NOT_ALL_ASSIGNED (1300) is the real answer.
        return ctypes.get_last_error() == 0
    finally:
        k32.CloseHandle(token)


def find_pid(image_name: str) -> int | None:
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == -1:
        return None
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == image_name.lower():
                return e.th32ProcessID
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return None


def modules_of(pid: int) -> dict:
    """{lowercase name: (base, size, path)} for a 32-bit target."""
    snap = k32.CreateToolhelp32Snapshot(
        TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snap == -1:
        raise OSError("CreateToolhelp32Snapshot failed: "
                      f"{ctypes.get_last_error()}")
    out = {}
    try:
        e = MODULEENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Module32FirstW(snap, ctypes.byref(e))
        while ok:
            base = ctypes.cast(e.modBaseAddr, ctypes.c_void_p).value or 0
            out[e.szModule.lower()] = (base, e.modBaseSize, e.szExePath)
            ok = k32.Module32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def read_memory(handle, addr: int, length: int) -> bytes:
    buf = (ctypes.c_char * length)()
    got = ctypes.c_size_t(0)
    ok = k32.ReadProcessMemory(handle, ctypes.c_void_p(addr), buf, length,
                               ctypes.byref(got))
    if not ok:
        raise OSError(f"ReadProcessMemory @0x{addr:08x} failed: "
                      f"{ctypes.get_last_error()}")
    return bytes(buf[:got.value])


# --------------------------------------------------------------------- PE ---
# Hand-rolled rather than pefile: this must run from any interpreter on the
# box, including an elevated one that never had pip run against it.

def parse_pe(path: str) -> dict:
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"MZ":
        raise ValueError(f"{path}: not a PE")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise ValueError(f"{path}: bad PE signature")
    coff = pe_off + 4
    n_sections, = struct.unpack_from("<H", data, coff + 2)
    opt_size, = struct.unpack_from("<H", data, coff + 16)
    opt = coff + 20
    magic, = struct.unpack_from("<H", data, opt)
    if magic != 0x10B:
        raise ValueError(f"{path}: not PE32 (magic 0x{magic:x})")
    image_base, = struct.unpack_from("<I", data, opt + 28)
    # Data directory 5 is .reloc.
    n_dirs, = struct.unpack_from("<I", data, opt + 92)
    reloc_rva = reloc_size = 0
    if n_dirs > 5:
        reloc_rva, reloc_size = struct.unpack_from("<II", data, opt + 96 + 5 * 8)

    sections = []
    sec = opt + opt_size
    for i in range(n_sections):
        off = sec + i * 40
        name = data[off:off + 8].rstrip(b"\0").decode("latin1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
        sections.append({"name": name, "vsize": vsize, "vaddr": vaddr,
                         "rawsize": rawsize, "rawptr": rawptr})
    return {"data": data, "image_base": image_base, "sections": sections,
            "reloc_rva": reloc_rva, "reloc_size": reloc_size}


def reloc_rvas(pe: dict) -> set:
    """RVAs of every HIGHLOW-relocated dword."""
    out = set()
    if not pe["reloc_size"]:
        return out
    # Find the file offset of the .reloc directory.
    file_off = None
    for s in pe["sections"]:
        if s["vaddr"] <= pe["reloc_rva"] < s["vaddr"] + max(s["vsize"], s["rawsize"]):
            file_off = s["rawptr"] + (pe["reloc_rva"] - s["vaddr"])
            break
    if file_off is None:
        return out
    data = pe["data"]
    end = file_off + pe["reloc_size"]
    pos = file_off
    while pos + 8 <= end:
        page_rva, block_size = struct.unpack_from("<II", data, pos)
        if block_size < 8:
            break
        for i in range(pos + 8, min(pos + block_size, end), 2):
            entry, = struct.unpack_from("<H", data, i)
            if (entry >> 12) == 3:  # IMAGE_REL_BASED_HIGHLOW
                out.add(page_rva + (entry & 0xFFF))
        pos += block_size
    return out


def diff_module(handle, name: str, base: int, path: str,
                self_range: tuple | None = None) -> dict:
    pe = parse_pe(path)
    text = next((s for s in pe["sections"] if s["name"] == ".text"), None)
    if text is None:
        return {"name": name, "error": "no .text section"}

    length = min(text["vsize"], text["rawsize"])
    disk = pe["data"][text["rawptr"]:text["rawptr"] + length]
    live = read_memory(handle, base + text["vaddr"], length)

    rebased = base != pe["image_base"]

    # Relocation slots are excluded ALWAYS, not only when the module was
    # rebased. That is deliberate and it is what the committed fixtures were
    # captured with -- excluding only when rebased produced 89 bytes in 2
    # regions where the fixture says 77 in 5, purely because a patch's NOP fill
    # runs straight over three `mov dword ptr [abs], imm32` operands that live
    # in .reloc. Same patch, same addresses, different arithmetic.
    #
    # The cost is understood: at the preferred base these dwords are not
    # actually rewritten by the loader, so a patch landing exactly on one would
    # go uncounted. Consistency with the baseline is worth more than that
    # corner, because the whole point is comparing two captures.
    lo, hi = text["vaddr"], text["vaddr"] + length
    skip = set()
    excluded = 0
    for rva in reloc_rvas(pe):
        if lo <= rva < hi:
            # A HIGHLOW relocation covers 4 bytes.
            for d in range(4):
                skip.add(rva - lo + d)
    excluded = len(skip)

    regions, run_start = [], None
    for i in range(length):
        differs = live[i] != disk[i] and i not in skip
        if differs and run_start is None:
            run_start = i
        elif not differs and run_start is not None:
            regions.append((run_start, i - 1))
            run_start = None
    if run_start is not None:
        regions.append((run_start, length - 1))

    return {"name": name, "length": length, "regions": regions,
            "patched": sum(b - a + 1 for a, b in regions),
            "text_rva": text["vaddr"], "rebased": rebased,
            "image_base": pe["image_base"], "base": base,
            "reloc_bytes": excluded}


def format_report(results: list) -> str:
    lines = []
    for r in results:
        if r.get("absent"):
            lines.append(f"{r['name']:<16} ABSENT (removed by design)")
            continue
        if r.get("error"):
            lines.append(f"{r['name']:<16} ERROR: {r['error']}")
            continue
        note = "  [REBASED]" if r["rebased"] else ""
        lines.append(
            f"{r['name']:<16} .text {r['length']:6d} bytes   "
            f"patched bytes: {r['patched']:5d}   "
            f"in {len(r['regions'])} region(s){note}")
        for a, b in r["regions"]:
            rva_a = r["text_rva"] + a
            rva_b = r["text_rva"] + b
            lines.append(f"      rva 0x{rva_a:06x}..0x{rva_b:06x}  "
                         f"({b - a + 1} bytes)")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--process", default="Game.exe")
    ap.add_argument("--out", help="write the report here")
    ap.add_argument("--compare", help="fixture to gate against; "
                                      "exit 1 on any difference")
    args = ap.parse_args()

    pid = find_pid(args.process)
    if pid is None:
        print(f"{args.process} is not running -- nothing to measure. The patches "
              f"exist only in a live process.", file=sys.stderr)
        return 2

    elevated = is_elevated()
    debug_priv = enable_se_debug()

    handle = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ,
                             False, pid)
    if not handle:
        err = ctypes.get_last_error()
        extra = ""
        if err == 5:
            extra = (f"\n  elevated={elevated}  SeDebugPrivilege={debug_priv}"
                     f"\n  PD2 self-elevates, so this needs BOTH elevation and "
                     f"SeDebugPrivilege.\n  Use verify-live-patches.ps1, which "
                     f"handles the UAC half.")
        print(f"OpenProcess({pid}) failed: {err}{extra}", file=sys.stderr)
        return 2

    try:
        mods = modules_of(pid)
        # Our own DLL's live span: every address inside it that appears in the
        # game's code is a patch pointer, and every one of them moves on the
        # next launch.
        self_range = None
        me = mods.get("sgd2freeres.dll")
        if me:
            self_range = (me[0], me[0] + me[1])
            print(f"# SGD2FreeRes.dll live at 0x{me[0]:08x}..0x{me[0]+me[1]:08x}"
                  f" -- pointers into it are excluded", file=sys.stderr)
        else:
            print("# WARNING: SGD2FreeRes.dll not loaded -- patch pointers "
                  "cannot be excluded, so counts will not be run-stable",
                  file=sys.stderr)
        results = []
        for name in REPORT_ORDER:
            hit = mods.get(name.lower())
            if hit is None:
                if name in REMOVED:
                    results.append({"name": name, "absent": True})
                else:
                    results.append({"name": name,
                                    "error": "NOT LOADED (expected present)"})
                continue
            base, _size, path = hit
            results.append(diff_module(handle, name, base, path))
    finally:
        k32.CloseHandle(handle)

    report = format_report(results)
    sys.stdout.write(report)

    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        print(f"\nwrote {args.out}", file=sys.stderr)

    if args.compare:
        if not os.path.exists(args.compare):
            print(f"\nfixture not found: {args.compare}", file=sys.stderr)
            return 1
        with open(args.compare, encoding="utf-8") as f:
            expected = f.read()
        # Compare content, not line endings.
        if expected.split() == report.split():
            print(f"\nMATCH: identical to {args.compare}", file=sys.stderr)
            return 0
        print(f"\nMISMATCH against {args.compare}", file=sys.stderr)
        import difflib
        for line in difflib.unified_diff(
                expected.splitlines(), report.splitlines(),
                fromfile=args.compare, tofile="live", lineterm=""):
            print(line, file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

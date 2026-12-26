"""La liaison des instruments (0.30), au plus près du système : la branche Windows, compilée et exécutée
contre des doublures des fonctions de Windows ; VISA, par une bibliothèque factice chargée comme la
vraie ; le port série, par un pseudo-terminal.

    python3 -m pytest tests/test_instrument_transport.py
"""
import os
import pty
import select
import shutil
import subprocess
import sys
import threading
import time
import tty

import pytest

from harness import ROOT

RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(ROOT, "tests", "winstub")
FLAGS = ["-std=c++17", "-O1", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow"]


def build(tmp_path, source, *args, name="banc"):
    src = tmp_path / (name + ".cpp")
    src.write_text(source, encoding="utf-8")
    exe = tmp_path / name
    r = subprocess.run(["g++", *FLAGS, *args, str(src), "-o", str(exe)], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    assert "warning" not in r.stderr, r.stderr
    return exe


# --- Windows, contre des doublures --------------------------------------------------------------

WINDOWS_BENCH = r"""
// Les en-têtes standard d'abord, puis _WIN32 : la source prend ses branches Windows, que les en-têtes
// factices de tests/winstub servent, et que les doublures ci-dessous exécutent.
#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#define _WIN32 1
#include "instrument_transport.cpp"

// --- doublures --------------------------------------------------------------------------------
static DWORD g_error = 0;
static std::string g_path, g_sent, g_incoming;
static DCB g_dcb{};
static COMMTIMEOUTS g_timeouts{};
static DWORD g_purged = 0;
static bool g_readFails = false;
static int g_closed = 0;
static HANDLE const kPort = reinterpret_cast<HANDLE>(static_cast<long long>(0x100));

DWORD GetLastError() { return g_error; }
HANDLE CreateFileA(LPCSTR path, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE)
{
    g_path = path;
    if (g_path == "\\\\.\\COM7") return kPort;
    g_error = g_path == "\\\\.\\COM8" ? ERROR_ACCESS_DENIED : ERROR_FILE_NOT_FOUND;
    return INVALID_HANDLE_VALUE;
}
BOOL GetCommState(HANDLE, DCB* d) { std::memset(d, 0, sizeof *d); d->DCBlength = sizeof *d; return TRUE; }
BOOL SetCommState(HANDLE, DCB* d) { g_dcb = *d; return d->BaudRate == 12345 ? FALSE : TRUE; }
BOOL SetCommTimeouts(HANDLE, COMMTIMEOUTS* t) { g_timeouts = *t; return TRUE; }
BOOL PurgeComm(HANDLE, DWORD flags) { g_purged |= flags; if (flags & PURGE_RXCLEAR) g_incoming.clear(); return TRUE; }
BOOL CloseHandle(HANDLE) { ++g_closed; return TRUE; }
BOOL WriteFile(HANDLE, const void* data, DWORD size, LPDWORD done, OVERLAPPED*)
{
    g_sent.append(static_cast<const char*>(data), size);
    *done = size;
    return TRUE;
}
BOOL ReadFile(HANDLE, LPVOID data, DWORD size, LPDWORD done, OVERLAPPED*)
{
    if (g_readFails) { g_error = 22; return FALSE; }
    const DWORD n = std::min<DWORD>(size, static_cast<DWORD>(g_incoming.size()));
    std::memcpy(data, g_incoming.data(), n);
    g_incoming.erase(0, n);
    *done = n;
    return TRUE;   // rien d'arrivé : 0 octet au bout du délai, comme le vrai
}
LONG RegOpenKeyExA(HKEY, LPCSTR path, DWORD, DWORD, HKEY* key)
{
    *key = reinterpret_cast<HKEY>(static_cast<long long>(0x200));
    return std::string(path) == "HARDWARE\\DEVICEMAP\\SERIALCOMM" ? ERROR_SUCCESS : 2;
}
LONG RegEnumValueA(HKEY, DWORD i, LPSTR name, LPDWORD nameSize, LPDWORD, LPDWORD type, LPBYTE data, LPDWORD dataSize)
{
    static const char* ports[][2] = {{"\\Device\\Serial0", "COM10"}, {"\\Device\\VCP0", "COM3"}, {"\\Device\\Usb", "COM2"}};
    if (i >= 3) return ERROR_NO_MORE_ITEMS;
    std::strcpy(name, ports[i][0]);
    *nameSize = static_cast<DWORD>(std::strlen(name));
    *type = REG_SZ;
    std::strcpy(reinterpret_cast<char*>(data), ports[i][1]);
    *dataSize = static_cast<DWORD>(std::strlen(ports[i][1]) + 1);
    return ERROR_SUCCESS;
}
LONG RegCloseKey(HKEY) { return ERROR_SUCCESS; }
UINT GetSystemDirectoryW(LPWSTR dir, UINT) { std::wcscpy(dir, L"C:\\Windows\\system32"); return 19; }
HMODULE LoadLibraryW(LPCWSTR) { return nullptr; }   // VISA n'est pas installé
FARPROC GetProcAddress(HMODULE, LPCSTR) { return nullptr; }
BOOL FreeLibrary(HMODULE) { return TRUE; }
int WSAStartup(WORD, WSADATA*) { return 0; }
int WSAGetLastError() { return 0; }
int getaddrinfo(const char*, const char*, const struct addrinfo*, struct addrinfo**) { return 11001; }   // WSAHOST_NOT_FOUND
void freeaddrinfo(struct addrinfo*) {}
SOCKET socket(int, int, int) { return INVALID_SOCKET; }
int closesocket(SOCKET) { return 0; }
int ioctlsocket(SOCKET, long, u_long*) { return 0; }
int setsockopt(SOCKET, int, int, const char*, int) { return 0; }
int getsockopt(SOCKET, int, int, char*, socklen_t*) { return 0; }
int connect(SOCKET, const struct sockaddr*, int) { return -1; }
int recv(SOCKET, char*, int, int) { return -1; }
int send(SOCKET, const char*, int, int) { return -1; }
BOOL SetHandleInformation(HANDLE, DWORD, DWORD) { return TRUE; }

#define VERIFIE(c) do { if (!(c)) { std::printf("échec ligne %d : %s\n", __LINE__, #c); return 1; } } while (0)

template <class E, class F>
static std::string echoue(F f)
{
    try {
        f();
    } catch (const E& e) {
        return e.what();
    }
    return "(rien)";
}

int main()
{
    using namespace fl::instrument;
    Config c;
    c.type = "serial";
    c.address = "COM7";
    c.baud = 9600;
    c.bits = 7;
    c.stop = 2;
    c.parity = "even";
    c.flow = "rtscts";
    c.dtr = false;
    c.timeout = 60;
    {
        Session s(c);
        VERIFIE(g_path == "\\\\.\\COM7");
        VERIFIE(g_dcb.BaudRate == 9600 && g_dcb.ByteSize == 7 && g_dcb.StopBits == TWOSTOPBITS && g_dcb.Parity == EVENPARITY);
        VERIFIE(g_dcb.fBinary == 1 && g_dcb.fParity == 1 && g_dcb.fOutxCtsFlow == 1 && g_dcb.fRtsControl == RTS_CONTROL_HANDSHAKE);
        VERIFIE(g_dcb.fDtrControl == DTR_CONTROL_DISABLE && g_dcb.fOutX == 0 && g_dcb.fInX == 0 && g_dcb.fAbortOnError == 0);
        VERIFIE(g_purged == (PURGE_RXCLEAR | PURGE_TXCLEAR));
        s.write("*IDN?\n");
        VERIFIE(g_sent == "*IDN?\n");
        g_incoming = "FAKE,COM\nsuite\n";
        VERIFIE(s.readLine() == "FAKE,COM\n");
        VERIFIE(g_timeouts.ReadIntervalTimeout == MAXDWORD && g_timeouts.ReadTotalTimeoutMultiplier == MAXDWORD);
        VERIFIE(g_timeouts.ReadTotalTimeoutConstant > 0 && g_timeouts.ReadTotalTimeoutConstant <= 60);
        VERIFIE(s.readLine() == "suite\n");
        VERIFIE(echoue<Timeout>([&] { s.readLine(); }).find("délai dépassé (60 ms") == 0);
        g_readFails = true;
        VERIFIE(echoue<Broken>([&] { s.readLine(); }).find("le port « COM7 » ne répond plus") == 0);
        g_readFails = false;
    }
    VERIFIE(g_closed == 1);
    // XON/XOFF, RTS et DTR levées.
    c.flow = "xonxoff";
    c.dtr = true;
    c.rts = true;
    { Session s(c); }
    VERIFIE(g_dcb.fOutX == 1 && g_dcb.fInX == 1 && g_dcb.XonChar == 0x11 && g_dcb.XoffChar == 0x13);
    VERIFIE(g_dcb.fRtsControl == RTS_CONTROL_ENABLE && g_dcb.fDtrControl == DTR_CONTROL_ENABLE && g_dcb.fOutxCtsFlow == 0);
    // Les refus.
    c.address = "COM8";
    VERIFIE(echoue<std::runtime_error>([&] { Session s(c); }) == "le port « COM8 » est déjà ouvert par un autre programme");
    c.address = "COM9";
    VERIFIE(echoue<std::runtime_error>([&] { Session s(c); }) == "le port « COM9 » n'existe pas (appareil branché ?)");
    c.address = "/dev/ttyUSB0";
    VERIFIE(echoue<std::runtime_error>([&] { Session s(c); }).find("port série attendu : COM1, COM2") == 0);
    c.address = "COM7";
    c.baud = 12345;
    VERIFIE(echoue<std::runtime_error>([&] { Session s(c); }).find("le port « COM7 » refuse ces réglages") == 0);
    // La liste des ports, triée comme on lit ; VISA absent ; un nom que le réseau ne connaît pas.
    VERIFIE((serialPorts() == std::vector<std::string>{"COM2", "COM3", "COM10"}));
    VERIFIE(echoue<std::runtime_error>([] { visaResources(); }).find("VISA introuvable") == 0);
    Config t;
    t.type = "tcp";
    t.address = "instrument.inconnu";
    VERIFIE(echoue<std::runtime_error>([&] { Session s(t); }).find("adresse inconnue « instrument.inconnu »") == 0);
    std::puts("ok");
    return 0;
}
"""


def test_branche_windows_contre_des_doublures(tmp_path):
    """La branche Windows de la liaison : réglages du port (DCB), délais (COMMTIMEOUTS), lecture et écriture,
    port disparu, refus, liste des ports du registre, VISA absent, nom inconnu."""
    exe = build(tmp_path, WINDOWS_BENCH, "-I", RESOURCES, "-I", WINSTUB)
    r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr


def test_branche_windows_sans_avertissement_avec_clang(tmp_path):
    if not shutil.which("clang++"):
        pytest.skip("clang++ absent")
    src = tmp_path / "banc.cpp"
    src.write_text(WINDOWS_BENCH, encoding="utf-8")
    r = subprocess.run(["clang++", *FLAGS, "-fsyntax-only", "-I", RESOURCES, "-I", WINSTUB, str(src)], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0 and "warning" not in r.stderr, r.stderr


# --- VISA, par une bibliothèque factice ----------------------------------------------------------

FAKE_VISA = r"""
// Une bibliothèque VISA factice : elle note chaque appel dans le fichier que nomme FAUX_VISA_JOURNAL, et
// sert un instrument USB qui répond à *IDN? et à MESURE? (avec la fin de message de VISA, sans
// terminaison), et un port ASRL3.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint32_t Vi;
static char pending[256];
static size_t pendingSize = 0;
static unsigned termchar = '\n', termcharOn = 0;
static void note(const char* format, unsigned long a, unsigned long b)
{
    FILE* f = fopen(getenv("FAUX_VISA_JOURNAL"), "a");
    if (!f) return;
    fprintf(f, format, a, b);
    fputc('\n', f);
    fclose(f);
}
int32_t viOpenDefaultRM(Vi* rm) { *rm = 1; note("openRM %lu %lu", 0, 0); return 0; }
int32_t viOpen(Vi rm, const char* name, Vi mode, Vi timeout, Vi* s)
{
    (void)mode;
    if (rm != 1) return -1;
    if (!strcmp(name, "USB0::0x1AB1::0x04CE::FAUX::INSTR")) *s = 2;
    else if (!strcmp(name, "ASRL3::INSTR")) *s = 3;
    else return (int32_t)0xBFFF0011u;
    note("open %lu %lu", *s, timeout);
    return 0;
}
int32_t viClose(Vi s) { note("close %lu %lu", s, 0); return 0; }
int32_t viSetAttribute(Vi s, Vi attribute, uintptr_t value)
{
    if (attribute == 0x3FFF0018u) termchar = (unsigned)value;
    if (attribute == 0x3FFF0038u) termcharOn = (unsigned)value;
    if (attribute != 0x3FFF001Au) note("attr %lx %lu", attribute, (unsigned long)value);
    (void)s;
    return 0;
}
int32_t viWrite(Vi s, const unsigned char* data, Vi n, Vi* done)
{
    (void)s;
    if (n >= 6 && !memcmp(data, "*IDN?\n", 6)) { strcpy(pending, "FAUX,VISA\n"); pendingSize = 10; }
    else if (n >= 7 && !memcmp(data, "MESURE?", 7)) { memcpy(pending, "1.25\nX", 6); pendingSize = 6; }
    else if (n >= 5 && !memcmp(data, "MUET?", 5)) pendingSize = 0;
    *done = n;
    return 0;
}
int32_t viRead(Vi s, unsigned char* data, Vi n, Vi* done)
{
    (void)s;
    if (!pendingSize) { *done = 0; return (int32_t)0xBFFF0015u; }   // VI_ERROR_TMO
    size_t k = 0;
    while (k < pendingSize && k < n) {
        data[k] = (unsigned char)pending[k];
        ++k;
        if (termcharOn && data[k - 1] == termchar) break;   // VI_SUCCESS_TERM_CHAR
    }
    memmove(pending, pending + k, pendingSize - k);
    pendingSize -= k;
    *done = (Vi)k;
    return k == n && pendingSize ? 0x3FFF0006 : (termcharOn && data[k - 1] == termchar ? 0x3FFF0005 : 0);
}
int32_t viFindRsrc(Vi rm, const char* expr, Vi* list, Vi* count, char* name)
{
    (void)rm; (void)expr;
    *list = 9;
    *count = 2;
    strcpy(name, "USB0::0x1AB1::0x04CE::FAUX::INSTR");
    return 0;
}
int32_t viFindNext(Vi list, char* name) { (void)list; strcpy(name, "ASRL3::INSTR"); return 0; }
int32_t viClear(Vi s) { pendingSize = 0; note("clear %lu %lu", s, 0); return 0; }
int32_t viFlush(Vi s, unsigned short mask) { note("flush %lu %lu", s, mask); return 0; }
int32_t viStatusDesc(Vi s, int32_t status, char* text)
{
    (void)s;
    snprintf(text, 256, "%s", status == (int32_t)0xBFFF0015u ? "VI_ERROR_TMO: Timeout expired" : "VI_ERROR: autre");
    return 0;
}
"""

VISA_BENCH = r"""
#include "fl_instrument.h"
#include <cstdio>

#define VERIFIE(c) do { if (!(c)) { std::printf("échec ligne %d : %s\n", __LINE__, #c); return 1; } } while (0)

int main()
{
    using namespace flrt;
    VERIFIE((instrument_visa_resources("banc") == std::vector<std::string>{"USB0::0x1AB1::0x04CE::FAUX::INSTR", "ASRL3::INSTR"}));
    auto usb = instrument_config("visa", "USB0::0x1AB1::0x04CE::FAUX::INSTR", "", 0, 115200, 8, 1, "none", "none", true, true, 800, "\n", "\n", false);
    InstrumentSession a = instrument_open(usb, "banc");
    VERIFIE(instrument_query(a, "*IDN?", true, "banc") == "FAUX,VISA");
    try {
        instrument_query(a, "MUET?", true, "banc");
        return 2;
    } catch (const Error& e) {
        VERIFIE(e.message.find("délai dépassé (viRead : erreur VISA") != std::string::npos);
        VERIFIE(e.message.find("VI_ERROR_TMO: Timeout expired") != std::string::npos);
    }
    VERIFIE(instrument_is_open(a));
    instrument_clear(a, "banc");
    instrument_close(a);
    // Sans terminaison des réponses : la fin de message de VISA délimite la réponse.
    auto eom = usb;
    eom.rx = "";
    InstrumentSession b = instrument_open(eom, "banc");
    VERIFIE(instrument_query(b, "MESURE?", true, "banc") == "1.25\nX");
    instrument_close(b);
    // Un port série par VISA : ses réglages passent par les attributs ASRL.
    auto serial = instrument_config("visa", "ASRL3::INSTR", "", 0, 19200, 7, 2, "odd", "xonxoff", false, true, 500, "\r\n", "\r\n", false);
    InstrumentSession c = instrument_open(serial, "banc");
    instrument_close(c);
    try {
        auto absent = usb;
        absent.address = "GPIB0::99::INSTR";
        instrument_open(absent, "banc");
        return 3;
    } catch (const Error& e) {
        VERIFIE(e.message.find("viOpen : erreur VISA") != std::string::npos);
    }
    std::puts("ok");
    return 0;
}
"""


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="bibliothèque factice chargée par dlopen (Linux)")
def test_visa_par_une_bibliotheque_factice(tmp_path):
    """VISA chargé à la demande : liste des ressources, question et réponse terminée, délai dépassé
    traduit (et la session reste ouverte), effacement d'appareil, fin de message de VISA, attributs d'un
    port série ASRL, ressource absente."""
    lib_dir = tmp_path / "visa"
    lib_dir.mkdir()
    src = lib_dir / "faux_visa.c"
    src.write_text(FAKE_VISA, encoding="utf-8")
    r = subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", str(src), "-o", str(lib_dir / "libvisa.so")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    exe = build(tmp_path, VISA_BENCH, "-I", RESOURCES, os.path.join(RESOURCES, "instrument_transport.cpp"), "-ldl")
    journal = tmp_path / "journal.txt"
    env = dict(os.environ, LD_LIBRARY_PATH=str(lib_dir), FAUX_VISA_JOURNAL=str(journal))
    r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60, env=env)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
    lines = journal.read_text().splitlines()
    assert "open 2 800" in lines and "clear 2 0" in lines and "open 3 500" in lines
    asrl = lines[lines.index("open 3 500") + 1:]
    for expected in ("attr 3fff0018 10", "attr 3fff0038 1", "attr 3fff0021 19200", "attr 3fff0022 7", "attr 3fff0023 1",
                     "attr 3fff0024 20", "attr 3fff0025 1", "attr 3fff00b3 2", "attr 3fff00b1 0", "attr 3fff00c0 1"):
        assert expected in asrl, (expected, asrl)
    eom = lines[lines.index("open 2 800", lines.index("clear 2 0")) + 1:]
    assert eom[0] == "attr 3fff0038 0", eom   # sans terminaison : la fin de message seule


# --- le port série, par un pseudo-terminal ------------------------------------------------------

SERIAL_BENCH = r"""
#include "fl_instrument.h"
#include <cstdio>

int main(int argc, char** argv)
{
    using namespace flrt;
    if (argc < 2) return 2;
    try {
        auto config = instrument_config("serial", argv[1], "", 0, 921600, 8, 2, "none", argc > 2 ? argv[2] : "none", true, false, 2000, "\n", "\n", true);
        InstrumentSession s = instrument_open(config, "banc");
        std::printf("%s\n", instrument_query(s, "UMO", true, "banc").c_str());
        std::printf("[%s]\n", instrument_ack(s, "WMW1", true, "banc").c_str());
        instrument_close(s);
    } catch (const Error& e) {
        std::printf("erreur %d : %s\n", e.code, e.message.c_str());
        return 1;
    }
    return 0;
}
"""


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="pseudo-terminaux de Linux")
@pytest.mark.parametrize("flow", ["none", "xonxoff", "rtscts"])
def test_port_serie_par_un_pseudo_terminal(tmp_path, flow):
    """Un port série : réglages acceptés (débit élevé, deux bits de stop, contrôle de flux), question dont
    la réponse suit des lignes vides (sautées), acquittement vide."""
    exe = build(tmp_path, SERIAL_BENCH, "-I", RESOURCES, os.path.join(RESOURCES, "instrument_transport.cpp"), "-ldl")
    master, slave = pty.openpty()
    tty.setraw(master)
    received = []

    def instrument():
        buffer = b""
        deadline = time.time() + 20
        while time.time() < deadline and len(received) < 2:
            ready, _, _ = select.select([master], [], [], 0.2)
            if not ready:
                continue
            try:
                buffer += os.read(master, 1024)
            except OSError:
                return
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                received.append(line)
                os.write(master, b"\nFY6900\n" if line == b"UMO" else b"\n")

    t = threading.Thread(target=instrument, daemon=True)
    t.start()
    try:
        r = subprocess.run([str(exe), os.ttyname(slave), flow], capture_output=True, text=True, timeout=30)
    finally:
        t.join(5)
        os.close(slave)
        os.close(master)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.splitlines() == ["FY6900", "[]"]
    assert received == [b"UMO", b"WMW1"]

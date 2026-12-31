"""Le lecteur d'en-têtes C des bibliothèques (0.49), src/cdecl.cpp, seul : tests/banc_cdecl.cpp le compile avec src/json.cpp
et dit en JSON ce qu'il trouve dans un en-tête. Les en-têtes d'essai reprennent la forme de ceux des fournisseurs que
l'on rencontre sur un banc de test (FTDI, PEAK, National Instruments), et les tournures du préprocesseur et des
déclarations du C qu'ils emploient.

    python3 -m pytest tests/test_dll_entete.py
"""
import json
import os
import subprocess

import pytest

from harness import ROOT

BANC = None


# FILAIRE_BANC_SAN=1 : la lecture compilée avec ASan et UBSan, arrêtée à la première faute.
SANITIZE = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"] if os.environ.get("FILAIRE_BANC_SAN") else []


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    exe = str(tmp_path_factory.mktemp("banc_cdecl") / "banc_cdecl")
    r = subprocess.run(["g++", "-std=c++17", "-O1", "-g", *SANITIZE, "-Wall", "-Wextra", "-Werror", "-o", exe,
                        os.path.join(ROOT, "tests", "banc_cdecl.cpp"), os.path.join(ROOT, "src", "cdecl.cpp"), os.path.join(ROOT, "src", "json.cpp")],
                       capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, r.stderr
    return exe


def lit(banc, tmp_path, texte, *defines, voisins=None):
    d = tmp_path / "entetes"
    d.mkdir(exist_ok=True)
    (d / "lib.h").write_bytes(texte.encode("utf-8") if isinstance(texte, str) else texte)
    for nom, contenu in (voisins or {}).items():
        (d / nom).write_text(contenu, encoding="utf-8")
    r = subprocess.run([banc, str(d / "lib.h"), *defines], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def fonction(h, nom):
    return next(f for f in h["functions"] if f["name"] == nom)


def record(h, nom):
    return next(r for r in h["records"] if r["name"] == nom)


def erreurs(h):
    return [d["message"] for d in h["diagnostics"] if d["error"]]


FTDI = r"""/*++
Copyright © 2001-2021 Future Technology Devices International Limited
Module Name: ftd2xx.h
--*/
#ifndef FTD2XX_H
#define FTD2XX_H
#ifdef _WIN32
#include <windows.h>
#ifdef FTD2XX_EXPORTS
#define FTD2XX_API __declspec(dllexport)
#elif defined(FTD2XX_STATIC)
#define FTD2XX_API
#else
#define FTD2XX_API __declspec(dllimport)
#endif
#else
#include "WinTypes.h"
#define FTD2XX_API
#endif
typedef PVOID	FT_HANDLE;
typedef ULONG	FT_STATUS;
enum {
	FT_OK,
	FT_INVALID_HANDLE,
	FT_DEVICE_NOT_FOUND
};
#define FT_SUCCESS(status) ((status) == FT_OK)
#define FT_OPEN_BY_SERIAL_NUMBER	1
#define FT_BITS_8			(UCHAR) 8
typedef struct _ft_device_list_info_node {
	ULONG Flags;
	DWORD LocId;
	char SerialNumber[16];
	char Description[64];
	FT_HANDLE ftHandle;
} FT_DEVICE_LIST_INFO_NODE;
#ifdef __cplusplus
extern "C" {
#endif
	/** Ouvre le périphérique de ce rang. */
	FTD2XX_API
		FT_STATUS WINAPI FT_Open(
		int deviceNumber,
		FT_HANDLE *pHandle
		);
	FTD2XX_API FT_STATUS WINAPI FT_Read(FT_HANDLE ftHandle, LPVOID lpBuffer, DWORD dwBytesToRead, LPDWORD lpBytesReturned);
	FTD2XX_API FT_STATUS WINAPI FT_GetDeviceInfoList(FT_DEVICE_LIST_INFO_NODE *pDest, LPDWORD lpdwNumDevs);   // remplit la liste
#ifdef __cplusplus
}
#endif
#endif	/* FTD2XX_H */
"""


def test_un_entete_de_fournisseur(banc, tmp_path):
    """L'en-tête de FTDI : windows.h tenu pour lu (DWORD, PVOID, LPDWORD, WINAPI), la macro d'exportation qui devient
    __declspec(dllimport), WINAPI qui dit __stdcall, la struct nommée par son typedef, l'enum sans nom dont les noms sont
    des constantes, les #define d'une valeur, le commentaire qui précède une déclaration ou qui la suit sur sa ligne, et la
    déclaration telle qu'écrite."""
    h = lit(banc, tmp_path, FTDI)
    assert [f["name"] for f in h["functions"]] == ["FT_Open", "FT_Read", "FT_GetDeviceInfoList"]
    ft_open = fonction(h, "FT_Open")
    assert ft_open["call"] == "stdcall"
    assert ft_open["result"]["text"] == "FT_STATUS" and ft_open["result"]["spelling"] == "unsigned long" and ft_open["result"]["bytes"] == 4
    assert [(p["name"], p["type"]["text"]) for p in ft_open["params"]] == [("deviceNumber", "int"), ("pHandle", "FT_HANDLE*")]
    cible = ft_open["params"][1]["type"]["target"]
    assert cible["names"] == ["FT_HANDLE", "PVOID"] and cible["kind"] == "pointer" and cible["target"]["kind"] == "void"
    assert ft_open["comment"] == "Ouvre le périphérique de ce rang."
    assert ft_open["text"] == "FTD2XX_API FT_STATUS WINAPI FT_Open( int deviceNumber, FT_HANDLE *pHandle );"
    assert fonction(h, "FT_GetDeviceInfoList")["comment"] == "remplit la liste"
    read = fonction(h, "FT_Read")
    assert [p["type"]["text"] for p in read["params"]] == ["FT_HANDLE", "LPVOID", "DWORD", "LPDWORD"]
    node = record(h, "FT_DEVICE_LIST_INFO_NODE")
    assert node["tag"] == "_ft_device_list_info_node" and node["pack"] == 0
    assert [f["decl"] for f in node["fields"]] == ["ULONG Flags", "DWORD LocId", "char SerialNumber[16]", "char Description[64]", "FT_HANDLE ftHandle"]
    assert h["enums"][0]["name"] == "" and h["enums"][0]["values"] == [["FT_OK", 0], ["FT_INVALID_HANDLE", 1], ["FT_DEVICE_NOT_FOUND", 2]]
    assert h["constants"] == {"FT_OPEN_BY_SERIAL_NUMBER": 1, "FT_BITS_8": 8}
    assert erreurs(h) == []


def test_des_macros_qui_tiennent_lieu_de_types(banc, tmp_path):
    """PCANBasic.h nomme ses types par des #define (« #define TPCANHandle WORD »), suffixe ses constantes (« 0x51U ») et
    donne des valeurs par défaut aux paramètres en C++ seulement (une macro vide en C) ; une struct a un tableau d'octets."""
    h = lit(banc, tmp_path, r"""
#define TPCANHandle                 WORD    // Represents a PCAN hardware channel handle
#define TPCANStatus                 DWORD
#define TPCANMessageType            BYTE
#define PCAN_USBBUS1                0x51U  // PCAN-USB interface, channel 1
#define PCAN_BAUD_500K              0x001CU
typedef struct tagTPCANMsg
{
    DWORD             ID;
    TPCANMessageType  MSGTYPE;
    BYTE              LEN;
    BYTE              DATA[8];
} TPCANMsg;
#ifdef __cplusplus
extern "C" {
#define _DEF_ARG =0
#else
#define _DEF_ARG
#endif
/// <summary>
/// Initializes a PCAN Channel
/// </summary>
TPCANStatus __stdcall CAN_Initialize(TPCANHandle Channel, WORD Btr0Btr1, DWORD IOPort _DEF_ARG);
TPCANStatus __stdcall CAN_Read(TPCANHandle Channel, TPCANMsg* MessageBuffer);
#ifdef __cplusplus
}
#endif
""")
    init = fonction(h, "CAN_Initialize")
    assert [(p["name"], p["type"]["spelling"]) for p in init["params"]] == [("Channel", "unsigned short"), ("Btr0Btr1", "unsigned short"), ("IOPort", "unsigned long")]
    assert init["result"]["spelling"] == "unsigned long"
    assert init["comment"] == "Initializes a PCAN Channel"   # les balises <summary> d'un commentaire de documentation retirées
    assert [f["decl"] for f in record(h, "TPCANMsg")["fields"]] == ["DWORD ID", "BYTE MSGTYPE", "BYTE LEN", "BYTE DATA[8]"]
    assert h["constants"]["PCAN_USBBUS1"] == 0x51 and h["constants"]["PCAN_BAUD_500K"] == 0x1C
    assert erreurs(h) == []


NIDAQ = r"""
#ifdef __cplusplus
	extern "C" {
#endif
#ifdef __linux__
#define __CFUNC
#define __CFUNC_C
#define CVICDECL
#else
#define __CFUNC         __stdcall
#define __CFUNC_C       __cdecl
#define CVICDECL        __cdecl
#endif
#define CVICALLBACK     CVICDECL
#define DAQmx_Val_Volts                                                   10348 // Volts
#define DAQmx_Val_WaitInfinitely                                          -1.0
#define DAQmx_Name                                                        "nom"
#ifndef _NI_int32_DEFINED_
#define _NI_int32_DEFINED_
#if ((defined(__GNUG__) || defined(__GNUC__)) && defined(__x86_64__))
	typedef signed int         int32;
#else
	typedef signed long        int32;
#endif
#endif
#ifndef _NI_int32_DEFINED_
	typedef double int32;   /* jamais lu : déjà défini */
#endif
typedef unsigned long      uInt32;
typedef double             float64;
typedef uInt32             bool32;
typedef void*              TaskHandle;
typedef int32 (CVICALLBACK *DAQmxDoneEventCallbackPtr)(TaskHandle taskHandle, int32 status, void *callbackData);
int32 __CFUNC     DAQmxCreateTask                (const char taskName[], TaskHandle *taskHandle);
int32 __CFUNC     DAQmxReadAnalogF64             (TaskHandle taskHandle, int32 numSampsPerChan, float64 timeout, bool32 fillMode, float64 readArray[], uInt32 arraySizeInSamps, int32 *sampsPerChanRead, bool32 *reserved);
int32 __CFUNC     DAQmxRegisterDoneEvent         (TaskHandle task, uInt32 options, DAQmxDoneEventCallbackPtr callbackFunction, void *callbackData);
int32 __CFUNC_C   DAQmxSetChanAttribute          (TaskHandle taskHandle, const char channel[], int32 attribute, ...);
#ifdef __cplusplus
	}
#endif
"""


def test_les_types_d_un_autre_systeme_et_les_rappels(banc, tmp_path):
    """NIDAQmx.h choisit ses types selon le compilateur (le lecteur se place comme celui de Windows en 64 bits : int32 est
    un long), ne redéfinit pas ce qu'il a déjà défini, déclare un tableau en paramètre (« const char taskName[] », une
    adresse), un pointeur de fonction de rappel, une fonction à arguments variables en __cdecl ; ses constantes sont des
    entiers, des flottants, des chaînes."""
    h = lit(banc, tmp_path, NIDAQ)
    create = fonction(h, "DAQmxCreateTask")
    assert create["call"] == "stdcall" and create["result"]["spelling"] == "long" and create["result"]["names"] == ["int32"]
    nom = create["params"][0]
    assert nom["type"]["text"] == "const char*" and nom["fromArray"] is True
    lire = fonction(h, "DAQmxReadAnalogF64")
    assert [p["type"]["text"] for p in lire["params"]] == ["TaskHandle", "int32", "float64", "bool32", "float64*", "uInt32", "int32*", "bool32*"]
    assert lire["params"][4]["fromArray"] is True
    rappel = fonction(h, "DAQmxRegisterDoneEvent")["params"][2]["type"]
    assert rappel["kind"] == "pointer" and rappel["target"]["kind"] == "function" and rappel["target"]["call"] == "cdecl"
    variable = fonction(h, "DAQmxSetChanAttribute")
    assert variable["variadic"] is True and variable["call"] == "cdecl"
    assert h["constants"] == {"DAQmx_Val_Volts": 10348, "DAQmx_Val_WaitInfinitely": -1.0, "DAQmx_Name": "nom"}
    assert h["typedefs"]["int32"].startswith("int32 = int")
    assert erreurs(h) == []


def test_un_programme_32_bits(banc, tmp_path):
    """visatype.h donne à un attribut la taille d'une adresse, selon _WIN64 : l'en-tête se lit pour l'architecture du programme. Un
    size_t y reste un size_t, que le compilateur dimensionne."""
    texte = r"""
#if defined(_WIN64) && defined(_M_X64)
typedef unsigned __int64 ViAttrState;
#elif defined(_WIN32) && defined(_M_IX86)
typedef unsigned long ViAttrState;
#endif
long __stdcall viGetAttribute(unsigned long vi, unsigned long attribut, ViAttrState* etat);
int __cdecl remplir(char* tampon, size_t taille);
"""
    for options, attendu in ((("-m32",), "unsigned long"), ((), "unsigned long long")):
        h = lit(banc, tmp_path, texte, *options)
        assert erreurs(h) == [] and fonction(h, "viGetAttribute")["params"][2]["type"]["target"]["spelling"] == attendu, h
        taille = fonction(h, "remplir")["params"][1]["type"]
        assert taille["spelling"] == "size_t" and taille["bytes"] == 8


def test_le_preprocesseur(banc, tmp_path):
    """Les macros à paramètres (# et ## compris, les arguments variables), une macro simple qui donne le nom d'une macro à
    paramètres, #if / #elif / #else imbriqués, « defined » avec ou sans parenthèses, #undef, des macros données avant
    l'en-tête, et un #include "…" d'un en-tête voisin."""
    h = lit(banc, tmp_path, r"""
#define DECLARE(type, name, args) type name args;
#define CAT(a, b) a ## b
#define STR(x) #x
#define CALLER APPELLE
#define APPELLE(n) int n(void);
#define VARIADIQUE(nom, ...) int nom(__VA_ARGS__);
DECLARE(double, mesure, (int voie))
int CAT(lire_, voie)(int v);
CALLER(appel)
VARIADIQUE(somme, int a, int b)
const char* nom_du_fichier(void); /* STR(x) n'est pas développé dans un commentaire */
#if defined(OPTION) && OPTION > 2
int grande_option(void);
#elif defined OPTION
int petite_option(void);
#else
int sans_option(void);
#endif
#define TEMPORAIRE 1
#undef TEMPORAIRE
#ifdef TEMPORAIRE
int jamais(void);
#endif
#if 0
int jamais_non_plus(void);
#if 1
int toujours_pas(void);
#endif
#else
int sinon(void);
#endif
#include "voisin.h"
#include "absent.h"
""", "OPTION=1", voisins={"voisin.h": "int du_voisin(int x);\n"})
    noms = [f["name"] for f in h["functions"]]
    assert noms == ["mesure", "lire_voie", "appel", "somme", "nom_du_fichier", "petite_option", "sinon", "du_voisin"]
    assert [p["name"] for p in fonction(h, "somme")["params"]] == ["a", "b"]
    assert fonction(h, "du_voisin")["file"] == "voisin.h"
    h2 = lit(banc, tmp_path, "#if defined(OPTION) && OPTION > 2\nint grande(void);\n#endif\n", "OPTION=5")
    assert [f["name"] for f in h2["functions"]] == ["grande"]


def test_l_alignement_des_structures(banc, tmp_path):
    """#pragma pack sous toutes ses formes, les en-têtes pshpack1.h et poppack.h de Windows, et __attribute__((packed)) :
    chaque struct garde l'alignement en vigueur à sa définition."""
    h = lit(banc, tmp_path, r"""
typedef struct { char a; int b; } Naturelle;
#pragma pack(push, 1)
typedef struct { char a; int b; } Serree;
#pragma pack(push, 2)
typedef struct { char a; int b; } Deux;
#pragma pack(pop)
typedef struct { char a; int b; } EncoreSerree;
#pragma pack(pop)
#include <pshpack4.h>
typedef struct { char a; double b; } Quatre;
#include <poppack.h>
#pragma pack(8)
typedef struct { char a; } Huit;
#pragma pack()
struct __attribute__((packed)) Gnu { char a; int b; };
typedef struct { char a; int b; } __attribute__((packed)) GnuApres;
typedef struct { char a; } Fin;
""")
    packs = {r["name"]: r["pack"] for r in h["records"]}
    assert packs == {"Naturelle": 0, "Serree": 1, "Deux": 2, "EncoreSerree": 1, "Quatre": 4, "Huit": 8, "Gnu": 1, "GnuApres": 1, "Fin": 0}


def test_les_declarateurs(banc, tmp_path):
    """Pointeurs de pointeurs, const de part et d'autre de l'étoile, tableaux dont la taille est une expression (une macro,
    une constante d'énumération, une conversion de type), paramètres sans nom, « (void) » et « () », pointeur de fonction
    en paramètre, fonction qui rend un pointeur de fonction, les entiers à la mode de MSVC, size_t et ses semblables."""
    h = lit(banc, tmp_path, r"""
#define TAILLE 4
enum { VOIES = 3 };
typedef struct { double v[TAILLE * 2]; int c[VOIES]; char n[(int)16]; unsigned __int64 big; size_t taille; } Bloc;
int f1(char** argv, const char* const* noms, int* const p);
int f2(int, double, const Bloc*);
int f3(void);
int f4();
int f5(int (*rappel)(int, void*), void (__stdcall *autre)(void));
int (*f6(int x))(double);
unsigned __int64 f7(__int32 a, unsigned __int8 b, long long c, unsigned short d, signed char e, wchar_t w, bool ok, _Bool ok2);
ptrdiff_t f8(intptr_t a, uintptr_t b, ssize_t c);
""")
    f1 = fonction(h, "f1")["params"]
    assert [p["type"]["text"] for p in f1] == ["char**", "const char* const*", "int* const"]
    f2 = fonction(h, "f2")["params"]
    assert [p["name"] for p in f2] == ["", "", ""] and f2[2]["type"]["text"] == "const Bloc*"
    assert fonction(h, "f3")["params"] == [] and fonction(h, "f4")["params"] == []
    f5 = fonction(h, "f5")["params"]
    assert f5[0]["type"]["target"]["kind"] == "function" and f5[0]["type"]["target"]["params"] == 2
    assert f5[1]["type"]["target"]["call"] == "stdcall"
    f6 = fonction(h, "f6")
    assert f6["result"]["kind"] == "pointer" and f6["result"]["target"]["kind"] == "function"
    f7 = fonction(h, "f7")
    assert f7["result"]["spelling"] == "unsigned long long"
    assert [(p["type"]["kind"], p["type"].get("bytes"), p["type"].get("signed")) for p in f7["params"]] == [
        ("int", 4, True), ("int", 1, False), ("int", 8, True), ("int", 2, False), ("int", 1, True), ("wchar", 2, None), ("bool", 1, None), ("bool", 1, None)]
    f8 = fonction(h, "f8")
    assert f8["result"]["spelling"] == "ptrdiff_t" and f8["result"]["pointerSized"] is True
    assert [p["type"]["spelling"] for p in f8["params"]] == ["intptr_t", "uintptr_t", "ptrdiff_t"]
    bloc = record(h, "Bloc")
    assert [f["decl"] for f in bloc["fields"]] == ["double v[8]", "int c[3]", "char n[16]", "unsigned long long big", "size_t taille"]


def test_les_annotations_de_windows(banc, tmp_path):
    """Les annotations SAL des en-têtes de Windows disent le sens d'un pointeur et la taille d'un tampon : le lecteur les
    garde avec leur argument ; les anciennes (__in, __out_ecount) aussi."""
    h = lit(banc, tmp_path, r"""
BOOL WINAPI Lire(_In_ HANDLE h, _Out_writes_bytes_(cb) LPVOID tampon, _In_ DWORD cb, _Out_opt_ LPDWORD lus);
int Ecrire(_In_reads_(n) const double* valeurs, _In_ int n, _Inout_ int* compteur, _Outptr_ void** objet);
int Ancien(__in int a, __out_ecount(n) char* b, __in int n);
_Check_return_ _Success_(return != 0) int Verifie(_In_z_ const char* nom);
""")
    sal = lambda f: [(p["name"], p.get("sal", ""), p.get("salArg", "")) for p in fonction(h, f)["params"]]
    assert sal("Lire") == [("h", "_In_", ""), ("tampon", "_Out_writes_bytes_", "cb"), ("cb", "_In_", ""), ("lus", "_Out_opt_", "")]
    assert sal("Ecrire") == [("valeurs", "_In_reads_", "n"), ("n", "_In_", ""), ("compteur", "_Inout_", ""), ("objet", "_Outptr_", "")]
    assert sal("Ancien") == [("a", "__in", ""), ("b", "__out_ecount", "n"), ("n", "__in", "")]
    assert sal("Verifie") == [("nom", "_In_z_", "")]
    assert fonction(h, "Lire")["call"] == "stdcall" and fonction(h, "Lire")["result"]["names"] == ["BOOL"]


def test_ce_qui_est_saute_et_ce_qui_est_dit(banc, tmp_path):
    """Ce que le lecteur ne prend pas, il le saute et le dit : une déclaration mal formée (la suivante se lit), une macro
    inconnue devant un type (lue comme une macro sans effet), un type que rien ne définit (gardé tel quel, la traduction
    le refusera), du C++, une fonction définie dans l'en-tête, une variable, un #error, un #if sans #endif. Une marque
    d'ordre des octets (UTF-8) et des fins de ligne de Windows ne gênent pas."""
    h = lit(banc, tmp_path, ("\ufeff" + r"""
int casse(int a,, int b);
int apres(int a);
MON_API int exporte(void);
int inconnu(TypeAilleurs t, TypeAilleurs* p);
class Objet { public: int x; };
namespace espace { int dedans(void); }
static inline int definie(int x) { return x * 2; }
extern int variable_globale;
int encore(void);
#error ceci est un message
#if 1
int dans_un_if(void);
""").replace("\n", "\r\n"))
    assert [f["name"] for f in h["functions"]] == ["apres", "exporte", "inconnu", "encore", "dans_un_if"]
    inconnu = fonction(h, "inconnu")["params"]
    assert inconnu[0]["type"]["kind"] == "unknown" and inconnu[0]["type"]["unknown"] == "TypeAilleurs"
    assert inconnu[1]["type"]["target"]["unknown"] == "TypeAilleurs"
    messages = [(d["line"], d["message"], d["error"]) for d in h["diagnostics"]]
    assert any(line == 2 and error and "déclaration ignorée" in m for line, m, error in messages), messages
    assert any("« MON_API » : nom inconnu, lu comme une macro sans effet" == m for _, m, _ in messages), messages
    assert any("du C++" in m and not error for _, m, error in messages), messages
    assert any(m == "#error ceci est un message" and error for _, m, error in messages), messages
    assert any("n'a pas de #endif" in m for _, m, _ in messages), messages


def test_un_gros_entete(banc, tmp_path):
    """Des milliers de constantes et de fonctions, comme dans NIDAQmx.h : tout se lit, vite."""
    lignes = ["typedef long int32;", "typedef void* TaskHandle;"]
    for k in range(3000):
        lignes.append(f"#define DAQmx_Val_Constante_{k} {k * 7}")
    for k in range(1500):
        lignes.append(f"int32 __stdcall DAQmxFonction{k}(TaskHandle tache, const char canal[], double valeur, int32* lus);")
    import time
    t0 = time.time()
    h = lit(banc, tmp_path, "\n".join(lignes) + "\n")
    assert time.time() - t0 < 10
    assert len(h["functions"]) == 1500 and len(h["constants"]) == 3000
    assert h["constants"]["DAQmx_Val_Constante_2999"] == 2999 * 7

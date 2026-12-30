#!/usr/bin/env python3
"""Refait les fiches de l'explorateur de bibliothèques (web/bib/) depuis les « packs » de CPM, l'application de l'utilisateur.

    python3 -I tools/bibliotheques.py <dossier data de CPM> [<dossier web/bib>]

CPM range ses fiches par environnement, bibliothèque, catégorie, groupe. On en garde le rangement, dont les noms passent en
français (NOMS), et de chaque fiche ce que l'explorateur montre ou insère ; les textes des fiches restent en anglais, comme dans
CPM. Trois fichiers : c.json, cpp.json, qt.json, chacun d'une fiche par ligne :

    name     le nom ; kind : function, method, class, struct, enum, type, macro, constant, variable, concept, keyword, operator,
             attribute, command, snippet (un morceau de code), reference, note
    returns  ce que rend une fonction ; returnsWhat, ce que c'est
    sig      la déclaration, si elle diffère de ce qu'on insère
    insert   ce qu'on insère, si ce n'est pas le nom ; {{x}} : la valeur du paramètre x
    header   les en-têtes à inclure, séparés par des virgules
    what     une phrase ; more : la suite, où ``` entoure du code
    params   [nom, type, ce qu'il est, valeur d'office, réglages] ; réglages : options (le rang d'une liste de choices), presets
             (des valeurs courantes), map (ce que vaut chaque choix), when ([paramètre, valeur] : il ne sert qu'alors), path
             (« file » ou « folder »)
    methods  [déclaration, ce qu'elle fait] ; values : [nom, ce qu'il veut dire]

choices : les listes de valeurs, [valeur, ce qu'elle veut dire]. Un pack qu'on ajoute (SDL, OpenCV…) : son fichier dans PACKS, ses
noms dans NOMS ; le script dit ceux qui manquent.
"""
import json
import os
import re
import sys

# fichier du pack → [(environnement, bibliothèque de CPM, fichier écrit)]
PACKS = {
    "c_language_pack.json": [("C", "C Language", "c"), ("C", "C DLL Helpers", "c")],
    "cpp_language_pack.json": [("C++", "C++ Language", "cpp"), ("C++", "C++ DLL Helpers", "cpp"), ("C++", "Qt Language", "qt"), ("C++", "Qt QML", "qt")],
}

NOMS = {
    # Les bibliothèques
    "C Language": "C", "C DLL Helpers": "DLL, en C", "C++ Language": "C++", "C++ DLL Helpers": "DLL, en C++", "Qt Language": "Qt", "Qt QML": "Qt QML",
    # C
    "Basic": "Bases",
    "Project skeletons & translation units": "Squelettes de fichiers",
    "Core language keywords": "Mots du langage",
    "Modern & compatibility keywords": "Mots récents et de compatibilité",
    "Legacy storage-class keywords": "Anciens mots",
    "Control flow & basic loops": "Conditions et boucles",
    "Logical, comparison & arithmetic operators": "Opérateurs logiques et de calcul",
    "Bitwise operators & masks": "Opérateurs bit à bit, masques",
    "Declarations, structs, enums & typedefs": "Déclarations, structures, énumérations",
    "Pointers, arrays & strings basics": "Pointeurs, tableaux et chaînes",
    "Functions, prototypes & callbacks basics": "Fonctions, prototypes et rappels",
    "Preprocessor, feature detection & attributes": "Préprocesseur et attributs",
    "Error handling basics": "Traiter les erreurs",
    "Standard Library": "Bibliothèque standard",
    "ANSI C": "ANSI C",
    "stdlib conversion, allocation & process API": "Conversions, mémoire, processus (stdlib)",
    "ctype character classification API": "Sortes de caractères (ctype)",
    "math direct API": "Mathématiques (math)",
    "time direct API": "Temps (time)",
    "errno and diagnostics API": "Erreurs (errno)",
    "stdlib numeric, random & termination API": "Nombres, hasard, fin du programme (stdlib)",
    "extended ctype character classification API": "Sortes de caractères, suite (ctype)",
    "extended math direct API": "Mathématiques, suite (math)",
    "extended time direct API": "Temps, suite (time)",
    "locale direct API": "Langue et région (locale)",
    "signal & assertion direct API": "Signaux et assertions",
    "stdint & inttypes portability API": "Entiers de taille fixe (stdint, inttypes)",
    "complex number direct API": "Nombres complexes (complex)",
    "IO Stream": "Entrées et sorties",
    "stdio direct file API": "Fichiers (stdio)",
    "stdio console, scanning & stream state API": "Console, lecture, état d'un flux (stdio)",
    "Utility": "Chaînes et mémoire",
    "string and memory direct API": "Chaînes et mémoire (string)",
    "advanced string & tokenization API": "Chaînes, suite : découper, chercher (string)",
    "C23 bit utilities <stdbit.h>": "C23 : bits (stdbit)",
    "C23 checked integer arithmetic <stdckdint.h>": "C23 : calculs entiers vérifiés (stdckdint)",
    "C23 memory, string, Unicode & time additions": "C23 : mémoire, chaînes, Unicode, temps",
    "Types, Structures & Binary Layout": "Types, structures, disposition binaire",
    "Fundamental & fixed-width types": "Types de base et de taille fixe",
    "Generic dispatch": "Choix selon le type (_Generic)",
    "Layout, alignment & representation": "Disposition et alignement",
    "Embedded constants, endianness & serialization helpers": "Boutisme et mise en octets",
    "Pointers, Arrays & Strings": "Pointeurs, tableaux et chaînes",
    "Pointer aliasing, out-parameters & ABI patterns": "Pointeurs : sorties, alias",
    "Strings & formatting": "Chaînes et mise en forme",
    "Functions, Callbacks & Variadics": "Fonctions, rappels, arguments variables",
    "Advanced callback patterns": "Rappels avec contexte",
    "Function pointers & dispatch tables": "Pointeurs de fonctions, tables",
    "Variadic functions": "Fonctions à arguments variables",
    "Modern C API contracts & ownership": "Contrats d'une interface en C",
    "Memory & Lifetime": "Mémoire et durée de vie",
    "Allocation strategies": "Stratégies d'allocation",
    "Ownership & copying patterns": "Propriété et copie",
    "Dynamic allocation & pointer trees": "Allocation dynamique, pointeurs à étages",
    "Allocation safety, resizing & arenas": "Allocation sûre, redimensionner, arènes",
    "Collections & Algorithms": "Collections et algorithmes",
    "Dynamic arrays & buffers": "Tableaux dynamiques",
    "Linked structures & traversal": "Listes chaînées",
    "Hash tables & lookup helpers": "Tables de hachage",
    "Ring buffer direct helpers": "Tampons circulaires",
    "Embedded buffer patterns": "Tampons embarqués",
    "Files, Streams & Configuration": "Fichiers, flux, configuration",
    "Process streams direct API": "Flux d'un processus (popen)",
    "POSIX file descriptors & filesystem direct API": "POSIX : descripteurs et fichiers",
    "Win32 files & directories direct API": "Win32 : fichiers et dossiers",
    "cJSON direct API": "JSON avec cJSON",
    "Jansson direct API": "JSON avec Jansson",
    "POSIX paths, environment & CLI direct API": "POSIX : chemins, environnement, arguments",
    "Win32 paths & environment direct API": "Win32 : chemins et environnement",
    "SQLite3 direct API": "SQLite 3",
    "inih INI parser direct API": "Fichiers INI avec inih",
    "POSIX regex, glob & fnmatch direct API": "POSIX : expressions, motifs de noms",
    "zlib compression direct API": "Compression avec zlib",
    "json-c direct API": "JSON avec json-c",
    "libxml2 DOM direct API": "XML avec libxml2",
    "Expat streaming XML direct API": "XML au fil de l'eau avec Expat",
    "LZ4 block compression direct API": "Compression avec LZ4",
    "libarchive read & write direct API": "Archives avec libarchive",
    "Time, Timers & Delays": "Temps, minuteries, attentes",
    "POSIX clocks & sleep direct API": "POSIX : horloges et attentes",
    "POSIX wall-clock direct API": "POSIX : l'heure",
    "POSIX interval timers direct API": "POSIX : minuteries",
    "Win32 high-resolution timing & delays direct API": "Win32 : mesurer le temps, attendre",
    "Win32 waitable timer direct API": "Win32 : minuteries à attendre",
    "Threads, Atomics & Synchronization": "Fils, atomiques, synchronisation",
    "C11 atomics direct API": "C11 : atomiques",
    "C11 threads direct API": "C11 : fils",
    "POSIX pthread direct API": "POSIX : fils (pthread)",
    "Win32 threads & synchronization direct API": "Win32 : fils et synchronisation",
    "ISR-safe flags & critical-section patterns": "Interruptions et sections critiques",
    "Atomic memory ordering & lock-free patterns": "Ordre des accès, sans verrou",
    "Processes, IPC & Signals": "Processus, communication, signaux",
    "POSIX processes, signals & IPC direct API": "POSIX : processus, signaux, tubes",
    "POSIX descriptor readiness direct API": "POSIX : attendre un descripteur",
    "Win32 processes, IPC & errors direct API": "Win32 : processus, tubes, erreurs",
    "Linux file-descriptor event integration direct API": "Linux : événements (epoll, inotify…)",
    "Networking & Web": "Réseau et Web",
    "Portable BSD socket direct API": "Sockets",
    "Address resolution & byte order direct API": "Adresses et ordre des octets",
    "Winsock lifecycle direct API": "Winsock : ouvrir, fermer",
    "libcurl easy direct API": "HTTP avec libcurl",
    "Advanced sockets & local IPC direct API": "Sockets, suite ; sockets locales",
    "libcurl advanced options direct API": "libcurl, suite",
    "OpenSSL TLS client direct API": "TLS avec OpenSSL",
    "Device I/O: Serial, USB & Buses": "Matériel : port série, USB, bus",
    "Bus frame & transaction descriptors": "Trames et échanges d'un bus",
    "Win32 console input direct API": "Win32 : clavier de la console",
    "Memory-mapped register direct patterns": "Registres en mémoire",
    "POSIX termios UART direct API": "POSIX : port série (termios)",
    "Win32 serial COM direct API": "Win32 : port série (COM)",
    "Linux ioctl bus direct patterns": "Linux : bus I2C, SPI (ioctl)",
    "HIDAPI direct API": "USB HID avec HIDAPI",
    "libusb synchronous direct API": "USB avec libusb",
    "Diagnostics, Logging & Testing": "Diagnostic, journal, essais",
    "Local logging & tracing helpers": "Écrire un journal",
    "Checksums, CRC & frame validation helpers": "Sommes de contrôle, CRC",
    "System logging & debugger direct API": "Journal du système, débogueur",
    "Checked arithmetic & lightweight tests": "Calculs vérifiés, petits essais",
    "OpenSSL EVP digest, encoding & random direct API": "Empreintes, Base64, hasard avec OpenSSL",
    "libuuid direct API": "Identifiants avec libuuid",
    "Undefined-behavior checks & sanitizers": "Comportements indéfinis, sanitizers",
    "Build, Portability & Interop": "Compilation, portabilité",
    "C and C++ ABI boundaries": "Entre C et C++",
    "CMake C projects": "CMake pour du C",
    "Platform detection": "Reconnaître la plateforme",
    "Shared libraries & ABI": "Bibliothèques partagées",
    "Compiler attributes & embedded portability": "Attributs du compilateur",
    "Compiler diagnostics & sanitizers": "Avertissements et sanitizers",
    "Compression, TLS & regex build snippets": "Lier zlib, OpenSSL, regex",
    "Data-format, archive & UUID build snippets": "Lier les bibliothèques de formats",
    "C language mode & conformance flags": "Norme du C, options",
    "Architecture & Patterns": "Architecture",
    "Layering & portability": "Couches et portabilité",
    "Opaque modules": "Modules opaques",
    "State machines": "Machines à états",
    "Test bench & state-machine patterns": "Banc d'essai",
    "Binary protocol framing helpers": "Trames d'un protocole binaire",
    "Language Semantics & Modern C": "Le langage en détail, C moderne",
    "Standards, conformance & feature detection": "Normes et ce que le compilateur connaît",
    "C23 declarations, inference & constants": "C23 : déclarations et constantes",
    "Attributes & diagnostics": "Attributs",
    "Preprocessor, compile-time generation & embedding": "Préprocesseur, #embed",
    "Expressions, conversions & sequencing": "Expressions, conversions, ordre",
    "Object representation, lifetime & aliasing": "Représentation, durée de vie, alias",
    "Advanced declarators, arrays & variably-modified types": "Déclarations complexes, tableaux variables",
    "Legacy, deprecated & removed features": "Ce qui est ancien ou retiré",
    # DLL
    "Exports, ABI & Calling Conventions": "Exporter, conventions d'appel",
    "Keywords & calling conventions": "Mots et conventions d'appel",
    "Export declarations & macros": "Déclarations et macros d'export",
    "Windows Loader API": "Charger une DLL (Windows)",
    "LoadLibrary variants & unloading": "Charger, décharger (LoadLibrary)",
    "GetProcAddress symbol resolution": "Trouver une fonction (GetProcAddress)",
    "Loaded module handles & paths": "Modules chargés, leur chemin",
    "Secure DLL-search configuration": "Où les DLL sont cherchées",
    "DLL thread notification control": "Annonces des fils à une DLL",
    "DLL Entry Point & Lifecycle": "DllMain",
    "Configurable DllMain templates": "Modèles de DllMain",
    "Lifecycle guidance": "Ce que DllMain peut faire",
    "POSIX Shared Object API": "Bibliothèques partagées POSIX",
    "POSIX direct API": "dlopen, dlsym…",
    "Recipes — Runtime Loading & Plugin Boundaries": "Recettes : charger à l'exécution, greffons",
    "Typed loading recipes": "Charger avec le bon type",
    "Reference notes": "Notes",
    # C++
    "Keywords": "Mots du langage", "Snippets": "Morceaux de code",
    "Error handling & exceptions": "Erreurs et exceptions",
    "Structs, enums & type aliases": "Structures, énumérations, alias",
    "Class lifecycle & initialization": "Classes : création, copie, fin",
    "Functions & overloading": "Fonctions et surcharge",
    "Inheritance & polymorphism": "Héritage et polymorphisme",
    "Logical & comparison operators": "Opérateurs logiques, comparaisons",
    "Arithmetic & assignment operators": "Opérateurs de calcul et d'affectation",
    "Bitwise operators": "Opérateurs bit à bit",
    "Scope, access & linkage": "Portée, accès, édition de liens",
    "Operator overloading": "Surcharge des opérateurs",
    "Overview & scope rules": "Vue d'ensemble",
    "Member overloads": "Comme membres",
    "Friend & non-member overloads": "Comme fonctions libres ou amies",
    "Comparisons & special forms": "Comparaisons, formes particulières",
    "Initialization, deduction & value categories": "Initialisation, déduction, valeurs",
    "C++23 language features": "C++23 : le langage",
    "Standard language support types": "Types du langage",
    "OOP & Inheritance": "Objets et héritage",
    "Java migration equivalents": "Équivalents de Java",
    "Object model & polymorphism": "Modèle objet, polymorphisme",
    "Functions": "Fonctions",
    "Callbacks & Lambdas": "Rappels et lambdas",
    "Lambda syntax and captures": "Lambda : écriture et captures",
    "Lambda signatures": "Lambda : paramètres et retour",
    "Advanced lambdas": "Lambdas, suite",
    "Callback storage and invocation": "Garder et appeler un rappel",
    "Lifetime and async safety": "Durée de vie, asynchrone",
    "Functions & Callables": "Ce qui s'appelle",
    "Function pointers": "Pointeurs de fonctions",
    "Invocation adapters": "Adapter un appel (std::invoke, std::bind…)",
    "Variadic & generic callables": "Arguments variables, génériques",
    "Templates": "Modèles (templates)",
    "Templates & Generic Code": "Modèles et code générique",
    "Core template patterns": "Écrire un modèle",
    "Concepts & constraints (C++20)": "Concepts et contraintes (C++20)",
    "Type traits, transformations & SFINAE": "Traits de type, SFINAE",
    "Specialization, deduction & dependent names": "Spécialisation, déduction",
    "Parameter packs & forwarding": "Paquets de paramètres, transmission",
    "Requires expressions & constraint design": "Expressions requires",
    "Advanced concepts": "Concepts, suite",
    "Advanced traits & transformations": "Traits de type, suite",
    "Advanced template mechanics": "Modèles, suite",
    "Containers": "Conteneurs",
    "STL Sequential Containers": "Conteneurs en suite",
    "Container selection": "Lequel choisir",
    "std::array": "std::array", "std::vector": "std::vector", "std::deque": "std::deque", "std::list": "std::list", "std::forward_list": "std::forward_list",
    "Strings and views": "Chaînes et vues",
    "Views and specialized storage": "Vues, stockages particuliers",
    "STL Ordered Associative Containers": "Conteneurs associatifs triés",
    "std::set and std::multiset": "std::set, std::multiset",
    "std::map and std::multimap": "std::map, std::multimap",
    "Range lookup": "Chercher un intervalle",
    "Custom ordering": "Choisir l'ordre",
    "STL Unordered Associative Containers": "Conteneurs associatifs par hachage",
    "std::unordered_set and multiset": "std::unordered_set",
    "std::unordered_map and multimap": "std::unordered_map",
    "Hashing and capacity": "Hachage et capacité",
    "Pitfalls": "Pièges",
    "STL Container Adaptors": "Piles et files",
    "std::stack": "std::stack", "std::queue": "std::queue", "std::priority_queue": "std::priority_queue",
    "Modern containers & multidimensional views": "Conteneurs récents, vues à plusieurs dimensions",
    "Text, Parsing & Regex": "Texte et expressions régulières",
    "String conversions": "Convertir une chaîne",
    "Regular expressions": "Expressions régulières",
    "Character classification & case conversion": "Sortes de caractères, casse",
    "C++26 text encoding preview": "C++26 : encodage du texte",
    "Iterators & Traversal": "Itérateurs et parcours",
    "Iterator categories": "Sortes d'itérateurs",
    "Classic traversal loops": "Boucles de parcours",
    "Mutation-safe traversal": "Modifier en parcourant",
    "Reverse traversal": "À l'envers",
    "Iterator utilities": "Outils pour itérateurs",
    "Insertion iterators": "Itérateurs d'insertion",
    "Stream iterators": "Itérateurs de flux",
    "Ranges views": "Vues (ranges)",
    "ranges type system & lifetime": "Types et durée de vie",
    "advanced C++23 adaptors & results": "C++23 : adaptateurs",
    "Legacy traversal patterns": "Anciens parcours",
    "Algorithms & Ranges": "Algorithmes",
    "Algorithm selection": "Lequel choisir",
    "advanced ranges guidance": "Bien se servir des ranges",
    "Searching and predicates": "Chercher, vérifier",
    "Sorting and ordering": "Trier",
    "Mutation and removal": "Modifier, retirer",
    "Transformation and aggregation": "Transformer, réduire",
    "Copy and movement": "Copier, déplacer",
    "Set algorithms": "Ensembles triés",
    "Ranges algorithms": "Algorithmes sur ranges",
    "Heap & permutation algorithms": "Tas et permutations",
    "Partition algorithms": "Partitions",
    "Math, Random & Bit Utilities": "Mathématiques, hasard, bits",
    "Common mathematical functions": "Fonctions courantes",
    "Generic numeric algorithms": "Algorithmes numériques",
    "Random engines & distributions": "Hasard : moteurs et lois",
    "Bit manipulation (C++20 / C++23)": "Bits (C++20, C++23)",
    "Mathematical constants (C++20)": "Constantes (C++20)",
    "Numeric sequences, scans & reductions": "Suites, cumuls, réductions",
    "Complex numbers": "Nombres complexes",
    "C++26 SIMD & linear algebra preview": "C++26 : SIMD, algèbre linéaire",
    "Compile-time ratios & valarray": "Rapports, valarray",
    "C++26 saturating integer arithmetic preview": "C++26 : calculs entiers bornés",
    "Extended floating-point types (C++23)": "Flottants étendus (C++23)",
    "Files & Streams": "Fichiers et flux",
    "Standard streams & filesystem": "Flux et fichiers",
    "JSON - nlohmann/json": "JSON avec nlohmann/json",
    "INI, TOML & configuration": "INI, TOML, configuration",
    "CSV & delimited text": "CSV",
    "Binary data & serialization": "Données binaires",
    "Linux POSIX filesystem": "Linux : fichiers POSIX",
    "Stream formatting & manipulators": "Mise en forme d'un flux",
    "Filesystem metadata & permissions": "Dates, tailles, droits",
    "Filesystem path operations": "Chemins",
    "Filesystem directory traversal": "Parcourir un dossier",
    "Span streams & formatted output (C++23)": "Flux sur un tampon, std::print (C++23)",
    "Stream buffer internals": "Tampons d'un flux",
    "Time zones & calendar database (C++20)": "Fuseaux horaires (C++20)",
    "Calendar types & civil dates (C++20)": "Dates (C++20)",
    "Duration, time-point & calendar accessors": "Durées et instants",
    "Memory & Ownership": "Mémoire et propriété",
    "Ownership & RAII": "Propriété, RAII",
    "Raw memory algorithms": "Mémoire brute",
    "Polymorphic memory resources (PMR)": "Ressources de mémoire (PMR)",
    "Advanced allocator API": "Allocateurs, suite",
    "Allocators & alignment": "Allocateurs et alignement",
    "Allocator propagation & scoped allocation": "Transmettre un allocateur",
    "allocator_traits details": "allocator_traits",
    "uses-allocator construction": "Construire avec un allocateur",
    "practical allocator patterns": "Recettes d'allocateurs",
    "Dynamic arrays & pointer trees": "Tableaux dynamiques, pointeurs à étages",
    "Pointers, References & Smart Pointers": "Pointeurs et références",
    "Raw pointers & const qualifiers": "Pointeurs nus et const",
    "References & observers": "Références",
    "Smart pointers & ownership": "Pointeurs intelligents",
    "Pointers to members": "Pointeurs sur membre",
    "Object Model & Low-Level Semantics": "Modèle objet, bas niveau",
    "Lifetime, storage & temporaries": "Durée de vie, temporaires",
    "Object representation, layout & aliasing": "Représentation, disposition, alias",
    "Storage reuse, placement & explicit lifetime": "Réemploi d'un emplacement",
    "ABI-safe boundaries & binary layout guidance": "Frontières binaires sûres",
    "Concurrency": "Concurrence",
    "Threads & lifecycle": "Fils",
    "Mutexes & locking": "Verrous",
    "Condition variables & producer-consumer": "Variables de condition, producteur et consommateur",
    "Atomics & memory ordering": "Atomiques, ordre des accès",
    "memory-order constants": "Ordres mémoire",
    "atomic_ref API": "atomic_ref",
    "fences, lock-free checks & patterns": "Barrières, sans verrou",
    "Concurrency quick reference": "L'essentiel",
    "Futures, promises & async": "Résultats à venir (future, async)",
    "C++20 synchronization primitives": "C++20 : sémaphores, barrières",
    "Parallel algorithms & execution policies": "Algorithmes parallèles",
    "Practical concurrent patterns": "Recettes",
    "C++26 execution control preview": "C++26 : exécution",
    "Coroutines (C++20)": "Coroutines (C++20)",
    "Coroutine fundamentals": "Coroutines",
    "promise_type protocol": "promise_type",
    "coroutine_handle & frame control": "coroutine_handle",
    "advanced await, continuation & lifetime patterns": "Attendre, enchaîner",
    "Errors, Diagnostics & Utilities": "Erreurs et diagnostic",
    "Exceptions & result types": "Exceptions et résultats",
    "Logging, nested exceptions & stack traces": "Journal, exceptions imbriquées, pile d'appels",
    "C++26 debugging support preview": "C++26 : débogage",
    "System & Runtime": "Système et exécution",
    "Process termination & callbacks": "Fin du programme",
    "Runtime type information": "Type à l'exécution",
    "Locale-independent and locale-sensitive notes": "Langue et région",
    "Program arguments & environment": "Arguments, environnement",
    "Lightweight timing & cache-line hints": "Mesurer, lignes de cache",
    "Runtime contracts & unreachable paths": "Contrats, chemins impossibles",
    "Modern Standard Utilities": "Outils modernes",
    "Value wrappers & result types": "optional, variant, expected…",
    "Diagnostics, formatting & bit utilities": "Mise en forme, diagnostic, bits",
    "Tuple-like values & reference wrappers": "tuple, pair, références",
    "Core utilities & limits": "Outils de base, limites",
    "Comparison, Hashing & Compile-Time": "Comparer, hacher, calculer à la compilation",
    "Three-way comparison (C++20)": "Comparaison à trois issues (C++20)",
    "Compile-time evaluation & type identity": "À la compilation",
    "Language Structure, Modules & Attributes": "Modules, attributs, préprocesseur",
    "Modules (C++20)": "Modules (C++20)",
    "Standard attributes": "Attributs",
    "Preprocessor & feature detection": "Préprocesseur",
    "Language Evolution & Portability": "Évolution, portabilité",
    "Standards & feature detection": "Normes",
    "C++23 completion guide": "C++23",
    "C++26 preview & migration watch": "C++26",
    "specialized low-level preview": "C++26, bas niveau",
    "Headers, compatibility & feature macros": "En-têtes, macros de version",
    "Testing & Quality": "Essais et qualité",
    "GoogleTest": "GoogleTest", "Catch2": "Catch2",
    "Build, CMake & Diagnostics": "Compilation, CMake",
    "CMake project and targets": "CMake : projet et cibles",
    "CMake target properties and dependencies": "CMake : réglages d'une cible",
    "CTest integration": "CTest",
    "Device I/O: Serial & USB": "Matériel : port série, USB",
    "API selection": "Laquelle choisir",
    "Portable serial with Boost.Asio": "Port série avec Boost.Asio",
    "Windows COM port - Win32": "Windows : port COM",
    "POSIX serial with termios": "POSIX : port série (termios)",
    "USB with libusb": "USB avec libusb",
    "USB HID with HIDAPI": "USB HID avec HIDAPI",
    "Linux device discovery": "Linux : trouver un appareil",
    "Web & Ethernet": "Web et Ethernet",
    "Architecture": "Architecture",
    "TCP and UDP with Boost.Asio": "TCP et UDP avec Boost.Asio",
    "HTTP client with libcurl": "Client HTTP avec libcurl",
    "REST backend with cpp-httplib": "Serveur REST avec cpp-httplib",
    "JavaScript frontend counterpart": "Côté page, en JavaScript",
    "WebSocket with Boost.Beast": "WebSocket avec Boost.Beast",
    "Communication & Connectivity": "Communication",
    "Architecture & protocol selection": "Choisir un protocole",
    "Framing & integrity": "Trames et contrôle",
    "Wi-Fi": "Wi-Fi", "Linux NetworkManager & nl80211": "Linux : NetworkManager, nl80211",
    "Bluetooth": "Bluetooth", "Linux BlueZ D-Bus": "Linux : BlueZ",
    "Local IPC": "Entre programmes d'un même poste",
    "Linux networking": "Linux : réseau",
    "Input & Events": "Clavier, souris, événements",
    "Windows input & message loop": "Windows : boucle de messages",
    "Linux input & evdev": "Linux : evdev",
    # Qt
    "Meta-Object & Core": "QObject et types de base",
    "QObject, macros & properties": "QObject, macros, propriétés",
    "Qt value types & utilities": "Types et outils de Qt",
    "Signals, Slots & Events": "Signaux, slots, événements",
    "Typed connections": "Relier un signal",
    "Events & filters": "Événements, filtres",
    "Timers, Delays & Scheduling": "Minuteries et attentes",
    "QTimer essentials": "QTimer",
    "Elapsed time & deadlines": "Temps écoulé, échéances",
    "Low-level & blocking caveats": "Bas niveau, attentes bloquantes",
    "Widgets & Windows": "Widgets et fenêtres",
    "Application bootstrap": "Démarrer l'application",
    "Common widgets": "Widgets courants",
    "Windows, docks & layouts": "Fenêtres, volets, mise en page",
    "Actions, menus & shortcuts": "Actions, menus, raccourcis",
    "Dialogs": "Boîtes de dialogue",
    "Notifications & transient feedback": "Notifications",
    "Models, Views & Delegates": "Modèles et vues",
    "Ready-to-use models & views": "Modèles tout prêts",
    "Custom models": "Écrire un modèle",
    "Files, Settings & Processes": "Fichiers, réglages, processus",
    "QFile & streams": "QFile et flux",
    "JSON": "JSON",
    "Settings & paths": "Réglages et chemins",
    "Processes & dialogs": "Processus, boîtes",
    "Networking, Web & IPC": "Réseau",
    "TCP": "TCP", "HTTP & REST": "HTTP",
    "Threads, Concurrency & Async": "Fils et asynchrone",
    "Worker objects & QThread": "QThread et objets de travail",
    "Painting, Graphics & Imaging": "Dessin et images",
    "QPainter & custom widgets": "QPainter",
    "Application Utilities, Plugins & Build": "Greffons, compilation, livraison",
    "Dynamic libraries with QLibrary": "Bibliothèques avec QLibrary",
    "Qt plugins with QPluginLoader": "Greffons avec QPluginLoader",
    "CMake project skeletons": "Squelettes CMake",
    "Runtime DLL deployment": "DLL à livrer",
    "Build commands & Qt discovery": "Commandes, trouver Qt",
    "Qt QML C++ Integration": "QML et C++",
    "Qt QML Timers & Scheduling": "Minuteries en QML",
}

KINDS = {"typedef": "type", "enum_class": "enum"}


def arguments(text):
    """Les arguments d'un appel, à ses virgules de premier niveau."""
    out, nest, cur, quote, k = [], 0, "", "", 0
    while k < len(text):
        c = text[k]
        if quote:
            cur += c
            if c == "\\":
                k += 1
                cur += text[k:k + 1]
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
            cur += c
        elif c == "," and not nest:
            out.append(cur.strip())
            cur = ""
        else:
            generic = re.match(r"<[\w:\s,<>*&]*>", text[k:]) if c == "<" and re.search(r"\w$", cur) else None
            if generic:
                cur += generic.group(0)
                k += len(generic.group(0)) - 1
            else:
                nest += c in "([{"
                nest -= c in ")]}"
                cur += c
        k += 1
    return out + [cur.strip()] if cur.strip() or out else out


def last_call(text):
    """Où sont les arguments du dernier appel d'un texte : (début, fin), ou None."""
    end = re.search(r"\)\s*;?\s*$", text)
    nest = 0
    for k in range(end.start() if end else -1, -1, -1):
        nest += (text[k] == ")") - (text[k] == "(")
        if not nest:
            return k + 1, end.start()
    return None


def template(f):
    """Ce qu'insère une fiche, chaque paramètre à sa place : {{nom}}. Le pack C l'écrit déjà ; le pack C++ écrit un exemple."""
    text, params = f["insertText"], f.get("parameters") or []
    if "{{" in text or not params:
        return text
    where = last_call(text)
    args = arguments(text[where[0]:where[1]]) if where else []
    if len(args) == len(params) and all(a in (p["name"], p["defaultValue"]) or p["name"] in a for a, p in zip(args, params)):
        return text[:where[0]] + ", ".join("{{%s}}" % p["name"] for p in params) + text[where[1]:]
    # Pas un appel tout simple : chaque nom, ou sa valeur d'office, là où il est écrit.
    said = {}
    for p in params:
        said[p["name"]] = p["name"]
        if len(p["defaultValue"]) > 2 and not p["defaultValue"].isdigit():
            said.setdefault(p["defaultValue"], p["name"])
    words = "|".join(re.escape(w) for w in sorted(said, key=len, reverse=True))
    return re.sub(r"(?<![\w:.])(?<!->)(" + words + r")(?:\.\.\.)?(?!\w|::|[({])", lambda m: "{{%s}}" % said[m.group(1)], text)


# Une chaîne, d'un guillemet à l'autre ; ce qui peut tenir un guillemet sans en ouvrir une se saute avec : un commentaire, un
# caractère, une chaîne brute.
LITERAL = re.compile(r"""//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|R"\(.*?\)"|"(?:\\.|[^"\\])*\"""", re.S)
ESCAPE = re.compile(r"""\\(?:["'\\abfnrtv?0-7eE]|x[0-9a-fA-F]|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8})""")


def literals(text):
    r"""Les chaînes d'un code, comme le compilateur les veut. Un chemin de Windows écrit d'un trait, "\\.\COM3" : ses « \ » se
    doublent, sans quoi la chaîne n'est pas ce chemin. Un vrai retour à la ligne, une vraie tabulation (printf("%s⏎")) : « \n »."""
    def right(m):
        said = m.group(0)
        if said[0] != '"':
            return said
        if "\\" in ESCAPE.sub("", said):
            said = said.replace("\\", "\\\\")
        return said.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
    return LITERAL.sub(right, text)


def headers(text):
    """« <stddef.h>, <stdint.h> » → « stddef.h, stdint.h » ; ce qui n'est pas un en-tête (« language keyword ») s'en va."""
    names = [n.strip().strip('<>"') for n in (text or "").split(",")]
    return ", ".join(n for n in names if re.fullmatch(r"[\w./+-]+", n) and n not in ("CMakeLists.txt", "shell"))


class Bank:
    def __init__(self, name):
        self.name = name
        self.libraries = []
        self.choices = []     # les listes de valeurs, chacune une fois
        self.count = 0

    def choice(self, options):
        rows = []
        for o in options:
            o = o if isinstance(o, dict) else {"value": o}
            what = o.get("description") or ""
            label = o.get("label") or o["value"]
            rows.append([literals(o["value"]), (label + " : " + what if label != o["value"] and what else what or (label if label != o["value"] else "")).strip()])
        if rows not in self.choices:
            self.choices.append(rows)
        return self.choices.index(rows)

    def param(self, p):
        more = {}
        if p.get("options"):
            more["options"] = self.choice(p["options"])
        for key, to in (("presets", "presets"), ("insertValueMap", "map")):
            if p.get(key):
                more[to] = {k: literals(v) for k, v in p[key].items()} if key == "insertValueMap" else [literals(v) for v in p[key]]
        if p.get("enabledWhen"):
            more["when"] = [p["enabledWhen"]["parameter"], p["enabledWhen"]["equals"]]
        path = {"pathFile": "file", "pathFolder": "folder"}.get(p.get("editorType"))
        if path:
            more["path"] = path
        row = [p["name"], p["type"], p["description"], literals(p["defaultValue"])]
        return row + [more] if more else row

    def entry(self, f):
        self.count += 1
        kind = KINDS.get(f["symbolKind"], f["symbolKind"])
        insert, what = literals(template(f)), f["description"].strip()
        out = {"name": f["name"], "kind": kind}
        if kind in ("function", "method", "macro", "operator") and f["returnType"] not in (kind, "", "keyword", "operator", "macro"):
            out["returns"] = f["returnType"]
        if f.get("returnDescription"):
            out["returnsWhat"] = f["returnDescription"]
        if f["signature"].strip() not in (f["insertText"].strip(), f["name"]):
            out["sig"] = f["signature"].strip()
        if insert != f["name"]:
            out["insert"] = insert
        if headers(f.get("header")):
            out["header"] = headers(f["header"])
        if what:
            out["what"] = what
        more = (f.get("longDescription") or "").strip()
        more = more[len(what):].strip() if more.startswith(what) else more
        # « Example workflow — fopen / fgets : », « Examples previously provided as snippets : » : le code qui suit se voit bien.
        more = re.sub(r"(Examples? previously provided as snippets?|Workflow examples retained from the previous pack):\s*", "", more)
        # Celui-là n'a pas ses ``` : son code va jusqu'à l'exemple suivant, ou jusqu'au bout de la description.
        more = re.sub(r"Workflow example preserved from the former snippet:\s*(.+?)(?=\n\n[^\n]+:\n```|\Z)", lambda m: "```\n" + m[1].strip() + "\n```", more, flags=re.S)
        more = "\n\n".join([more, *(f.get("notes") or []), *(f.get("warnings") or [])]).strip()
        if more:
            out["more"] = "```".join(literals(part) if k % 2 else part for k, part in enumerate(more.split("```")))
        if f.get("parameters"):
            out["params"] = [self.param(p) for p in f["parameters"]]
            # Un tableau s'écrit après le nom : « uint8_t[256] » et « tampon » donnent « uint8_t tampon[256] ».
            for a, b in zip(out["params"], out["params"][1:]):
                array = re.fullmatch(r"([\w ]+)(\[\w+\])", a[3])
                if array and "{{%s}} {{%s}}" % (a[0], b[0]) in insert:
                    a[3], b[3] = array[1], b[3] + array[2]
        if f.get("methods"):
            out["methods"] = [[m.get("signature") or m["name"], m.get("description") or ""] for m in f["methods"]]
        if f.get("enumValues"):
            out["values"] = [[v["name"], v.get("description") or ""] for v in f["enumValues"]]
        return out


missing = set()


def french(name):
    if name not in NOMS:
        missing.add(name)
    return NOMS.get(name, name)


def group(bank, g):
    out = {"name": french(g["name"])}
    if g.get("groups"):
        out["groups"] = [group(bank, s) for s in g["groups"]]
    if g.get("functions"):
        out["entries"] = [bank.entry(f) for f in g["functions"]]
    return out


def written(bank):
    """Le fichier : une ligne par groupe et par fiche."""
    flat = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))

    def lines(g):
        out = ['{"name":' + flat(g["name"])]
        if g.get("groups"):
            out[-1] += ',"groups":['
            for k, s in enumerate(g["groups"]):
                part = lines(s)
                out += part[:-1] + [part[-1] + ("," if k + 1 < len(g["groups"]) else "")]
            out.append("]")
        if g.get("entries"):
            out[-1] += ',"entries":['
            out += [flat(e) + ("," if k + 1 < len(g["entries"]) else "") for k, e in enumerate(g["entries"])]
            out.append("]")
        out[-1] += "}"
        return out

    body = []
    for k, library in enumerate(bank.libraries):
        part = lines(library)
        body += part[:-1] + [part[-1] + ("," if k + 1 < len(bank.libraries) else "")]
    choices = [flat(c) + ("," if k + 1 < len(bank.choices) else "") for k, c in enumerate(bank.choices)]
    return "\n".join(['{"choices":[', *choices, '],"libraries":[', *body, "]}"]) + "\n"


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    source = sys.argv[1]
    target = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bib")
    banks = {}
    for file, wanted in PACKS.items():
        with open(os.path.join(source, file), encoding="utf-8") as f:
            pack = json.load(f)
        for environment, name, to in wanted:
            bank = banks.setdefault(to, Bank(to))
            library = next(lib for e in pack["environments"] if e["name"] == environment for lib in e["libraries"] if lib["name"] == name)
            groups = [group(bank, c) for c in library["categories"]]
            bank.libraries.append({"name": french(name), "groups": groups})
    os.makedirs(target, exist_ok=True)
    for to, bank in banks.items():
        text = written(bank)
        json.loads(text)
        with open(os.path.join(target, to + ".json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"{to}.json : {bank.count} fiches, {len(bank.choices)} listes de valeurs, {len(text.encode()) // 1000} Ko")
    if missing:
        print("sans nom français (NOMS) : " + ", ".join(sorted(missing)))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())

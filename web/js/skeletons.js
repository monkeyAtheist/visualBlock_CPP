// skeletons.js — ce qu'un fichier neuf contient : les modèles de la boîte « Nouveau fichier ». Pur, sans DOM : essayé sous
// Node (tests/code.test.mjs).
//
// Un modèle peut écrire deux fichiers, un en-tête et sa source, du même nom. L'en-tête d'une source en C se lit aussi depuis
// du C++. Ses noms sont en anglais, comme tout ce que l'outil écrit en code ; ce que le programme affiche est en français.

export const extensionOf = (path) => /\.([A-Za-z0-9]+)$/.exec(path)?.[1].toLowerCase() || '';
export const stemOf = (path) => path.replace(/^.*\//, '').replace(/\.[A-Za-z0-9]+$/, '');
export const lastPart = (path) => path.slice(path.lastIndexOf('/') + 1);
export const folderOf = (path) => (path.includes('/') ? path.slice(0, path.lastIndexOf('/')) : '');
export const isHeaderName = (path) => /\.(h|hh|hpp|hxx|inl|ipp|tpp|inc)$/i.test(path);
export const isSourceName = (path) => /\.(c|cc|cpp|cxx)$/i.test(path);

// L'autre moitié d'un module, parmi les fichiers names du projet : la source d'un en-tête, l'en-tête d'une source. Du même
// nom, à l'extension près ; de plusieurs, la plus proche dans les dossiers. « » : il n'y en a pas.
export function otherHalf(path, names) {
  const wanted = isSourceName(path) ? isHeaderName : isHeaderName(path) ? isSourceName : () => false;
  const stem = stemOf(path).toLowerCase();
  const steps = folderOf(path).split('/');
  const far = (name) => {
    const other = folderOf(name).split('/');
    let shared = 0;
    while (shared < steps.length && shared < other.length && steps[shared] === other[shared]) shared++;
    return steps.length + other.length - 2 * shared + (/\.(inl|ipp|tpp|inc)$/i.test(name) ? 0.5 : 0);
  };
  return names.filter((name) => wanted(name) && stemOf(name).toLowerCase() === stem)
    .map((name) => ({ name, far: far(name) })).sort((a, b) => a.far - b.far || (a.name < b.name ? -1 : 1))[0]?.name || '';
}

// Un nom de fichier changé en identificateur : « ma-sonde.cpp » donne « ma_sonde » ; en nom de classe, « MaSonde ».
export const identOf = (text) => text.replace(/[^A-Za-z0-9_]+/g, '_').replace(/^(\d)/, '_$1') || 'module';
export const classOf = (text) => (/^[A-Z][A-Za-z0-9]*$/.test(text) ? text
  : identOf(text).split('_').filter(Boolean).map((w) => w[0].toUpperCase() + w.slice(1)).join('') || 'Module');

const inC = (body) => `#pragma once\n\n#ifdef __cplusplus\nextern "C" {\n#endif\n\n${body}\n#ifdef __cplusplus\n}\n#endif\n`;

export function mainText(c) {
  return c ? '#include <stdio.h>\n\nint main(int argc, char *argv[])\n{\n    for (int i = 1; i < argc; ++i)\n        printf("%s\\n", argv[i]);\n    return 0;\n}\n'
    : '#include <iostream>\n\nint main(int argc, char* argv[])\n{\n    for (int i = 1; i < argc; ++i)\n        std::cout << argv[i] << \'\\n\';\n    return 0;\n}\n';
}

export function dllMain(c) {
  const none = c ? 'NULL' : 'nullptr';
  return `#include <windows.h>\n\nBOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved)\n{\n    switch (reason) {\n    case DLL_PROCESS_ATTACH:\n`
    + `        DisableThreadLibraryCalls(instance);\n        break;\n    case DLL_PROCESS_DETACH:\n        if (reserved == ${none}) {\n            // FreeLibrary : libérer ici ce que la DLL retient.\n`
    + '        }\n        break;\n    }\n    return TRUE;\n}\n';
}

export function winMain(c) {
  const none = c ? 'NULL' : 'nullptr';
  return `#include <windows.h>\n\nint WINAPI WinMain(HINSTANCE instance, HINSTANCE previous, LPSTR commandLine, int show)\n{\n    (void)instance;\n    (void)previous;\n    (void)show;\n`
    + `    MessageBoxA(${none}, commandLine[0] ? commandLine : "Bonjour !", "Programme", MB_OK);\n    return 0;\n}\n`;
}

// Les modèles : [id, nom, ce qu'il écrit (en clair), files(path, c) → [{ name, text }]]. path a son extension ; c : du C.
const both = (path, header, source) => {
  const c = extensionOf(path) === 'c';
  const base = path.replace(/\.[A-Za-z0-9]+$/, '');
  const ext = isSourceName(path) ? extensionOf(path) : 'cpp';
  const head = isHeaderName(path) ? extensionOf(path) : 'h';
  const stem = stemOf(path);
  return [{ name: `${base}.${head}`, text: header(stem, c) }, { name: `${base}.${ext}`, text: `#include "${stem}.${head}"\n\n${source(stem, c)}` }];
};

export const SKELETONS = [
  { id: '', label: 'Vide', files: (path) => [{ name: path }] },
  {
    id: 'module', label: 'En-tête et source',
    files: (path) => both(path,
      (stem, c) => (c ? inC(`int ${identOf(stem)}_example(int value);\n`) : `#pragma once\n\nint ${identOf(stem)}_example(int value);\n`),
      (stem) => `int ${identOf(stem)}_example(int value)\n{\n    return value;\n}\n`),
  },
  {
    id: 'class', label: 'Classe (en-tête et source)', cpp: true,
    files: (path) => both(path,
      (stem) => {
        const name = classOf(stem);
        return `#pragma once\n\nclass ${name} {\npublic:\n    ${name}();\n    ~${name}();\n\n    int value() const;\n    void setValue(int value);\n\nprivate:\n    int value_ = 0;\n};\n`;
      },
      (stem) => {
        const name = classOf(stem);
        return `${name}::${name}() = default;\n\n${name}::~${name}() = default;\n\nint ${name}::value() const\n{\n    return value_;\n}\n\nvoid ${name}::setValue(int value)\n{\n    value_ = value;\n}\n`;
      }),
  },
  { id: 'main', label: 'Programme (main)', files: (path) => [{ name: path, text: mainText(extensionOf(path) === 'c') }] },
  { id: 'winmain', label: 'Programme Windows (WinMain)', files: (path) => [{ name: path, text: winMain(extensionOf(path) === 'c') }] },
  { id: 'dllmain', label: 'DLL Windows (DllMain)', files: (path) => [{ name: path, text: dllMain(extensionOf(path) === 'c') }] },
];

// Les fichiers qu'écrit un modèle : [{ name, text }] ; text absent : à l'outil de le remplir.
export const skeletonFiles = (id, path) => (SKELETONS.find((k) => k.id === id) || SKELETONS[0]).files(path);

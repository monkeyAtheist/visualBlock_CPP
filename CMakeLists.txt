# Filaire — programmation visuelle par flot de données, génération de code C++.
#
#   cmake -S . -B out -DCMAKE_BUILD_TYPE=Release
#   cmake --build out
#
# Aucune dépendance : C++17 et la bibliothèque standard (plus Winsock et les bibliothèques du système
# sous Windows).
cmake_minimum_required(VERSION 3.10)
project(filaire VERSION 0.62.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release)
endif()

# Les sources sont compilées une fois ; sous Windows, elles donnent deux exécutables : filaire,
# l'application fenêtrée (l'éditeur dans sa fenêtre, sans console), et filaire-console.
add_library(filaire_objets OBJECT
  src/analysis.cpp
  src/app.cpp
  src/blocks.cpp
  src/cdecl.cpp
  src/codefiles.cpp
  src/codeui.cpp
  src/codegen.cpp
  src/compile.cpp
  src/debugrun.cpp
  src/dll.cpp
  src/embedded_assets.cpp
  src/formats.cpp
  src/frame_transport.cpp
  src/macros.cpp
  src/http.cpp
  src/instrument_console.cpp
  src/instrument_transport.cpp
  src/instruments.cpp
  src/json.cpp
  src/launch.cpp
  src/library.cpp
  src/link_transport.cpp
  src/main.cpp
  src/model.cpp
  src/options.cpp
  src/ihmrules.cpp
  src/ownelements.cpp
  src/process.cpp
  src/resources.cpp
  src/server.cpp
  src/snippets.cpp
  src/textproject.cpp
  src/tiers.cpp
  src/toolchain.cpp
  src/util.cpp
  src/view.cpp
  src/workspace.cpp
)

if(MSVC)
  # /utf-8 : les sources contiennent des messages accentués.
  target_compile_options(filaire_objets PRIVATE /utf-8 /W3)
  target_compile_definitions(filaire_objets PRIVATE _CRT_SECURE_NO_WARNINGS)
else()
  target_compile_options(filaire_objets PRIVATE -Wall -Wextra)
endif()

find_package(Threads REQUIRED)

set(FILAIRE_CIBLES filaire)
add_executable(filaire $<TARGET_OBJECTS:filaire_objets>)
if(WIN32)
  set_target_properties(filaire PROPERTIES WIN32_EXECUTABLE ON)
  if(MSVC)
    # main() reste le point d'entrée de l'application fenêtrée.
    target_link_options(filaire PRIVATE /ENTRY:mainCRTStartup)
  endif()
  add_executable(filaire-console $<TARGET_OBJECTS:filaire_objets>)
  list(APPEND FILAIRE_CIBLES filaire-console)
endif()

foreach(cible ${FILAIRE_CIBLES})
  # dlopen : VISA, chargé à la demande par la console des instruments (0.30).
  target_link_libraries(${cible} PRIVATE Threads::Threads ${CMAKE_DL_LIBS})
  if(WIN32)
    target_link_libraries(${cible} PRIVATE ws2_32 shell32 user32 advapi32)
    if(MINGW)
      # Exécutable autonome, sans les DLL de MinGW.
      target_link_options(${cible} PRIVATE -static)
    endif()
  endif()
endforeach()

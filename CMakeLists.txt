# Filaire — programmation visuelle par flot de données, génération de code C++.
#
#   cmake -S . -B out -DCMAKE_BUILD_TYPE=Release
#   cmake --build out
#
# Aucune dépendance : C++17 et la bibliothèque standard (plus Winsock sous Windows).
cmake_minimum_required(VERSION 3.10)
project(filaire VERSION 0.9.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_executable(filaire
  src/analysis.cpp
  src/blocks.cpp
  src/codegen.cpp
  src/embedded_assets.cpp
  src/http.cpp
  src/json.cpp
  src/main.cpp
  src/model.cpp
  src/process.cpp
  src/resources.cpp
  src/server.cpp
  src/toolchain.cpp
  src/util.cpp
  src/workspace.cpp
)

if(MSVC)
  # /utf-8 : les sources contiennent des messages accentués.
  target_compile_options(filaire PRIVATE /utf-8 /W3)
  target_compile_definitions(filaire PRIVATE _CRT_SECURE_NO_WARNINGS)
else()
  target_compile_options(filaire PRIVATE -Wall -Wextra)
endif()

find_package(Threads REQUIRED)
target_link_libraries(filaire PRIVATE Threads::Threads)

if(WIN32)
  target_link_libraries(filaire PRIVATE ws2_32 shell32)
  if(MINGW)
    # Exécutable autonome, sans les DLL de MinGW.
    target_link_options(filaire PRIVATE -static)
  endif()
endif()

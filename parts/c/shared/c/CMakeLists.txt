# Builds every C part. A new folder here is found by itself.
cmake_minimum_required(VERSION 3.25)
project(c_parts LANGUAGES C)

set(CMAKE_C_STANDARD 17)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

if(MSVC)
  add_compile_options(/W4)
else()
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

enable_testing()

# The common part comes first, so that the others can use it.
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/common/CMakeLists.txt")
  add_subdirectory(common)
endif()
file(GLOB parts CONFIGURE_DEPENDS "*/CMakeLists.txt")
foreach(part IN LISTS parts)
  cmake_path(GET part PARENT_PATH folder)
  cmake_path(GET folder FILENAME name)
  if(NOT name STREQUAL "common")
    add_subdirectory(${name})
  endif()
endforeach()

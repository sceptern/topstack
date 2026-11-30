# A small project for check.sh: five files, with functions that call into each other.
cmake_minimum_required(VERSION 3.20)
project(scopes_project CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(TOPSTACK_INCLUDE "${CMAKE_CURRENT_SOURCE_DIR}/../../../../include" CACHE PATH "topstack's include directory")

# Stands in for a prebuilt library: it's left out of compile_commands.json, so the
# tool doesn't see not_in_project()'s body.
add_library(ext STATIC src/external.cpp)
set_target_properties(ext PROPERTIES EXPORT_COMPILE_COMMANDS OFF)
target_include_directories(ext PRIVATE ${TOPSTACK_INCLUDE})

add_executable(app src/main.cpp src/tree.cpp src/use.cpp src/parse.cpp)
target_include_directories(app PRIVATE ${TOPSTACK_INCLUDE})
target_link_libraries(app ext)

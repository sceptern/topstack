# Certified build: every file that uses TopStack must pass certify.py
# (the launcher has one mode); files without TopStack compile normally.
cmake_minimum_required(VERSION 3.16)
project(topstack_certified CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(TOPSTACK_INCLUDE "" CACHE PATH "TopStack include directory")
include_directories(${TOPSTACK_INCLUDE})
add_executable(app main.cpp kernels.cpp inventory.cpp objects.cpp shapes.cpp mixed.cpp links.cpp types.cpp recursion.cpp numeric.cpp functions.cpp containers.cpp modern.cpp)
# Plain + - * in certified code means wrapping arithmetic, as in Goose release builds.
target_compile_options(app PRIVATE -fwrapv)
# Recursion (V12): native stack exhaustion must hit the guard page, never step over it.
set_source_files_properties(recursion.cpp PROPERTIES COMPILE_OPTIONS -fstack-clash-protection)
# Floating point (V13): every float operation rounds on its own (no fused multiply-add);
# V24: -frounding-math stops GCC rewriting 0.0 - x as -x (a different sign of zero).
set_source_files_properties(numeric.cpp PROPERTIES COMPILE_OPTIONS "-ffp-contract=off;-frounding-math")
# Functions (V14): functions calling each other and a recursive method, so also the guard page.
set_source_files_properties(functions.cpp PROPERTIES COMPILE_OPTIONS -fstack-clash-protection)
# V21: recursion again (a function calling itself inside an expression, two methods calling each other).
set_source_files_properties(modern.cpp PROPERTIES COMPILE_OPTIONS -fstack-clash-protection)
add_executable(bad bad.cpp)
set_target_properties(bad PROPERTIES EXCLUDE_FROM_ALL ON)

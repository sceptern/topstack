# topstack-scopes: finds where topstack::Scope can go, and with --fix writes it.
#
#   cmake -S tools/topstack-scopes -B tools/topstack-scopes/build
#   cmake --build tools/topstack-scopes/build
#   tools/topstack-scopes/tests/check.sh
#
# Needs Clang's development files (Ubuntu: llvm-18-dev libclang-18-dev). Another
# version: -DClang_DIR=/usr/lib/llvm-NN/lib/cmake/clang
cmake_minimum_required(VERSION 3.20)
project(topstack-scopes CXX)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)   # for clangd, in place of compile_flags.txt

find_package(Clang REQUIRED CONFIG HINTS /usr/lib/llvm-18/lib/cmake/clang)
message(STATUS "topstack-scopes: Clang ${LLVM_PACKAGE_VERSION} from ${Clang_DIR}")

add_executable(topstack-scopes topstack_scopes.cpp)
target_compile_features(topstack-scopes PRIVATE cxx_std_17)
target_include_directories(topstack-scopes SYSTEM PRIVATE ${LLVM_INCLUDE_DIRS} ${CLANG_INCLUDE_DIRS})
separate_arguments(defs NATIVE_COMMAND "${LLVM_DEFINITIONS}")
target_compile_definitions(topstack-scopes PRIVATE ${defs})
if(NOT LLVM_ENABLE_RTTI)
    target_compile_options(topstack-scopes PRIVATE -fno-rtti)
endif()
target_compile_options(topstack-scopes PRIVATE -Wall)
# The shared libraries when the install has them (Debian/Ubuntu do), else the parts.
if(TARGET clang-cpp AND TARGET LLVM)
    target_link_libraries(topstack-scopes PRIVATE clang-cpp LLVM)
else()
    target_link_libraries(topstack-scopes PRIVATE clangTooling clangFrontend clangAST clangIndex clangBasic LLVMSupport)
endif()

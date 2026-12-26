cmake_minimum_required(VERSION 3.21)
project(topstack VERSION 0.2.0 LANGUAGES CXX)

# Header-only: other projects use it with
#   add_subdirectory(path/to/topstack)
#   target_link_libraries(my_app PRIVATE topstack::topstack)
add_library(topstack INTERFACE)
add_library(topstack::topstack ALIAS topstack)
target_include_directories(topstack INTERFACE
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>)
target_compile_features(topstack INTERFACE cxx_std_20)

# Prefaulting (Linux, needs liburing): a kernel worker populates new stack memory
# ahead of use. See "Prefaulting" in the README.
option(TOPSTACK_PREFAULT "Prefault stack memory ahead of use through io_uring (Linux)" OFF)
if(TOPSTACK_PREFAULT)
    find_library(TOPSTACK_URING_LIB uring REQUIRED)
    target_compile_definitions(topstack INTERFACE TOPSTACK_PREFAULT)
    target_link_libraries(topstack INTERFACE ${TOPSTACK_URING_LIB})
endif()

# The tests are built only when topstack is the top-level project (or when asked).
option(TOPSTACK_BUILD_TESTS "Build topstack's tests" ${PROJECT_IS_TOP_LEVEL})
if(TOPSTACK_BUILD_TESTS)
    enable_testing()
    find_package(Threads REQUIRED)
    # These check that rule violations stop the program by running them in a fork()ed
    # child, which Windows doesn't have.
    set(posix_tests stack_test grow_buf_test stack_set_test ref_test ref16_test link8_test records_test fail_test slot_pool_test hash_map_test slot_array_test heap_pool_test heap_reuse_test str_test parallel_test frames_test queue_test)
    set(tests pmr_test prefault_test color_test inspect_test scratch_test safe_ptr_test plain_only global_buf)
    if(NOT WIN32)
        list(PREPEND tests ${posix_tests})
    endif()
    foreach(t ${tests})
        add_executable(${t} tests/${t}.cpp)
        target_link_libraries(${t} PRIVATE topstack Threads::Threads)
        if(NOT MSVC)
            target_compile_options(${t} PRIVATE -Wall -Wextra)
        endif()
        add_test(NAME ${t} COMMAND ${t})
    endforeach()
endif()

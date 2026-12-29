#!/bin/sh
# Fetches and builds the latest versions of the libraries the comparisons measure against,
# then writes bin/latest_libs.env, which ./report.sh --libs latest reads:
#   mimalloc 3.7.3, jemalloc 5.4.0, tcmalloc (gperftools 2.19.3)   for compare_malloc.sh
#   mimalloc 3.7.3 heaps, Boost 1.93.0 (header-only)              for compare_arenas.sh
#   protobuf v34.2 with abseil                                    for compare_protobuf.sh
# Everything goes into $LATEST_LIBS_DIR (default ~/src/topstack-latest-libs); a library already built
# there is reused, so only the first run is slow (protobuf takes the longest).
# Needs git, cmake, autoconf, make, curl, xz and pkg-config. Run from the bench folder.
set -e
MI_V=3.7.3; JE_V=5.4.0; GP_V=2.19.3; PB_V=34.2; BOOST_V=1.93.0
N=${LATEST_LIBS_DIR:-$HOME/src/topstack-latest-libs}
J=${JOBS:-$(nproc)}
mkdir -p "$N" bin
log() { echo "latest_libs.sh: $*" >&2; }

if [ ! -f "$N/mimalloc/build/libmimalloc.so" ]; then
    log "building mimalloc $MI_V"
    rm -rf "$N/mimalloc"
    git -c advice.detachedHead=false clone -q --depth 1 --branch v$MI_V https://github.com/microsoft/mimalloc.git "$N/mimalloc"
    cmake -S "$N/mimalloc" -B "$N/mimalloc/build" -DCMAKE_BUILD_TYPE=Release -DMI_BUILD_TESTS=OFF > "$N/mimalloc.log" 2>&1
    cmake --build "$N/mimalloc/build" -j "$J" >> "$N/mimalloc.log" 2>&1
fi

if [ ! -f "$N/jemalloc/lib/libjemalloc.so.2" ]; then
    log "building jemalloc $JE_V"
    rm -rf "$N/jemalloc"
    git -c advice.detachedHead=false clone -q --depth 1 --branch $JE_V https://github.com/jemalloc/jemalloc.git "$N/jemalloc"
    (cd "$N/jemalloc" && ./autogen.sh && make -j "$J" build_lib_shared) > "$N/jemalloc.log" 2>&1
fi

if [ ! -f "$N/gperftools/build/libtcmalloc_minimal.so" ]; then
    log "building tcmalloc (gperftools $GP_V)"
    rm -rf "$N/gperftools"
    git -c advice.detachedHead=false clone -q --depth 1 --branch gperftools-$GP_V https://github.com/gperftools/gperftools.git "$N/gperftools"
    cmake -S "$N/gperftools" -B "$N/gperftools/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF > "$N/gperftools.log" 2>&1
    cmake --build "$N/gperftools/build" -j "$J" --target tcmalloc_minimal >> "$N/gperftools.log" 2>&1
fi

if [ ! -f "$N/boost-$BOOST_V/boost/version.hpp" ]; then
    log "fetching Boost $BOOST_V"
    curl -fsSL -o "$N/boost.tar.xz" https://github.com/boostorg/boost/releases/download/boost-$BOOST_V/boost-$BOOST_V-b2-nodocs.tar.xz
    tar xf "$N/boost.tar.xz" -C "$N"
    rm -f "$N/boost.tar.xz"
fi

if [ ! -f "$N/pb-install/lib/pkgconfig/protobuf-lite.pc" ]; then
    log "building protobuf v$PB_V with abseil (the slow one)"
    rm -rf "$N/protobuf" "$N/pb-install"
    git -c advice.detachedHead=false clone -q --depth 1 --branch v$PB_V --recurse-submodules --shallow-submodules https://github.com/protocolbuffers/protobuf.git "$N/protobuf"
    cmake -S "$N/protobuf" -B "$N/protobuf/_build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$N/pb-install" \
        -Dprotobuf_BUILD_TESTS=OFF -Dprotobuf_BUILD_CONFORMANCE=OFF -Dprotobuf_BUILD_EXAMPLES=OFF \
        -Dprotobuf_BUILD_PROTOC_BINARIES=OFF -Dprotobuf_BUILD_LIBUPB=OFF -Dprotobuf_ABSL_PROVIDER=module \
        -DABSL_PROPAGATE_CXX_STD=ON -DCMAKE_CXX_STANDARD=17 -DCMAKE_POSITION_INDEPENDENT_CODE=ON > "$N/protobuf.log" 2>&1
    cmake --build "$N/protobuf/_build" -j "$J" >> "$N/protobuf.log" 2>&1
    cmake --install "$N/protobuf/_build" >> "$N/protobuf.log" 2>&1
fi

PB_FLAGS=$(PKG_CONFIG_PATH="$N/pb-install/lib/pkgconfig:$N/pb-install/lib64/pkgconfig" pkg-config --cflags --libs --static protobuf-lite)
cat > bin/latest_libs.env <<ENV
MI='$N/mimalloc/build/libmimalloc.so'
JE='$N/jemalloc/lib/libjemalloc.so.2'
TC='$N/gperftools/build/libtcmalloc_minimal.so'
MI_FLAGS='-I$N/mimalloc/include -L$N/mimalloc/build -Wl,-rpath,$N/mimalloc/build -lmimalloc'
BOOST_FLAGS='-I$N/boost-$BOOST_V'
PB_FLAGS='$PB_FLAGS'
LIBS_USED='mimalloc $MI_V, jemalloc $JE_V, tcmalloc (gperftools) $GP_V, Boost $BOOST_V, protobuf v$PB_V'
export MI JE TC MI_FLAGS BOOST_FLAGS PB_FLAGS LIBS_USED
ENV
log "ready: bin/latest_libs.env"

#!/bin/bash
# Mac Intel con minimo macOS 10.15 (Catalina).
# pikepdf (>=10.14) e cryptography (>=43) non pubblicano più wheel x86_64, e le librerie di Homebrew
# sono compilate per la versione del runner (macOS 15). Qui si compilano libjpeg, qpdf e OpenSSL
# per 10.15; pikepdf e cryptography si compilano poi da sorgente contro queste.
set -euxo pipefail

export MACOSX_DEPLOYMENT_TARGET=10.15
PREFIX="${VDP_DEPS:-$HOME/vdp-deps}"
SRC="$(mktemp -d)"
JOBS="$(sysctl -n hw.ncpu)"
# solo le nostre librerie: niente zlib o jpeg di Homebrew (compilate per macOS 15)
export PKG_CONFIG_LIBDIR="$PREFIX/lib/pkgconfig"

fetch() {  # url sha256: l'archivio si usa solo se l'hash coincide
  local file="$SRC/$(basename "$1")"
  curl -fsSL --retry 5 --retry-delay 10 -o "$file" "$1"
  echo "$2  $file" | shasum -a 256 -c -
  tar xzf "$file" -C "$SRC"
}

# libjpeg-turbo statica: entra in libqpdf, nessuna dylib in più nell'app
fetch https://github.com/libjpeg-turbo/libjpeg-turbo/releases/download/3.2.1/libjpeg-turbo-3.2.1.tar.gz \
  c27ad72a68da151177929aa969ae773a2da5ac2af9ce946079314fdac8cece7f
cmake -S "$SRC/libjpeg-turbo-3.2.1" -B "$SRC/jpeg-build" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_OSX_DEPLOYMENT_TARGET=10.15 \
  -DENABLE_SHARED=OFF -DENABLE_STATIC=ON -DWITH_TURBOJPEG=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON
cmake --build "$SRC/jpeg-build" -j "$JOBS"
cmake --install "$SRC/jpeg-build"

# qpdf con crittografia nativa, come le wheel ufficiali di pikepdf (zlib di sistema)
fetch https://github.com/qpdf/qpdf/releases/download/v12.4.2/qpdf-12.4.2.tar.gz \
  8a58af5b6141319287c1883bec8bd1bd545b7567b7fc5e6ce5d25a1c85f36397
cmake -S "$SRC/qpdf-12.4.2" -B "$SRC/qpdf-build" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_OSX_DEPLOYMENT_TARGET=10.15 \
  -DBUILD_STATIC_LIBS=OFF -DREQUIRE_CRYPTO_NATIVE=1 -DUSE_IMPLICIT_CRYPTO=OFF -DSTATIC_JPEG=ON
cmake --build "$SRC/qpdf-build" -j "$JOBS" --target libqpdf
cmake --install "$SRC/qpdf-build" --component lib
cmake --install "$SRC/qpdf-build" --component dev

# OpenSSL LTS statico, collegato dentro cryptography
fetch https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz \
  809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03
(cd "$SRC/openssl-3.5.10" \
  && ./Configure darwin64-x86_64-cc no-shared no-tests no-docs --prefix="$PREFIX/openssl" --libdir=lib \
       -mmacosx-version-min=10.15 \
  && make -j "$JOBS" && make install_sw)

if [ -n "${GITHUB_ENV:-}" ]; then
  {
    echo "MACOSX_DEPLOYMENT_TARGET=10.15"
    echo "QPDF_SOURCE_TREE=$PREFIX"
    echo "QPDF_BUILD_LIBDIR=$PREFIX/lib"
    echo "OPENSSL_DIR=$PREFIX/openssl"
    echo "OPENSSL_STATIC=1"
    echo "PIP_NO_BINARY=pikepdf,cryptography"
  } >> "$GITHUB_ENV"
fi

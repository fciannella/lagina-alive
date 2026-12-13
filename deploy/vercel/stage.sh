#!/usr/bin/env bash
set -euo pipefail

source_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
proxy_archive="${1:?Supply backend/deps/nvcf-proxy.tgz from the NVIDIA NVCF web app scaffold}"
if [[ ! -f "$proxy_archive" ]]; then
    printf 'NVIDIA proxy archive missing: %s\n' "$proxy_archive" >&2
    exit 1
fi

stage_dir="$(mktemp -d "${TMPDIR:-/tmp}/lagina-vercel.XXXXXXXX")"
mkdir -p "$stage_dir/api" "$stage_dir/vendor"
for file in .npmrc index.html local.mjs package.json package-lock.json player.css player.ts vercel.json; do
    cp -- "$source_dir/$file" "$stage_dir/"
done
cp -- "$source_dir/api/sign_in.mjs" "$stage_dir/api/"
cp -- "$source_dir/../linux/browser/lagina-voice.ts" "$source_dir/../linux/browser/lagina-microphone.js" "$stage_dir/"
cp -- "$proxy_archive" "$stage_dir/vendor/nvcf-proxy.tgz"
printf '%s\n' "$stage_dir"

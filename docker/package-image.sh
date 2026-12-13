#!/bin/bash
# Build the image, run all three checks, and save the image for offline use.
# Requires Docker access (root or the docker group): sudo bash package-image.sh
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
TAG=${TAG:-bolt-icp:course}

# The bundled archive is a complete Docker context. stage-context.sh can
# regenerate it from the original build tree.
if [ -f docker-context.tar.gz ]; then
  docker build --platform linux/amd64 -t "$TAG" - < docker-context.tar.gz
else
  docker build --platform linux/amd64 -t "$TAG" .
fi
mkdir -p verification
docker run --rm --network none "$TAG" structure | tee verification/structure.log
docker run --rm --network none "$TAG" quick     | tee verification/quick.log
docker run --rm --network none "$TAG" full      | tee verification/full.log
docker save "$TAG" | gzip -9 > docker-image.tar.gz
sha256sum docker-image.tar.gz > docker-image.sha256
cat docker-image.sha256

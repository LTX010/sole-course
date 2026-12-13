ARG UBUNTU_IMAGE=ubuntu:26.04
FROM ${UBUNTU_IMAGE}

# The build host may be offline, so the image installs nothing: the shared
# libraries the payload needs (libstdc++, libz, libzstd, liblzma) are shipped
# inside payload/lib and found through LD_LIBRARY_PATH. Only glibc comes from
# the base image.
WORKDIR /opt/bolt-icp
ENV LD_LIBRARY_PATH=/opt/bolt-icp/lib

COPY payload/ ./
COPY check.sh ./check.sh
COPY artifacts.sha256 ./artifacts.sha256
RUN sha256sum -c artifacts.sha256 && ./bin/llvm-bolt --version
ENTRYPOINT ["bash", "/opt/bolt-icp/check.sh"]
CMD ["quick"]

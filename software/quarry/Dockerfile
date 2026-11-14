FROM debian:stable-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc-m68k-linux-gnu binutils-m68k-linux-gnu make \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src

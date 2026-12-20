FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c AS cpu
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl python3 g++ make perl
COPY src /src
RUN bash /src/build.sh /build

FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 libstdc++6 tmux asciinema iverilog=11.0-1.1+b1 yosys=0.23-6 \
    berkeley-abc=1.01+20221019git70cb339+dfsg-4 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 -s /bin/bash solver && install -d -o solver -g solver /app
COPY --from=cpu /build/system /app/system
COPY app/lab.py app/logic.py app/workloads.py app/visible.json app/firmware.hex app/incumbent.sv app/proposal.sv /app/
RUN chown solver:solver /app
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

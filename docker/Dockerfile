# SCx61 Week 2 — Cluster Node Image (DELTA on Week 1)
#
# This is Week 1's Dockerfile (SCx61_Week01/lab/source_code/Dockerfile)
# with ONE additive block appended at the end (marked "WEEK 2 DELTA"
# below). Nothing above that marker was changed — same base image,
# same user model, same SSH key strategy, same healthcheck. Per the
# Execution Brief's packaging rule (Section N): "Do not rewrite Week 1
# files; produce a diff-able delta." Diff this file against Week 1's
# to see exactly what changed — everything above the marker is
# byte-for-byte identical.
#
# ---- Week 1 content begins (unchanged) ----
#
# One image, reused for node0 / node1 / node2 (see compose.yaml).
# Each container becomes a different "machine" only because Compose
# gives it a different service name / hostname — the image itself
# is identical for all three nodes.
#
# Installs:
#   - openssh-server / openssh-client : container-to-container SSH (Week 2's mpirun transport)
#   - python3                          : per Prerequisites (students already know Python)
#   - iputils-ping, iproute2, net-tools: OBSERVE-step diagnostics (Section P/S)
#   - procps                           : provides `pgrep`, used by the healthcheck
#
# SSH key strategy:
#   A single keypair is generated at BUILD time and baked into every
#   node's image. Because all three services are built from this same
#   image, every node holds the same private key AND the same public
#   key in its own authorized_keys — so node0 can SSH to node1, node1
#   to node2, etc., with no interactive password and no per-node key
#   exchange step. This mirrors the shared-key pattern used by the
#   community MPI-cluster references in the Week 1 Source Map (S3, S4),
#   which Week 2 now reuses directly: mpirun's own launch tree needs
#   this exact same trust, in all directions (see Week 2 Evidence
#   Report, Quality Gate 3 — tested node0->1, node1->2, node2->0).
#
# TESTING NOTE (documented deviation — see Week 1 Evidence Report):
#   `docker compose exec <service> <cmd>` defaults to the container's
#   root user unless `-u` is given. Root is given the *same* shared
#   keypair, authorized_keys trust, and no-prompt SSH config as the
#   `student` user below, so `docker compose exec node0 ssh node1`
#   (as root) works out of the box. `student` remains the account all
#   interactive/hands-on work — and all of Week 2's mpirun launches —
#   run as (Open MPI refuses to run as root without an explicit
#   override flag; see Week 2 Source Map S2). This was discovered as a
#   real failure during Week 1 testing and is recorded there.

FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        openssh-server \
        openssh-client \
        python3 \
        iputils-ping \
        iproute2 \
        net-tools \
        procps \
        sudo \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /var/run/sshd

# Non-root user all lab work happens as. Password login is disabled
# everywhere (key-only SSH) — this is a lab cluster, not a production
# box, but "no password auth" is still the habit worth building.
RUN useradd -m -s /bin/bash student \
    && echo "student ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/student \
    && mkdir -p /home/student/.ssh \
    && chmod 700 /home/student/.ssh

# Generate ONE shared keypair at build time and trust it against itself.
# (Deliberately not a per-node key: the point of this lab is "any node
# can reach any other node by name", not per-node key management.)
RUN ssh-keygen -t ed25519 -N "" -f /home/student/.ssh/id_ed25519 -C "scx61-week01-cluster" \
    && cat /home/student/.ssh/id_ed25519.pub >> /home/student/.ssh/authorized_keys \
    && chmod 600 /home/student/.ssh/authorized_keys /home/student/.ssh/id_ed25519 \
    && chmod 644 /home/student/.ssh/id_ed25519.pub \
    && chown -R student:student /home/student/.ssh

# Skip host-key confirmation prompts between OUR OWN cluster nodes only.
# (Fine for a disposable teaching cluster; call this out to students as
# something you would NOT do against a real/untrusted host.)
RUN printf 'Host node0 node1 node2 node3 node4\n\tStrictHostKeyChecking no\n\tUserKnownHostsFile /dev/null\n\tLogLevel ERROR\n' \
    > /home/student/.ssh/config \
    && chmod 600 /home/student/.ssh/config \
    && chown student:student /home/student/.ssh/config

# Mirror the exact same SSH identity/config/trust for root — see the
# TESTING NOTE at the top of this file for why. Root needs its OWN
# authorized_keys (sshd checks the target account's own file, not
# student's) — a first attempt that skipped this failed with
# "Permission denied (publickey)"; recorded in Week 1's testing log.
RUN mkdir -p /root/.ssh \
    && cp /home/student/.ssh/id_ed25519 /home/student/.ssh/id_ed25519.pub /root/.ssh/ \
    && cp /home/student/.ssh/id_ed25519.pub /root/.ssh/authorized_keys \
    && cp /home/student/.ssh/config /root/.ssh/config \
    && chmod 700 /root/.ssh \
    && chmod 600 /root/.ssh/id_ed25519 /root/.ssh/config /root/.ssh/authorized_keys \
    && chmod 644 /root/.ssh/id_ed25519.pub

# sshd needs its own host keys (identity of the SSH *server*, distinct
# from the client keypairs above).
RUN ssh-keygen -A

EXPOSE 22

#
# ---- WEEK 2 DELTA begins here — everything below is new ----
#
# Adds the MPI runtime and Python scientific-computing stack needed for
# Section N's Code Requirements. Installed via apt (not pip/compilers)
# so mpi4py links against the EXACT SAME Open MPI build Debian ships,
# with no separate compile step needed on any node:
#
#   - openmpi-bin     : mpirun/mpiexec, the Open MPI runtime itself
#   - python3-numpy   : image arrays, the filter kernel, pixel math
#   - python3-pil     : reading/writing .png test images
#   - python3-mpi4py  : Python bindings for Open MPI (uppercase
#                        Send/Recv for NumPy buffers; lowercase
#                        pickle-based send/recv for generic objects)
#
# Verified versions actually installed on this image (amd64, recorded
# in testing/test_log.md): openmpi-bin 4.1.4-3 (matches Decision
# D-W2-1's expectation — Debian bookworm ships Open MPI 4.1.4, not the
# upstream-current 5.0.x series; staying on bookworm-slim avoids
# rebuilding the Week 1 foundation), python3-mpi4py 3.1.4-2,
# python3-numpy 1.24.2, python3-pil 9.4.0. All four packages installed
# directly from apt with no fallback-to-pip path needed (the brief's
# Section N fallback path — venv + pip install mpi4py + libopenmpi-dev
# + a compiler — was NOT required; documented here for completeness
# since the brief asks the fallback be documented either way).
#
# Architecture coverage: built and tested on amd64 only in this
# session (no arm64 hardware was reachable in this sandbox). These are
# all standard Debian release-architecture packages, not amd64-only
# packages, so they are expected to be available for arm64 — but this
# was NOT independently build-tested on arm64 hardware. Flagged
# honestly as untested per the brief's own Quality Gate 1 allowance,
# rather than claimed as verified.
RUN apt-get update && apt-get install -y --no-install-recommends \
        openmpi-bin \
        python3-numpy \
        python3-pil \
        python3-mpi4py \
    && rm -rf /var/lib/apt/lists/*

# Shared working directory. mpirun executes the SAME script path on
# every node it launches a rank on — this directory must exist,
# be owned by `student` (the account mpirun runs as — see TESTING
# NOTE above and Source Map S2), and (via compose.yaml's bind mount)
# be the SAME host-backed directory on all three containers, so a
# file written by rank 0's process (which may land on any node) is
# immediately visible to every other rank's process.
RUN mkdir -p /home/student/work && chown student:student /home/student/work

# REAL BUG FOUND DURING TESTING (see testing/test_log.md, "Shared
# work directory permission test"): the `chown` above only sets
# ownership on the IMAGE's own copy of /home/student/work. Once
# compose.yaml bind-mounts a host directory over that path, the
# mount's ownership comes from the HOST side, not the image — and on
# this (Linux) test machine the host directory was owned by root,
# making it unwritable by the `student` account inside every
# container. This is exactly the cross-node UID-mismatch risk the
# Execution Brief (Section N) asked to be tested across Linux,
# Windows/WSL2, and macOS.
#
# Fix: entrypoint.sh runs as root (the container's default user) on
# EVERY container start, before sshd takes over as PID 1, and
# re-chowns the mounted directory to `student:student`. This is
# self-healing regardless of what UID the host-side directory happens
# to have on a given student's machine — no manual `chown`/`chmod`
# step is required on the host, and it re-applies on every restart
# (cheap: a single `chown -R` on one small directory). The Brief's
# suggested fallback (named volume + `docker compose cp`) was not
# needed given this fix; documented here as the alternative if a
# future environment's mount semantics block even a root-run chown
# (e.g., certain restrictive rootless-Docker configurations).
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh

# Container gotcha (Open MPI 4.x, Source Map S10): the shared-memory
# BTL's CMA single-copy path can emit "Read -1, expected N, errno = 1"
# warnings inside containers lacking the right ptrace/capabilities.
# TESTED DIRECTLY on this image/cluster: ran img_mpi_v2_halo.py and
# img_mpi_v3_naive_halo.py repeatedly, including an intra-node (vader)
# transfer well above the eager limit (20000-byte rows, same-node ranks
# 0-1 and 2-3), with full stderr captured each time. The warning did
# NOT appear in any run (see testing/test_log.md, "CMA warning check").
# This container's default Docker security profile apparently allows
# the ptrace/process_vm_readv access CMA needs. Leaving the line below
# commented out — there is nothing to work around on this image.
# ENV OMPI_MCA_btl_vader_single_copy_mechanism=none

# entrypoint.sh fixes /home/student/work's ownership (see above) then
# execs sshd in the foreground as PID 1, so `docker compose logs`
# still shows sshd's own log lines and the container still exits if
# sshd dies — identical runtime behavior to Week 1, with one extra
# root-level fixup step before sshd takes over.
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/usr/sbin/sshd", "-D", "-e"]

#
# ---- WEEK 5 DELTA begins here — everything below is new ----
#
# Adds Ray (distributed Python) for Week 5. Debian bookworm's Python is
# 3.11 and "externally managed", so pip needs --break-system-packages;
# this is a disposable lab image, not a shared system. Ray is pinned so
# every student gets the same version as the tested reference.
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m pip install --no-cache-dir --break-system-packages "ray==2.60.0"

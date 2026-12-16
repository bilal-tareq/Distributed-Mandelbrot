# The cluster: what it is and how it works

## In one paragraph

A *cluster* is several computers ("nodes") connected by a network that work on
one problem together. We don't have three physical machines, so we **simulate**
them with three Docker containers (`node0`, `node1`, `node2`) built from the same
image. Each container has its own hostname, its own processes and its own IP on a
private network, so from MPI's point of view they are three separate machines.
MPI (Open MPI) starts our Python script on all of them and lets the copies
exchange data (`bcast`, `Gatherv`, `send`/`recv`).

```mermaid
flowchart LR
    host["Your laptop (Docker Desktop)"]
    subgraph net["Docker bridge network: clusternet"]
        n0["node0 - rank 0 (+ rank 3)\nlaunches mpirun"]
        n1["node1 - rank 1 (+ rank 4)"]
        n2["node2 - rank 2 (+ rank 5)"]
    end
    repo[("Repo folder\nbind-mounted at /home/student/work")]
    host --> net
    n0 -- "SSH: start ranks" --> n1
    n0 -- "SSH: start ranks" --> n2
    n0 <-- "MPI messages (TCP)" --> n1
    n0 <-- "MPI messages (TCP)" --> n2
    repo --- n0
    repo --- n1
    repo --- n2
```

## The pieces, and the file that defines each

| Piece | Where | Why it is needed |
| --- | --- | --- |
| One image for all nodes | `docker/Dockerfile` | Debian bookworm + `openmpi-bin 4.1.4` + `python3-mpi4py 3.1.4` + `python3-numpy 1.24.2` + `python3-pil 9.4.0`, user `student`. Same software on every node. |
| Three nodes + network | `docker-compose.yml` | Starts `node0/1/2` with those hostnames on the `clusternet` bridge network. Containers resolve each other by name (`ping node1`). |
| Password-less SSH | `docker/Dockerfile` | `mpirun` on node0 uses SSH to start the Python processes on node1 and node2. One key pair is baked into the image and trusted by every node. |
| Shared code folder | `docker-compose.yml` (`./:/home/student/work`) | `mpirun` tells every node "run `python3 -m src...` in the current directory", so the code must exist at the **same path** on all nodes. The repo is mounted there. |
| Ownership fix | `docker/entrypoint.sh` | Makes the mounted folder writable by `student`, then starts `sshd`. |
| Which node gets which rank | `benchmarks/hosts` + `--map-by node` | `slots=2` per node -> up to 6 ranks. `--map-by node` deals ranks round-robin: rank0->node0, rank1->node1, rank2->node2, rank3->node0, ... |

`docker/Dockerfile` and `docker/entrypoint.sh` are copied verbatim from the course
lab (`lab/source_code/`). The last block of the Dockerfile installs Ray for a
later lab; we don't use it, but we kept the file unchanged so the image is
exactly the one the lab cluster was built from.

## What happens when you run `mpirun -n 6 ...`

1. You type the command in a shell **inside node0** (as user `student`).
2. `mpirun` reads `benchmarks/hosts`, decides rank placement, and SSHes into node1 and node2 to start helper daemons there.
3. Six copies of the same Python program start: 2 on each node. Each copy asks `MPI.COMM_WORLD` for its `rank` (0..5) and `size` (6).
4. Rank 0 parses the arguments and `bcast`s the configuration, so every rank uses the same image size, view window and `max_iter`.
5. Each rank computes its rows (Fixed) or asks rank 0 for chunks (Dynamic).
6. Results travel back to rank 0 over the network (`Gatherv` or `send`/`recv`). Rank 0 writes the `.npy`/`.png` and the timing line.

You can see the placement yourself:

```bash
mpirun --hostfile benchmarks/hosts --map-by node -n 6 hostname
# node0, node1, node2, node0, node1, node2  (order may vary)
```

## Hands-on: run it yourself

From the repo root on your machine (PowerShell or bash):

```bash
docker compose up -d --build          # build the image (first time) and start node0..node2
docker compose ps                     # all three should be "healthy"
docker compose exec -u student -w /home/student/work node0 bash
```

Your prompt becomes `student@node0:~/work$`. You are now **inside Linux on node0**:

```bash
ping -c 1 node1                       # the nodes see each other by name
ssh node2 hostname                    # password-less SSH works -> prints node2
./run.sh test                         # unit + correctness tests
./run.sh fixed                        # one MPI Fixed run on 6 ranks + compare
./run.sh dynamic                      # one MPI Dynamic run on 6 ranks + compare
./run.sh all                          # full benchmark + chunk sweep + summary (~5 min)
exit
```

Back on your machine: `docker compose down` stops and removes the cluster.

> [!IMPORTANT]
> `chmod`, `./run.sh`, `mpirun` and `python3` are **Linux** commands. Run them inside node0
> (after `docker compose exec ...`), not in Windows PowerShell. In PowerShell the
> equivalents are `python` and `mpiexec` (MS-MPI), which runs everything on the laptop only.

## Honest limits of this "cluster"

* All three containers share **one laptop CPU** (AMD Ryzen 5 7520U, 8 logical cores). So
  6 ranks really means 6 processes competing for 8 cores, plus Docker overhead. The speedups
  are therefore lower and noisier than on three real machines.
* "Network" traffic between containers goes through a virtual bridge in memory, so it is much
  faster than a real network. Communication cost is under-estimated compared to real nodes.
* 6 ranks on 3 nodes = 2 ranks per node; the two ranks on a node share that node's resources.

## Things to learn next (in order)

1. `docker compose` basics: `up`, `ps`, `exec`, `logs`, `down`.
2. SSH keys: why `mpirun` needs password-less SSH between nodes.
3. MPI concepts: rank, size, communicator, point-to-point (`send`/`recv`) vs collectives (`bcast`, `Gatherv`).
4. Load balancing: static vs dynamic scheduling (this project's `docs/design.md`).
5. Measuring properly: `MPI.Wtime()`, repeats + median, speedup and efficiency.

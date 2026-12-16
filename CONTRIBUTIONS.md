# Contributions & Team Responsibilities

> **مهم قبل التجميد النهائي:** استبدلوا خانات `[Teammate ...]` بأسماء أعضاء الفريق المسجلين رسمياً ويوزراتهم وبريد GitHub الـ `noreply` (`<id>+<username>@users.noreply.github.com`) وتأكدوا أن **كل عضو يدخل يعمل commit بنفسه من حسابه** حتى يظهر في GitHub Contributors.

## Team Members

| Member | GitHub Username | Git `user.email` (noreply) | Owned Modules & Responsibilities |
| :--- | :--- | :--- | :--- |
| `Bilal Tareq` | `@bilal-tareq` | `bilal-tareq@users.noreply.github.com` | Cluster setup (`docker-compose.yml`, `docker/`), repository structure, `run.sh`, `Makefile` & integration |
| `[Teammate 2]` | `@[username2]` | `[username2]@users.noreply.github.com` | Serial Oracle (`src/serial/serial_mandelbrot.py`, `data/reference/`) & RGB visualization |
| `[Teammate 3]` | `@[username3]` | `[username3]@users.noreply.github.com` | MPI Fixed static row split (`src/partition.py`, `src/distributed/mpi_mandelbrot.py`) |
| `[Teammate 4]` | `@[username4]` | `[username4]@users.noreply.github.com` | MPI Dynamic Master-Worker (`src/distributed/mpi_dynamic_mandelbrot.py`) & chunk-size extension |
| `[Teammate 5]` | `@[username5]` | `[username5]@users.noreply.github.com` | Correctness & unit tests (`src/compare.py`, `tests/test_partition.py`, `tests/test_correctness.py`) |
| `[Teammate 6 - إن وجد]` | `@[username6]` | `[username6]@users.noreply.github.com` | Cluster benchmarking (`benchmarks/summarize.py`, `benchmarks/results/`), `docs/` & `README.md` |

*(ملاحظة: لو الفريق المسجل رسمياً 5 طلاب، احذفوا السطر السادس ووزعوا التوثيق والقياسات على الأعضاء الخمسة.)*

## خطوات عمل Commit لكل عضو في الفريق

1. قبول دعوة الـ Collaborator على GitHub ثم استنساخ المستودع:
   ```bash
   git clone https://github.com/bilal-tareq/Distributed-Mandelbrot.git
   cd Distributed-Mandelbrot
   ```
2. ضبط الاسم وبريد GitHub `noreply` (من GitHub ← Settings ← Emails):
   ```bash
   git config user.name "Your Real Name"
   git config user.email "12345678+your-username@users.noreply.github.com"
   ```
3. تحديث سطرك في `CONTRIBUTIONS.md` ومراجعة/تحسين الجزء الخاص بك ثم الرفع:
   ```bash
   git pull
   git add CONTRIBUTIONS.md
   git commit -m "Add contribution details and review owned module"
   git push origin main
   ```

# Contributions & Team Responsibilities

> **ملاحظة للفريق:** استبدلوا الخانات بين الأقواس (`[...]`) بأسمائكم الحقيقية وبريد GitHub المسجل في `git config user.email` قبل التسليم.

## Team Members

| Member | GitHub Username | Git `user.email` | Primary Responsibilities |
| :--- | :--- | :--- | :--- |
| `[Member 1]` | `@[username1]` | `[email1@example.com]` | Repository setup, `serial_mandelbrot.py` (Oracle), PNG output verification |
| `[Member 2]` | `@[username2]` | `[email2@example.com]` | `mpi_mandelbrot.py` (Static row split, `bcast`, `Gatherv`, `MPI.Wtime`) |
| `[Member 3]` | `@[username3]` | `[email3@example.com]` | `compare.py` (Pixel-by-pixel verification across 1, 2, 3, 6 processes) |
| `[Member 4]` | `@[username4]` | `[email4@example.com]` | Benchmarking (1, 2, 3, 6 processes), per-rank load imbalance evidence, `README.md` |

## Git Setup Reminder

على كل عضو في الفريق ضبط هويته قبل عمل أي commit:

```bash
git config user.name "Your Name"
git config user.email "your-github-email@example.com"
```

## Milestone Breakdown (Checkpoint)

1. **Serial Oracle (`serial_mandelbrot.py`)**: حساب مصفوفة Mandelbrot وحفظها بصيغة `.npy` (dtype `int32`) و`.png`.
2. **MPI Static Split (`mpi_mandelbrot.py`)**: تقسيم الصفوف بالتساوي على الـ ranks وإعادة استخدام `compute_mandelbrot_rows` بدون تكرار كود، مع التجميع على `rank 0`.
3. **Correctness Check (`compare.py`)**: التحقق من التطابق التام (`numpy.array_equal`) بين الـ serial والـ MPI على 1، 2، 3، و6 processes.
4. **Performance & Load Imbalance**: قياس وقت التنفيذ بـ `MPI.Wtime()` لكل rank وللبرنامج ككل، وتوثيق جدول الـ Speedup وملاحظات توزيع الحمل.

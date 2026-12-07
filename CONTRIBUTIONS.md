# Contributions & Team Responsibilities

> **ملاحظة للفريق:** استبدلوا الخانات بين الأقواس (`[...]`) بأسمائكم الحقيقية وبريد GitHub الـ noreply (`<username>@users.noreply.github.com`) قبل التسليم لتجنب كشف الإيميلات الشخصية في repo عام، وطابقوا عدد الأعضاء (5 أو 6) مع المسجل رسمياً.

## Team Members

| Member | GitHub Username | Git `user.email` | Primary Responsibilities |
| :--- | :--- | :--- | :--- |
| `Bilal Tareq` | `@bilal-tareq` | `bilal-tareq@users.noreply.github.com` | Repository setup, `.gitignore`, GitHub collaborators & integration |
| `[Member 2]` | `@[username2]` | `[email2@example.com]` | `serial_mandelbrot.py` (Oracle implementation, 100×100 & 400×300 `.npy`/`.png` verification) |
| `[Member 3]` | `@[username3]` | `[email3@example.com]` | `mpi_mandelbrot.py` (MPI setup, `comm.bcast`, static row split `get_row_range`) |
| `[Member 4]` | `@[username4]` | `[email4@example.com]` | `mpi_mandelbrot.py` (`comm.Gatherv` collection on rank 0 & `MPI.Wtime()` timing) |
| `[Member 5]` | `@[username5]` | `[email5@example.com]` | `compare.py` (Pixel-by-pixel verification across 1, 2, 3, and 6 processes) |
| `[Member 6]` | `@[username6]` | `[email6@example.com]` | Benchmarking (1, 2, 3, 6 processes), speedup & load imbalance evidence, `README.md` |

## Git Setup Reminder

على كل عضو في الفريق ضبط هويته قبل عمل أي commit:

```bash
git config user.name "Your Name"
git config user.email "your-github-username@users.noreply.github.com"
```

## Milestone Breakdown (Checkpoint)

1. **Serial Oracle (`serial_mandelbrot.py`)**: حساب مصفوفة Mandelbrot وحفظها بصيغة `.npy` (dtype `int32`) و`.png`.
2. **MPI Static Split (`mpi_mandelbrot.py`)**: تقسيم الصفوف بالتساوي على الـ ranks وإعادة استخدام `compute_mandelbrot_rows` بدون تكرار كود، مع التجميع على `rank 0`.
3. **Correctness Check (`compare.py`)**: التحقق من التطابق التام (`numpy.array_equal`) بين الـ serial والـ MPI على 1، 2، 3، و6 processes.
4. **Performance & Load Imbalance**: قياس وقت التنفيذ بـ `MPI.Wtime()` لكل rank وللبرنامج ككل، وتوثيق جدول الـ Speedup وملاحظات توزيع الحمل.

# Distributed Mandelbrot (Checkpoint)

## المشكلة

حساب صورة مجموعة Mandelbrot يتطلب تكرار المعادلة $z = z^2 + c$ لكل بكسل على حدة، مما يجعل التنفيذ المتسلسل (Serial) بطيئاً مع زيادة الدقة وعدد التكرارات. الهدف هو توزيع حساب صفوف الصورة على عدة عمليات باستخدام MPI مع التحقق من التطابق التام pixel-by-pixel مع النسخة المتسلسلة وقياس الأداء وتوزيع الحمل (Load Imbalance) قبل الانتقال للتقسيم الديناميكي.

---

## ملفات المشروع

- `serial_mandelbrot.py`: النسخة المتسلسلة (Oracle) وتحوي الدالة المشتركة `compute_mandelbrot_rows`.
- `mpi_mandelbrot.py`: النسخة الموزعة بتقسيم ثابت للصفوف (`static row split`)، تبث الإعدادات عبر `comm.bcast`، وتجمع الصفوف على `rank 0` عبر `comm.Gatherv`، وتقيس الوقت عبر `MPI.Wtime()`.
- `compare.py`: يقارن ملفي `.npy` باستخدام `numpy.array_equal` ويطبع `identical` أو إحداثيات وقيم أول بكسل مختلف.
- `CONTRIBUTIONS.md`: تقسيم أدوار الفريق وتعليمات إعداد Git.

---

## أوامر التشغيل

### 1. اختبار سريع لصورة صغيرة (100×100)

```bash
python serial_mandelbrot.py --width 100 --height 100 --output serial_100x100.npy --png serial_100x100.png
```

### 2. تشغيل الـ Serial Oracle (400×300, max_iter=500)

```bash
python serial_mandelbrot.py
```

### 3. تشغيل نسخة MPI (بـ 1، 2، 3، و6 processes)

على Linux / الكلاستر:
```bash
mpirun -n 1 python3 mpi_mandelbrot.py
mpirun -n 2 python3 mpi_mandelbrot.py
mpirun -n 3 python3 mpi_mandelbrot.py
mpirun -n 6 python3 mpi_mandelbrot.py
```

على Windows (MS-MPI):
```powershell
mpiexec -n 1 python mpi_mandelbrot.py
mpiexec -n 2 python mpi_mandelbrot.py
mpiexec -n 3 python mpi_mandelbrot.py
mpiexec -n 6 python mpi_mandelbrot.py
```

### 4. مقارنة النتيجتين (Correctness)

```bash
python compare.py serial_mandelbrot.npy mpi_mandelbrot.npy
```

---

## النتائج (400×300, `max_iter=500`)

### التطابق (Correctness)

- **1 process**: `identical (serial_mandelbrot.npy == mpi_mandelbrot.npy, shape=(300, 400), dtype=int32)`
- **2 processes**: `identical (serial_mandelbrot.npy == mpi_mandelbrot.npy, shape=(300, 400), dtype=int32)`
- **3 processes**: `identical (serial_mandelbrot.npy == mpi_mandelbrot.npy, shape=(300, 400), dtype=int32)`
- **6 processes**: `identical (serial_mandelbrot.npy == mpi_mandelbrot.npy, shape=(300, 400), dtype=int32)`

### جدول الوقت والـ Speedup

تم القياس محلياً على هذا الجهاز مقارنة بوقت الـ Serial (`3.7853s`) باستخدام `MPI.Wtime()`:

| Processes | Total MPI Time (s) | Speedup (`Serial / MPI`) | Correctness |
| :---: | :---: | :---: | :---: |
| Serial (Oracle) | `3.7853` | `1.00x` | — |
| 1 | `3.8693` | `0.98x` | `identical` |
| 2 | `2.0053` | `1.89x` | `identical` |
| 3 | `2.2921` | `1.65x` | `identical` |
| 6 | `1.8020` | `2.10x` | `identical` |

> **ملاحظة خاصة بالكلاستر (6 processes على 3 nodes):** عند تشغيل 6 processes على 3 nodes، يعمل processان على كل node، مما يسبب مشاركة موارد الذاكرة/المعالج والاتصال داخل نفس الـ node وقد يؤثر على الـ speedup مقارنة بتشغيل process واحد لكل node.

### إثبات مشكلة الـ Load Imbalance (وقت كل Rank)

مع 6 processes (50 صفاً لكل rank)، نلاحظ تفاوتاً كبيراً جداً بين الـ ranks الطرفية والـ ranks الوسطى لأن نقاط المجموعة تتركز في المنتصف:

| Rank | Rows | Compute Time (s) |
| :---: | :---: | :---: |
| Rank 0 | `[0, 50)` | `0.0720` |
| Rank 1 | `[50, 100)` | `0.8700` |
| Rank 2 | `[100, 150)` | `1.8012` |
| Rank 3 | `[150, 200)` | `1.7975` |
| Rank 4 | `[200, 250)` | `0.8522` |
| Rank 5 | `[250, 300)` | `0.0766` |

- أقل وقت: `0.0720s` (Rank 0) مقابل أعلى وقت: `1.8012s` (Rank 2) — فرق **25.00x**!
- نفس الظاهرة ظهرت مع 3 processes: Rank 1 أخذ `2.2916s` بينما Rank 0 وRank 2 أخذا `0.6588s` و`0.6908s` (فرق **3.48x**)، ولهذا كان تشغيل 3 processes أبطأ من 2 processes (`2.2921s` مقابل `2.0053s`).

---

## الحالة الحالية (Status)

- **شغال ومكتمل:**
  - `serial_mandelbrot.py` (اختبار 100×100 و400×300 وحفظ `.npy` و`.png`).
  - `mpi_mandelbrot.py` بالتقسيم الثابت للصفوف وإعادة استخدام دالة الـ serial.
  - `compare.py` وأثبت تطابق `identical` على 1، 2، 3، و6 processes.
  - قياس الأوقات الكلية وأوقات كل rank وإثبات وجود Load Imbalance.
- **المرحلة القادمة (بعد الـ Checkpoint):**
  - تنفيذ التقسيم الديناميكي (Dynamic split / Master-Worker) لمعالجة الـ Load Imbalance وتحسين الـ Speedup.

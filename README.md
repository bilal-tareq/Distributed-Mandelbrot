# Distributed Mandelbrot

## المشكلة

حساب صورة مجموعة Mandelbrot يتطلب تكرار المعادلة $z = z^2 + c$ لكل بكسل على حدة، مما يجعل التنفيذ المتسلسل (Serial) بطيئاً مع زيادة الدقة وعدد التكرارات. الهدف هو مقارنة التنفيذ المتسلسل مع التوزيع الثابت (MPI Fixed) والتوزيع الديناميكي بمفهوم Master-Worker (MPI Dynamic) مع التحقق من التطابق التام pixel-by-pixel ومعالجة مشكلة الـ Load Imbalance.

---

## ملفات المشروع

- `serial_mandelbrot.py`: النسخة المتسلسلة (Oracle) وتحوي الدالة المشتركة `compute_mandelbrot_rows` وتوليد صور `.npy` و`.png` بالألوان.
- `mpi_mandelbrot.py`: النسخة الموزعة بتقسيم ثابت للصفوف (`MPI Fixed`)، تبث الإعدادات عبر `comm.bcast`، وتجمع الصفوف على `rank 0` عبر `comm.Gatherv`.
- `mpi_dynamic_mandelbrot.py`: النسخة الموزعة بالتقسيم الديناميكي (`MPI Dynamic Master-Worker`)، حيث يوزع `rank 0` قطع الصفوف (`--chunk-size`, الافتراضي `5`) على الـ workers حسب الطلب لتوازن الأحمال.
- `compare.py`: يقارن ملفي `.npy` باستخدام `numpy.array_equal` ويطبع `identical` أو إحداثيات وقيم أول بكسل مختلف.
- `run_benchmarks.sh`: سكربت تشغيل آلي على **الكلاستر (Open MPI / Linux)** يحفظ كل الـ logs والصور والمصفوفات داخل `results/`.
- `results/`: يحتوي على ملفات الـ `.log` و`.npy` و`.png` وملف `compare.log` للتحقق المباشر.
- `CONTRIBUTIONS.md`: تقسيم أدوار الفريق وتعليمات إعداد Git.

---

## أوامر التشغيل

### التشغيل الكامل على الكلاستر (3 nodes — Open MPI في Docker)

لتشغيل كل الاختبارات من `1` إلى `6` processes وحفظ الأدلة والـ logs داخل `results/`:

```bash
chmod +x run_benchmarks.sh
./run_benchmarks.sh
# أو مع تحديد ملف الـ hosts:
HOSTFILE=hosts ./run_benchmarks.sh
```

### التشغيل اليدوي (أو على Windows MS-MPI)

```bash
# Serial Oracle
python3 serial_mandelbrot.py --output results/serial_mandelbrot.npy --png results/serial_mandelbrot.png

# MPI Fixed & Compare (مثال 6 processes)
mpirun -n 6 python3 mpi_mandelbrot.py --output results/mpi_mandelbrot.npy --png results/mpi_mandelbrot.png
python3 compare.py results/serial_mandelbrot.npy results/mpi_mandelbrot.npy

# MPI Dynamic & Compare (مثال 6 processes)
mpirun -n 6 python3 mpi_dynamic_mandelbrot.py --output results/mpi_dynamic_mandelbrot.npy --png results/mpi_dynamic_mandelbrot.png
python3 compare.py results/serial_mandelbrot.npy results/mpi_dynamic_mandelbrot.npy
```

*(على Windows PowerShell: استبدل `python3` بـ `python` و`mpirun` بـ `mpiexec`.)*

---

## النتائج والأدلة المحفوظة في `results/` (`400×300`, `max_iter=500`)

> **تنبيه شفافية البيئة:** النتائج والـ logs المحفوظة حالياً في [`results/`](results/) مأخوذة من **جهاز محلي (Windows MS-MPI)** كـ Baseline (`results/environment_note.txt`). عند تشغيل `./run_benchmarks.sh` على **الكلاستر (3 nodes, Open MPI Docker)** سيتم تحديث نفس الملفات والجدول بأرقام الكلاستر.

### التطابق (Correctness)

جميع التشغيلات من `1` إلى `6` processes لكلٍ من `MPI Fixed` و`MPI Dynamic` أعطت نتيجة `identical` (`shape=(300, 400), dtype=int32`) كما هو موثق في [`results/compare.log`](results/compare.log).

### مقارنة الوقت والـ Speedup (`Serial = 3.0083s` — من [`results/serial.log`](results/serial.log))

| Processes | MPI Fixed Time (s) | Fixed Speedup | Fixed Imbalance (`max/min`) | MPI Dynamic Time (s) | Dynamic Speedup | Dynamic Imbalance (`max/min`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `2.9164` | `1.03x` | `1.00x` | `3.1831` | `0.95x` | `1.00x` (Solo) |
| 2 | `1.6673` | `1.80x` | `1.00x` | `3.2792` | `0.92x` | `1.00x` (1 Worker) |
| 3 | `2.2221` | `1.35x` | `3.14x` | `1.6484` | `1.83x` | `1.00x` (2 Workers) |
| 4 | `1.6102` | `1.87x` | `7.80x` | `1.4225` | `2.11x` | `1.01x` (3 Workers) |
| 5 | `1.5903` | `1.89x` | `13.24x` | `1.4523` | `2.07x` | `1.01x` (4 Workers) |
| 6 | `1.6046` | `1.87x` | `19.32x` | `1.1669` | `2.58x` | `1.01x` (5 Workers) |

### لماذا كان `n=3` (`2.2221s`) أبطأ من `n=2` (`1.6673s`) في MPI Fixed؟

هذا السلوك ناتج مباشرة عن هندسة مجموعة Mandelbrot وتماثلها حول المحور الأفقي (`row 150`) وليس خطأ قياس:
- عند **`n=2`** ([`results/fixed_n2.log`](results/fixed_n2.log)): ينقسم مجال الصورة تماماً عند المنتصف (`[0, 150)` و`[150, 300)`)، فيحصل كل من `Rank 0` (`1.6615s`) و`Rank 1` (`1.6672s`) على نصف المنطقة المركزية الثقيلة بالضبط (~50% من الحمل الكلي لكل منهما).
- عند **`n=3`** ([`results/fixed_n3.log`](results/fixed_n3.log)): ينقسم المجال إلى `[0, 100)` و`[100, 200)` و`[200, 300)`، فتقع **معظم المنطقة المركزية الثقيلة بالكامل داخل `Rank 1` وحده** (`2.2216s`) بينما يأخذ `Rank 0` (`0.7266s`) و`Rank 2` (`0.7084s`) صفوفاً خارجية سريعة الهروب. ولأن `Rank 1` يتحمل أكثر من 50% من إجمالي العمل وحده، يصبح الزمن الكلي (`2.2221s`) أبطأ من حالة `n=2` (`1.6673s`).

### ملاحظة الكلاستر (6 processes على 3 nodes)

عند تشغيل `6` processes على `3` nodes، يعمل processان على كل node، مما يؤدي لمشاركة موارد المعالج والذاكرة داخل نفس الـ node بالإضافة لاتصال الشبكة بين الـ nodes، وهو ما قد يقلل الـ speedup مقارنة بالتشغيل المثالي لـ process واحد لكل node.

### مقارنة توزيع الحمل على 6 processes وتعريف الـ Imbalance

في **MPI Fixed** ([`results/fixed_n6.log`](results/fixed_n6.log)):
- `Rank 0` (`[0, 50)`): `0.0843s`
- `Rank 1` (`[50, 100)`): `0.8420s`
- `Rank 2` (`[100, 150)`): `1.6040s`
- `Rank 3` (`[150, 200)`): `1.5880s`
- `Rank 4` (`[200, 250)`): `0.8388s`
- `Rank 5` (`[250, 300)`): `0.0830s`
- `Rank imbalance = 19.32x`.

في **MPI Dynamic** ([`results/dynamic_n6.log`](results/dynamic_n6.log)، `Rank 0` Master و`Ranks 1..5` Workers):
- `Rank 1` (`60 rows`): `1.1563s`
- `Rank 2` (`65 rows`): `1.1592s`
- `Rank 3` (`65 rows`): `1.1481s`
- `Rank 4` (`65 rows`): `1.1538s`
- `Rank 5` (`45 rows`): `1.1549s`
- `Worker imbalance = 1.01x`.

> **تعريف `Worker imbalance`:** النسبة `max(worker_compute_time) / min(worker_compute_time)` تقيس تساوي **وقت الحساب الفعلي** بين الـ workers فقط (وليس وقت الانتظار أو الـ idle/communication overhead). الدليل العملي على أن زمن الاتصال وتنسيق الـ Master لم يلتهم الفائدة هو انخفاض **الزمن الكلي الفعلي (`total_time`)** عند `6` processes من `1.6046s` إلى `1.1669s` (تحسن `~27%`). *(وعند `n=2` في Dynamic يعمل worker واحد فقط بينما ينسق `Rank 0`، لذا يظهر تفوق Dynamic بدايةً من `n=3` فأكثر.)*

---

## الحالة الحالية (Status)

- **مكتمل ومختبر محلياً:**
  - `serial_mandelbrot.py` (Oracle + RGB PNG).
  - `mpi_mandelbrot.py` (MPI Fixed لـ 1–6 processes).
  - `mpi_dynamic_mandelbrot.py` (MPI Dynamic Master-Worker لـ 1–6 processes).
  - `compare.py` (نتيجة `identical` لجميع الحالات في `results/compare.log`).
  - حفظ الـ logs والـ `.npy` والـ `.png` في `results/` وإعداد `run_benchmarks.sh` للكلاستر.
- **مطلوب قبل التسليم النهائي:**
  - تشغيل `./run_benchmarks.sh` على **الكلاستر (3 nodes, Open MPI)** وتحديث الجدول بأرقام الكلاستر.
  - استبدال الـ placeholders في `CONTRIBUTIONS.md` بأسماء الفريق الحقيقية وإيميلات GitHub noreply بعد حسم عدد الفريق (5 أو 6) ومطابقته مع الـ Collaborators على GitHub.

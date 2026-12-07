# Distributed Mandelbrot

## المشكلة

حساب صورة مجموعة Mandelbrot يتطلب تكرار المعادلة $z = z^2 + c$ لكل بكسل على حدة، مما يجعل التنفيذ المتسلسل (Serial) بطيئاً مع زيادة الدقة وعدد التكرارات. الهدف هو مقارنة التنفيذ المتسلسل مع التوزيع الثابت (MPI Fixed) والتوزيع الديناميكي بمفهوم Master-Worker (MPI Dynamic) على كلاستر Open MPI من 3 nodes مع التحقق من التطابق التام pixel-by-pixel.

---

## ملفات المشروع

- `serial_mandelbrot.py`: النسخة المتسلسلة (Oracle) وتحوي الدالة المشتركة `compute_mandelbrot_rows` وتوليد صور `.npy` و`.png` بالألوان.
- `mpi_mandelbrot.py`: النسخة الموزعة بتقسيم ثابت للصفوف (`MPI Fixed`)، تبث الإعدادات عبر `comm.bcast`، وتجمع الصفوف على `rank 0` عبر `comm.Gatherv`، وتطبع اسم الـ node لكل rank.
- `mpi_dynamic_mandelbrot.py`: النسخة الموزعة بالتقسيم الديناميكي (`MPI Dynamic Master-Worker`)، حيث يوزع `rank 0` قطع الصفوف (`--chunk-size`, الافتراضي `5`) على الـ workers حسب الطلب لتوازن الأحمال.
- `compare.py`: يقارن ملفي `.npy` باستخدام `numpy.array_equal` ويطبع `identical` أو إحداثيات وقيم أول بكسل مختلف.
- `hosts`: ملف تعريف الـ 3 nodes في Docker (`node0`, `node1`, `node2` بـ `slots=2` لكل node).
- `run_benchmarks.sh`: سكربت تشغيل آلي على الكلاستر يحفظ كل الـ logs والصور والمصفوفات داخل `results/`.
- `results/`: يحتوي على المخرجات الفعلية من الكلاستر (`*.log`, `*.npy`, `*.png`).
- `CONTRIBUTIONS.md`: تقسيم أدوار الفريق وتعليمات إعداد Git.

---

## أوامر التشغيل على الكلاستر (3 nodes — Open MPI في Docker)

```bash
chmod +x run_benchmarks.sh
./run_benchmarks.sh
```

أو يدوياً (مثال 6 processes موزعة على الـ 3 nodes):

```bash
# Serial Oracle
python3 serial_mandelbrot.py --output results/serial_mandelbrot.npy --png results/serial_mandelbrot.png

# MPI Fixed & Compare
mpirun --hostfile hosts --map-by node -n 6 python3 mpi_mandelbrot.py --output results/mpi_mandelbrot.npy --png results/mpi_mandelbrot.png
python3 compare.py results/serial_mandelbrot.npy results/mpi_mandelbrot.npy

# MPI Dynamic & Compare
mpirun --hostfile hosts --map-by node -n 6 python3 mpi_dynamic_mandelbrot.py --output results/mpi_dynamic_mandelbrot.npy --png results/mpi_dynamic_mandelbrot.png
python3 compare.py results/serial_mandelbrot.npy results/mpi_dynamic_mandelbrot.npy
```

---

## نتائج الكلاستر الفعلي (`results/` — `400×300`, `max_iter=500`)

- **بيئة التشغيل ([`results/cluster_info.log`](results/cluster_info.log)):**
  - `Open MPI 4.1.4`، `Python 3.11.2`
  - 3 حاويات Docker: `node0` (Master)، `node1`، `node2` (`slots=2` لكل node، توزيع `--map-by node`).

### التطابق (Correctness)

جميع التشغيلات من `1` إلى `6` processes لكلٍ من `MPI Fixed` و`MPI Dynamic` أعطت نتيجة `identical` (`shape=(300, 400), dtype=int32`) كما هو موثق في [`results/compare.log`](results/compare.log).

### مقارنة الوقت والـ Speedup (`Serial = 4.6367s` — من [`results/serial.log`](results/serial.log))

| Processes | MPI Fixed Time (s) | Fixed Speedup | Fixed Imbalance (`max/min`) | MPI Dynamic Time (s) | Dynamic Speedup | Dynamic Imbalance (`max/min`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `6.0293` | `0.77x` | `1.00x` | `4.0251` | `1.15x` | `1.00x` (Solo) |
| 2 | `3.6844` | `1.26x` | `1.02x` | `5.4457` | `0.85x` | `1.00x` (1 Worker) |
| 3 | `3.1413` | `1.48x` | `3.81x` | `1.6703` | `2.78x` | `1.00x` (2 Workers) |
| 4 | `1.4312` | `3.24x` | `8.44x` | `1.2154` | `3.81x` | `1.01x` (3 Workers) |
| 5 | `2.4646` | `1.88x` | `18.91x` | `1.1221` | `4.13x` | `1.01x` (4 Workers) |
| 6 | `2.0179` | `2.30x` | `24.02x` | `0.9999` | `4.64x` | `1.02x` (5 Workers) |

### تحليل تذبذب الـ Fixed وتفوق الـ Dynamic

1. **لماذا تذبذب وقت MPI Fixed مع زيادة الـ processes (مثلاً `n=4` أسرع من `n=5` و`n=6`)؟**
   - عند **`n=4`** ([`results/fixed_n4.log`](results/fixed_n4.log)): القسمة `[75, 150)` و`[150, 225)` توزع النصفين الثقيلين حول محور التماثل (`row 150`) بالتساوي بين `Rank 1 (node1)` (`1.4108s`) و`Rank 2 (node2)` (`1.4301s`).
   - عند **`n=5`** ([`results/fixed_n5.log`](results/fixed_n5.log)): تقع الصفوف `[120, 180)` (أكثف منطقة داخل المجموعة) بالكامل داخل `Rank 2 (node2)` وحده (`2.4632s`)، مما يجعله أبطأ من `n=4`.
   - عند **`n=6`** ([`results/fixed_n6.log`](results/fixed_n6.log)): يعمل processان على كل node من الـ 3 nodes، ويبقى عنق الزجاجة في الصفوف الوسطى على `Rank 2 (node2)` (`1.8645s`) و`Rank 3 (node0)` (`2.0151s`) مقابل `0.0839s` على `Rank 5 (node2)` — فرق **24.02x**.
   - *(كما يظهر تباين بسيط في قياس الـ process الواحدة بسبب جدولة حاويات Docker على الجهاز المضيف.)*

2. **مقارنة توزيع الحمل على 6 processes وتعريف `Worker imbalance`:**
   - في **MPI Fixed** ([`results/fixed_n6.log`](results/fixed_n6.log)): `0.0839s` إلى `2.0151s` (`24.02x`).
   - في **MPI Dynamic** ([`results/dynamic_n6.log`](results/dynamic_n6.log)، `Rank 0` Master على `node0` و5 Workers على `node1, node2, node0, node1, node2`):
     - `Rank 1 (node1)`: `65 rows` ← `0.9718s`
     - `Rank 2 (node2)`: `75 rows` ← `0.9725s`
     - `Rank 3 (node0)`: `55 rows` ← `0.9794s`
     - `Rank 4 (node1)`: `60 rows` ← `0.9809s`
     - `Rank 5 (node2)`: `45 rows` ← `0.9889s`
   - **تعريف `Worker imbalance` (`1.02x`):** هذه النسبة (`max / min` لوقت حساب الـ workers) تقيس تساوي **وقت الحساب الفعلي** بين الـ workers فقط، ولا تعني انعدام زمن الاتصال أو الانتظار (`MPI.send`/`recv`). الدليل العملي على أن زمن الاتصال لم يضيع الفائدة هو هبوط **الزمن الكلي الفعلي (`total_time`)** عند `6` processes من `2.0179s` إلى **`0.9999s`** (تسريع **4.64x** مقارنة بالـ Serial). *(وعند `n=2` في Dynamic يعمل worker واحد فقط بينما ينسق `Rank 0`، لذا يظهر التفوق بدايةً من `n=3`.)*

---

## الحالة الحالية (Status)

- **مكتمل ومختبر على كلاستر 3 nodes (Open MPI 4.1.4):**
  - `serial_mandelbrot.py`، `mpi_mandelbrot.py`، `mpi_dynamic_mandelbrot.py`، و`compare.py`.
  - جميع الـ logs، المصفوفات `.npy`، والصور `.png` من تشغيل الكلاستر محفوظة في `results/`.
- **متبقي قبل التسليم:**
  - استبدال الـ placeholders في `CONTRIBUTIONS.md` بأسماء الفريق الحقيقية وإيميلات GitHub noreply ومطابقتها مع Collaborators على GitHub.

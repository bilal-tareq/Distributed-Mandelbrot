# Distributed Mandelbrot

## المشكلة

حساب صورة مجموعة Mandelbrot يتطلب تكرار المعادلة $z = z^2 + c$ لكل بكسل على حدة، مما يجعل التنفيذ المتسلسل (Serial) بطيئاً مع زيادة الدقة وعدد التكرارات. الهدف هو مقارنة التنفيذ المتسلسل مع التوزيع الثابت (MPI Fixed) والتوزيع الديناميكي بمفهوم Master-Worker (MPI Dynamic) مع التحقق من التطابق التام pixel-by-pixel ومعالجة مشكلة الـ Load Imbalance.

---

## ملفات المشروع

- `serial_mandelbrot.py`: النسخة المتسلسلة (Oracle) وتحوي الدالة المشتركة `compute_mandelbrot_rows` وتوليد صور `.npy` و`.png` بالألوان.
- `mpi_mandelbrot.py`: النسخة الموزعة بتقسيم ثابت للصفوف (`MPI Fixed`)، تبث الإعدادات عبر `comm.bcast`، وتجمع الصفوف على `rank 0` عبر `comm.Gatherv`.
- `mpi_dynamic_mandelbrot.py`: النسخة الموزعة بالتقسيم الديناميكي (`MPI Dynamic Master-Worker`)، حيث يوزع `rank 0` قطع الصفوف (`--chunk-size`, الافتراضي `5`) على الـ workers حسب الطلب لتوازن الأحمال.
- `compare.py`: يقارن ملفي `.npy` باستخدام `numpy.array_equal` ويطبع `identical` أو إحداثيات وقيم أول بكسل مختلف.
- `CONTRIBUTIONS.md`: تقسيم أدوار الفريق (6 أعضاء) وتعليمات إعداد Git.

---

## أوامر التشغيل

### 1. اختبار سريع لصورة صغيرة (100×100)

```bash
python serial_mandelbrot.py --width 100 --height 100 --output serial_100x100.npy --png serial_100x100.png
```

### 2. تشغيل الـ Serial Oracle (400×300, `max_iter=500`)

```bash
python serial_mandelbrot.py
```

### 3. تشغيل نسختي MPI (`1` إلى `6` processes)

على Linux / الكلاستر:
```bash
for n in 1 2 3 4 5 6; do
  mpirun -n $n python3 mpi_mandelbrot.py && python3 compare.py serial_mandelbrot.npy mpi_mandelbrot.npy
  mpirun -n $n python3 mpi_dynamic_mandelbrot.py && python3 compare.py serial_mandelbrot.npy mpi_dynamic_mandelbrot.npy
done
```

على Windows PowerShell (MS-MPI):
```powershell
foreach ($n in 1,2,3,4,5,6) {
  mpiexec -n $n python mpi_mandelbrot.py; python compare.py serial_mandelbrot.npy mpi_mandelbrot.npy
  mpiexec -n $n python mpi_dynamic_mandelbrot.py; python compare.py serial_mandelbrot.npy mpi_dynamic_mandelbrot.npy
}
```

---

## النتائج (400×300, `max_iter=500`)

### التطابق (Correctness)

أعطى `compare.py` نتيجة `identical` (`shape=(300, 400), dtype=int32`) لجميع الحالات من `1` إلى `6` processes لكلٍ من `mpi_mandelbrot.py` (Fixed) و`mpi_dynamic_mandelbrot.py` (Dynamic).

### مقارنة الوقت والـ Speedup (`Serial = 3.3863s`)

| Processes | MPI Fixed Time (s) | Fixed Speedup | Fixed Imbalance (`max/min`) | MPI Dynamic Time (s) | Dynamic Speedup | Dynamic Imbalance (`max/min`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `3.7119` | `0.91x` | `1.00x` | `3.2997` | `1.03x` | `1.00x` (Solo) |
| 2 | `2.1459` | `1.58x` | `1.02x` | `3.4135` | `0.99x` | `1.00x` (1 Worker) |
| 3 | `2.6611` | `1.27x` | `3.86x` | `2.0312` | `1.67x` | `1.00x` (2 Workers) |
| 4 | `2.0686` | `1.64x` | `8.59x` | `1.5711` | `2.16x` | `1.00x` (3 Workers) |
| 5 | `2.0253` | `1.67x` | `14.08x` | `1.2392` | `2.73x` | `1.00x` (4 Workers) |
| 6 | `1.5905` | `2.13x` | `23.07x` | `1.1564` | `2.93x` | `1.00x` (5 Workers) |

> **ملاحظة خاصة بالكلاستر (6 processes على 3 nodes):** عند تشغيل 6 processes على 3 nodes، يعمل processان على كل node، مما يسبب مشاركة موارد الذاكرة/المعالج والاتصال داخل نفس الـ node وقد يؤثر على الـ speedup مقارنة بتشغيل process واحد لكل node.

### مقارنة توزيع الحمل على 6 processes (Fixed مقابل Dynamic)

في **MPI Fixed** (50 صفاً لكل rank) تتركز النقاط الثقيلة في المنتصف:
- `Rank 0` (`[0, 50)`): `0.0822s`
- `Rank 1` (`[50, 100)`): `0.7464s`
- `Rank 2` (`[100, 150)`): `1.5902s`
- `Rank 3` (`[150, 200)`): `1.5810s`
- `Rank 4` (`[200, 250)`): `0.7201s`
- `Rank 5` (`[250, 300)`): `0.0689s`
- نسبة عدم التوازن: **23.07x**.

في **MPI Dynamic** (`chunk_size=5`، `Rank 0` Master و`Ranks 1..5` Workers):
- `Rank 1` (`65 rows`): `1.1423s`
- `Rank 2` (`70 rows`): `1.1459s`
- `Rank 3` (`65 rows`): `1.1404s`
- `Rank 4` (`55 rows`): `1.1403s`
- `Rank 5` (`45 rows`): `1.1448s`
- نسبة عدم التوازن انخفضت من **23.07x** إلى **1.00x**، وتحسن الزمن الكلي على 6 processes من `1.5905s` إلى `1.1564s`. *(لاحظ أن عند `2` processes في Dynamic يعمل worker واحد فقط بينما `Rank 0` ينسّق، لذا يتفوق Dynamic بدايةً من `3` processes فأكثر.)*

---

## الحالة الحالية (Status)

- **مكتمل ومختبر:**
  - `serial_mandelbrot.py` (Oracle + RGB PNG).
  - `mpi_mandelbrot.py` (MPI Fixed لـ 1–6 processes).
  - `mpi_dynamic_mandelbrot.py` (MPI Dynamic Master-Worker لـ 1–6 processes).
  - `compare.py` (نتيجة `identical` لجميع التجارب).
  - قياس الأوقات والـ Speedup وإثبات الـ Load Imbalance ثم حله.

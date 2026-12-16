"""DRF serializers for OpenAPI / Swagger documentation."""

from rest_framework import serializers


class HealthResponseSerializer(serializers.Serializer):
    status = serializers.CharField(help_text="API health status ('ok')")
    mpi_launcher = serializers.CharField(allow_null=True, help_text="Path to mpiexec or mpirun")
    python = serializers.CharField(help_text="Python interpreter path")


class BenchmarkRowSerializer(serializers.Serializer):
    processes = serializers.IntegerField()
    fixed_time_s = serializers.FloatField(allow_null=True)
    fixed_speedup = serializers.FloatField(allow_null=True)
    fixed_imbalance = serializers.FloatField(allow_null=True)
    dynamic_time_s = serializers.FloatField(allow_null=True)
    dynamic_speedup = serializers.FloatField(allow_null=True)
    dynamic_imbalance = serializers.FloatField(allow_null=True)


class BenchmarkSummarySerializer(serializers.Serializer):
    serial_median_s = serializers.FloatField(allow_null=True)
    rows = BenchmarkRowSerializer(many=True)


class ChunkSweepRowSerializer(serializers.Serializer):
    variant = serializers.CharField()
    chunk = serializers.CharField()
    chunks_handed = serializers.IntegerField(allow_null=True)
    time_s = serializers.FloatField()
    imbalance = serializers.FloatField()


class SavedImageSerializer(serializers.Serializer):
    name = serializers.CharField()
    url = serializers.CharField()


class BenchmarksResponseSerializer(serializers.Serializer):
    cluster_info = serializers.CharField()
    summary = BenchmarkSummarySerializer()
    chunk_sweep = ChunkSweepRowSerializer(many=True)
    compare_lines = serializers.ListField(child=serializers.CharField())
    images = SavedImageSerializer(many=True)


class RunMandelbrotRequestSerializer(serializers.Serializer):
    variant = serializers.ChoiceField(
        choices=["serial", "fixed", "dynamic"],
        default="dynamic",
        help_text="Execution strategy: serial, fixed (MPI static), or dynamic (MPI Master-Worker).",
    )
    processes = serializers.IntegerField(default=6, min_value=1, max_value=16)
    chunk_size = serializers.IntegerField(default=5, min_value=1, max_value=1200)
    width = serializers.IntegerField(default=400, min_value=32, max_value=1600)
    height = serializers.IntegerField(default=300, min_value=32, max_value=1200)
    max_iter = serializers.IntegerField(default=500, min_value=10, max_value=5000)
    x_min = serializers.FloatField(default=-2.0)
    x_max = serializers.FloatField(default=1.0)
    y_min = serializers.FloatField(default=-1.2)
    y_max = serializers.FloatField(default=1.2)
    compare = serializers.BooleanField(default=True, help_text="Compare against serial oracle when using default window.")


class RankTimingSerializer(serializers.Serializer):
    rank = serializers.IntegerField()
    meta = serializers.CharField()
    detail = serializers.CharField()
    compute_time_s = serializers.FloatField()


class ImbalanceSerializer(serializers.Serializer):
    min_s = serializers.FloatField()
    max_s = serializers.FloatField()
    ratio = serializers.FloatField()


class RunMandelbrotResponseSerializer(serializers.Serializer):
    run_id = serializers.CharField()
    variant = serializers.CharField()
    processes = serializers.IntegerField()
    chunk_size = serializers.IntegerField(allow_null=True)
    image_url = serializers.CharField()
    total_time_s = serializers.FloatField(allow_null=True)
    ranks = RankTimingSerializer(many=True)
    imbalance = ImbalanceSerializer(allow_null=True)
    compare_result = serializers.CharField(allow_null=True)
    raw_log = serializers.CharField()

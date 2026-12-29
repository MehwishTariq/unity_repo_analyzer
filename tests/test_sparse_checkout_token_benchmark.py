from unity_repo_analyzer.benchmarks.sparse_checkout_token_benchmark import (
    calculate_reduction,
    is_assets_scripts_path,
    is_eligible_file,
)
from unity_repo_analyzer.benchmarks import sparse_checkout_token_benchmark


def test_assets_scripts_detection_is_case_insensitive():
    assert is_assets_scripts_path("Assets/Scripts/Game.cs")
    assert is_assets_scripts_path("project/assets/scripts/Game.cs")
    assert not is_assets_scripts_path("Assets/Plugins/Game.cs")


def test_generated_and_irrelevant_files_are_excluded():
    assert not is_eligible_file("Library/PackageCache/example.json")
    assert not is_eligible_file("Assets/Scripts/Generated.cs.meta")
    assert not is_eligible_file("Assets/Scripts/package-lock.json")
    assert is_eligible_file("Assets/Scripts/Game.cs")


def test_reduction_uses_measured_full_and_scripts_counts():
    assert calculate_reduction(1000, 200) == 80.0
    assert calculate_reduction(0, 0) == 0.0


def test_benchmark_module_has_no_standalone_entry_point():
    assert not hasattr(sparse_checkout_token_benchmark, "main")

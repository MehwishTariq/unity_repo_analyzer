"""Measure repository file tokens versus Assets/Scripts tokens."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from litellm import token_counter


DEFAULT_MODEL = "groq/llama-3.1-8b-instant"

GENERATED_DIRECTORY_NAMES = {
    ".git",
    ".github",
    ".idea",
    ".vs",
    "__pycache__",
    "AssetBundles",
    "bin",
    "Build",
    "Builds",
    "DerivedDataCache",
    "dist",
    "Library",
    "Logs",
    "MemoryCaptures",
    "node_modules",
    "Obj",
    "obj",
    "Packages",
    "Recordings",
    "Temp",
    "UserSettings",
    "coverage",
}

ELIGIBLE_EXTENSIONS = {
    ".asmdef",
    ".asmref",
    ".anim",
    ".asset",
    ".c",
    ".cfg",
    ".compute",
    ".controller",
    ".cpp",
    ".cs",
    ".css",
    ".csv",
    ".cginc",
    ".glsl",
    ".go",
    ".gradle",
    ".h",
    ".hlsl",
    ".html",
    ".ini",
    ".inputactions",
    ".java",
    ".js",
    ".json",
    ".kt",
    ".lua",
    ".mat",
    ".md",
    ".overridecontroller",
    ".php",
    ".prefab",
    ".properties",
    ".py",
    ".rb",
    ".rsp",
    ".rs",
    ".shader",
    ".spriteatlas",
    ".swift",
    ".toml",
    ".ts",
    ".txt",
    ".unity",
    ".uss",
    ".uxml",
    ".xml",
    ".yaml",
    ".yml",
}

IRRELEVANT_FILENAMES = {
    ".gitattributes",
    ".gitignore",
    ".gitmodules",
    "package-lock.json",
    "yarn.lock",
}


@dataclass(frozen=True)
class RepositoryResult:
    repository: str
    commit: str
    full_repository_tokens: int
    assets_scripts_tokens: int
    percentage_reduction: float
    eligible_full_file_count: int
    eligible_scripts_file_count: int
    tokenizer_model: str
    tokenizer_method: str


def run_git(repository: Path, *args: str, text: bool = True) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repository,
        check=True,
        capture_output=True,
        text=text,
        encoding="utf-8" if text else None,
    )
    return result.stdout


def clone_repository(source: str, destination: Path) -> Path:
    if source.startswith(("http://", "https://", "git@", "ssh://")):
        subprocess.run(
            [
                "git",
                "clone",
                "--no-checkout",
                source,
                str(destination),
            ],
            check=True,
            capture_output=True,
        )
        return destination

    source_path = Path(source).expanduser().resolve()
    if not source_path.is_dir():
        raise FileNotFoundError(f"Repository source does not exist: {source}")
    return source_path


def repository_name(source: str) -> str:
    if source.startswith(("http://", "https://", "git@", "ssh://")):
        return source.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
    return Path(source).resolve().name


def is_generated_path(path: str) -> bool:
    parts = [part for part in path.replace("\\", "/").split("/") if part]
    return any(part in GENERATED_DIRECTORY_NAMES for part in parts)


def is_assets_scripts_path(path: str) -> bool:
    parts = [part.lower() for part in path.replace("\\", "/").split("/")]
    return any(
        parts[index : index + 2] == ["assets", "scripts"]
        for index in range(len(parts) - 1)
    )


def is_eligible_file(path: str) -> bool:
    path_object = Path(path)
    if is_generated_path(path):
        return False
    if path_object.name in IRRELEVANT_FILENAMES:
        return False
    return path_object.suffix.lower() in ELIGIBLE_EXTENSIONS


def parse_ls_tree(output: str) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for record in output.split("\0"):
        if not record:
            continue
        metadata, path = record.split("\t", 1)
        parts = metadata.split()
        if len(parts) >= 3 and parts[1] == "blob":
            entries.append((parts[2], path))
    return entries


def read_blob(repository: Path, object_id: str) -> bytes:
    result = subprocess.run(
        ["git", "cat-file", "blob", object_id],
        cwd=repository,
        check=True,
        capture_output=True,
    )
    return result.stdout


def decode_text(blob: bytes) -> str | None:
    if b"\0" in blob:
        return None
    try:
        return blob.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return blob.decode("utf-8-sig")
        except UnicodeDecodeError:
            return None


def count_repository(repository: Path, model: str) -> tuple[int, int, int, int]:
    ls_tree = run_git(repository, "ls-tree", "-r", "-z", "HEAD")
    entries = parse_ls_tree(ls_tree)
    full_file_count = 0
    scripts_file_count = 0
    full_texts: list[str] = []
    scripts_texts: list[str] = []

    for object_id, path in entries:
        if not is_eligible_file(path):
            continue
        text = decode_text(read_blob(repository, object_id))
        if text is None:
            continue
        full_texts.append(text)
        full_file_count += 1
        if is_assets_scripts_path(path):
            scripts_texts.append(text)
            scripts_file_count += 1

    full_tokens = token_counter(model=model, text=full_texts)
    scripts_tokens = token_counter(model=model, text=scripts_texts)
    return full_tokens, scripts_tokens, full_file_count, scripts_file_count


def calculate_reduction(full_tokens: int, scripts_tokens: int) -> float:
    if full_tokens <= 0:
        return 0.0
    return (full_tokens - scripts_tokens) / full_tokens * 100


def analyze_source(source: str, model: str, keep_clones: bool) -> RepositoryResult:
    print(f"[BENCHMARK] Analyzing {repository_name(source)}")
    temporary_root = Path(tempfile.mkdtemp(prefix="unity_token_benchmark_"))
    repository = clone_repository(source, temporary_root / "repository")
    try:
        commit = run_git(repository, "rev-parse", "HEAD").strip()
        print(f"[BENCHMARK] Counting eligible text in {repository_name(source)}")
        full_tokens, scripts_tokens, full_count, scripts_count = count_repository(
            repository, model
        )
        return RepositoryResult(
            repository=repository_name(source),
            commit=commit,
            full_repository_tokens=full_tokens,
            assets_scripts_tokens=scripts_tokens,
            percentage_reduction=calculate_reduction(full_tokens, scripts_tokens),
            eligible_full_file_count=full_count,
            eligible_scripts_file_count=scripts_count,
            tokenizer_model=model,
            tokenizer_method="litellm.token_counter",
        )
    finally:
        if not keep_clones:
            shutil.rmtree(temporary_root, ignore_errors=True)


def write_single_repository_report(
    result: RepositoryResult,
    output_path: Path | str,
) -> None:
    lines = [
        "# Unity Repository Token Analysis",
        "",
        "## Actual measured file tokens",
        "",
        f"- Repository: {result.repository}",
        f"- Commit: `{result.commit}`",
        f"- Model/tokenizer: `{result.tokenizer_model}`",
        f"- Full repository eligible text tokens: {result.full_repository_tokens:,}",
        f"- Assets/Scripts eligible text tokens: {result.assets_scripts_tokens:,}",
        f"- Measured token reduction: {result.percentage_reduction:.2f}% "
        f"({result.full_repository_tokens - result.assets_scripts_tokens:,} tokens)",
        f"- Eligible full-repository files: {result.eligible_full_file_count:,}",
        f"- Eligible Assets/Scripts files: {result.eligible_scripts_file_count:,}",
        "",
        "## Scope",
        "",
        "- Counts are measured from the repository HEAD.",
        "- Git internals, generated directories, binary files, and undecodable files are excluded.",
        "- Counts include only the configured eligible source/text extensions.",
        "- Request-pipeline overhead (prompts, instructions, tool schemas, retrieval context, and conversation history) is not included.",
        "",
    ]
    report_path = Path(output_path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")

"""批量下载 MatSynth 的 parquet 分片。

特性：
1. 直接按 HuggingFace 仓库文件列表下载，不走 streaming。
2. 每 5 秒只启动 1 个新下载任务，避免瞬时并发过高。
3. 最多 16 个文件同时下载。
4. 默认跳过已下载的前两个 train 分片。
5. 已下载完成的文件会自动跳过，支持断点续跑。

输出示例：
    E:\\Data\\MatSynth\\data\\train-00002-of-00431.parquet

如果需要走镜像，先在 PowerShell 里设置：
    $env:HF_ENDPOINT = "https://hf-mirror.com"
"""
from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from pathlib import Path
import time

from huggingface_hub import HfApi, hf_hub_download


DEFAULT_REPO_ID = "gvecchio/MatSynth"
DEFAULT_REVISION = "main"
DEFAULT_DEST_DIR = r"E:\Data\MatSynth"
DEFAULT_FILE_PREFIX = "data/"
DEFAULT_FILE_SUFFIX = ".parquet"
DEFAULT_SKIP_FILES = [
    "train-00000-of-00431.parquet",
    "train-00001-of-00431.parquet",
]


@dataclass(frozen=True)
class DownloadTarget:
    """单个待下载文件的描述。"""

    repo_path: str
    size_bytes: int | None

    @property
    def file_name(self) -> str:
        return Path(self.repo_path).name


def _format_size(size_bytes: int | None) -> str:
    """把字节大小格式化成更容易读的文本。"""
    if size_bytes is None:
        return "unknown"
    gib = size_bytes / (1024 * 1024 * 1024)
    return f"{gib:.2f} GiB"


def _normalize_skip_keys(skip_items: list[str]) -> set[str]:
    """把用户传入的跳过项同时归一化为文件名和相对路径。"""
    skip_keys: set[str] = set()
    for item in skip_items:
        normalized = item.replace("\\", "/")
        skip_keys.add(normalized)
        skip_keys.add(Path(normalized).name)
    return skip_keys


def _iter_targets(
    repo_id: str,
    revision: str,
    file_prefix: str,
    file_suffix: str,
) -> list[DownloadTarget]:
    """枚举仓库中的目标 parquet 文件。"""
    api = HfApi()
    targets: list[DownloadTarget] = []

    for entry in api.list_repo_tree(
        repo_id=repo_id,
        repo_type="dataset",
        revision=revision,
        path_in_repo="data",
        recursive=True,
        expand=True,
    ):
        repo_path = getattr(entry, "path", "")
        if not isinstance(repo_path, str):
            continue
        if not repo_path.startswith(file_prefix):
            continue
        if not repo_path.endswith(file_suffix):
            continue

        size_bytes = getattr(entry, "size", None)
        if isinstance(size_bytes, int) and size_bytes < 0:
            size_bytes = None
        targets.append(DownloadTarget(repo_path=repo_path, size_bytes=size_bytes))

    targets.sort(key=lambda item: item.repo_path)
    return targets


def _candidate_local_paths(dest_dir: Path, repo_path: str) -> list[Path]:
    """返回本地可能存在的路径，兼容带子目录和扁平两种保存方式。"""
    relative_path = Path(repo_path)
    return [
        dest_dir / relative_path,
        dest_dir / relative_path.name,
    ]


def _is_local_copy_complete(dest_dir: Path, target: DownloadTarget) -> bool:
    """判断本地是否已经有完整文件。"""
    for candidate_path in _candidate_local_paths(dest_dir, target.repo_path):
        if not candidate_path.is_file():
            continue
        if target.size_bytes is None:
            return candidate_path.stat().st_size > 0
        if candidate_path.stat().st_size == target.size_bytes:
            return True
    return False


def _download_one(
    repo_id: str,
    revision: str,
    dest_dir: Path,
    target: DownloadTarget,
    per_file_retries: int,
    retry_wait_sec: float,
    token: str | None,
) -> Path:
    """下载单个 parquet 文件，失败时在 worker 内重试。"""
    last_error: Exception | None = None
    for attempt in range(1, per_file_retries + 2):
        try:
            downloaded_path = hf_hub_download(
                repo_id=repo_id,
                filename=target.repo_path,
                repo_type="dataset",
                revision=revision,
                local_dir=dest_dir,
                force_download=False,
                local_files_only=False,
                token=token,
            )
            return Path(downloaded_path)
        except Exception as exc:  # noqa: BLE001 - 需要把网络/文件错误完整上抛给上层记录
            last_error = exc
            if attempt > per_file_retries:
                break
            sleep_sec = retry_wait_sec * attempt
            print(
                f"  [retry] {target.repo_path} 第 {attempt}/{per_file_retries + 1} 次失败：{exc}，"
                f"{sleep_sec:.1f}s 后重试"
            )
            time.sleep(sleep_sec)

    assert last_error is not None
    raise last_error


def _should_skip_target(dest_dir: Path, target: DownloadTarget, skip_keys: set[str]) -> bool:
    """判断是否跳过目标文件。"""
    if target.repo_path in skip_keys or target.file_name in skip_keys:
        return True
    return _is_local_copy_complete(dest_dir, target)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download MatSynth parquet shards from HuggingFace.")
    parser.add_argument("--repo-id", default=DEFAULT_REPO_ID, help="数据集仓库 ID")
    parser.add_argument("--revision", default=DEFAULT_REVISION, help="分支或 commit")
    parser.add_argument("--dest-dir", default=DEFAULT_DEST_DIR, help="本地保存目录")
    parser.add_argument("--file-prefix", default=DEFAULT_FILE_PREFIX, help="只下载匹配前缀的文件")
    parser.add_argument("--file-suffix", default=DEFAULT_FILE_SUFFIX, help="只下载匹配后缀的文件")
    parser.add_argument(
        "--skip",
        nargs="*",
        default=DEFAULT_SKIP_FILES,
        help="额外跳过的文件名或相对路径，默认跳过前两个 train 分片",
    )
    parser.add_argument("--launch-interval-sec", type=float, default=5.0, help="每隔多少秒启动一个新下载任务")
    parser.add_argument("--max-workers", type=int, default=16, help="同时最多允许多少个下载线程")
    parser.add_argument("--per-file-retries", type=int, default=3, help="单个文件失败后的重试次数")
    parser.add_argument("--retry-wait-sec", type=float, default=5.0, help="单个文件重试前等待秒数")
    parser.add_argument(
        "--token",
        default=None,
        help="可选 HuggingFace token。公开仓库不需要登录；遇到限流或私有资源时再提供。",
    )
    args = parser.parse_args()

    dest_dir = Path(args.dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    skip_keys = _normalize_skip_keys(args.skip)

    print(f"[INFO] 枚举仓库文件：{args.repo_id}@{args.revision}")
    targets = _iter_targets(
        repo_id=args.repo_id,
        revision=args.revision,
        file_prefix=args.file_prefix,
        file_suffix=args.file_suffix,
    )
    print(f"[INFO] 找到 {len(targets)} 个候选文件")

    pending_targets: list[DownloadTarget] = []
    skipped_targets = 0
    for target in targets:
        if _should_skip_target(dest_dir, target, skip_keys):
            skipped_targets += 1
            print(f"[SKIP] {target.repo_path}")
            continue
        pending_targets.append(target)

    total_bytes = sum(target.size_bytes or 0 for target in pending_targets)
    print(f"[INFO] 待下载 {len(pending_targets)} 个文件，约 {total_bytes / (1024 * 1024 * 1024):.2f} GiB")
    print(f"[INFO] 同时最多 {args.max_workers} 个线程，每 {args.launch_interval_sec:.1f}s 启动 1 个任务")

    if not pending_targets:
        print("[DONE] 没有需要下载的文件")
        return

    next_launch_time = time.monotonic()
    submitted_count = 0
    completed_count = 0
    failed_count = 0
    in_flight: dict[Future[Path], DownloadTarget] = {}

    with ThreadPoolExecutor(max_workers=args.max_workers) as executor:
        while submitted_count < len(pending_targets) or in_flight:
            now = time.monotonic()
            can_launch = (
                submitted_count < len(pending_targets)
                and len(in_flight) < args.max_workers
                and now >= next_launch_time
            )
            if can_launch:
                target = pending_targets[submitted_count]
                print(
                    f"[START] {submitted_count + 1}/{len(pending_targets)} "
                    f"{target.repo_path} ({_format_size(target.size_bytes)})"
                )
                future = executor.submit(
                    _download_one,
                    args.repo_id,
                    args.revision,
                    dest_dir,
                    target,
                    args.per_file_retries,
                    args.retry_wait_sec,
                    args.token,
                )
                in_flight[future] = target
                submitted_count += 1
                next_launch_time = now + args.launch_interval_sec
                continue

            if in_flight:
                wait_timeout = 0.5
                if submitted_count < len(pending_targets):
                    wait_timeout = min(wait_timeout, max(0.1, next_launch_time - now))
                done, _ = wait(in_flight.keys(), timeout=wait_timeout, return_when=FIRST_COMPLETED)
                for future in done:
                    target = in_flight.pop(future)
                    try:
                        saved_path = future.result()
                        print(f"[DONE] {target.repo_path} -> {saved_path}")
                        completed_count += 1
                    except Exception as exc:  # noqa: BLE001 - 记录单文件失败即可继续
                        print(f"[FAIL] {target.repo_path}: {exc}")
                        failed_count += 1
                continue

            sleep_sec = max(0.1, next_launch_time - now)
            time.sleep(sleep_sec)

    print(
        f"[SUMMARY] completed={completed_count} failed={failed_count} "
        f"skipped={skipped_targets} dest={dest_dir.resolve()}"
    )


if __name__ == "__main__":
    main()

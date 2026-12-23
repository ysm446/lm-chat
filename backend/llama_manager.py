from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib import request as urllib_request
from urllib.error import URLError
import zipfile

from .paths import llama_paths_path

logger = logging.getLogger(__name__)

# llama_paths.json は環境側（マシン固有: 絶対 exe/model パス・PID）。ライブラリ切り替えでは不変。
_PATHS_FILE = llama_paths_path()
_INSTALL_ROOT = Path(__file__).resolve().parent.parent / "runtime" / "llama_cpp" / "versions"
_GITHUB_RELEASES_URL = "https://api.github.com/repos/ggml-org/llama.cpp/releases"
_GITHUB_LATEST_RELEASE_URL = f"{_GITHUB_RELEASES_URL}/latest"
_NIGHTLY_TAG_ASSET = "nightly-tag.txt"
LLAMA_SERVER_BASE_URL = os.environ.get("LLAMA_SERVER_BASE_URL", "http://127.0.0.1:8080")

_RUNTIME_VARIANTS = {
    "win-cpu-x64": {
        "label": "CPU llama.cpp (Windows)",
        "description": "CPU-only llama.cpp server",
        "required": ("llama-", "bin-win-cpu", "x64", ".zip"),
        "excluded": ("cudart",),
    },
    "win-cuda12-x64": {
        "label": "CUDA 12 llama.cpp (Windows)",
        "description": "NVIDIA CUDA 12 accelerated llama.cpp server",
        "required": ("llama-", "bin-win", "cuda-12", "x64", ".zip"),
        "excluded": ("cudart",),
        "runtime_required": ("cudart-llama", "bin-win", "cuda-12", "x64", ".zip"),
    },
    "win-cuda13-x64": {
        "label": "CUDA 13 llama.cpp (Windows)",
        "description": "NVIDIA CUDA 13 accelerated llama.cpp server",
        "required": ("llama-", "bin-win", "cuda-13", "x64", ".zip"),
        "excluded": ("cudart",),
        "runtime_required": ("cudart-llama", "bin-win", "cuda-13", "x64", ".zip"),
    },
    "win-vulkan-x64": {
        "label": "Vulkan llama.cpp (Windows)",
        "description": "Vulkan accelerated llama.cpp server",
        "required": ("llama-", "bin-win", "vulkan", "x64", ".zip"),
        "excluded": ("cudart",),
    },
}


def get_llama_paths() -> dict:
    if _PATHS_FILE.exists():
        try:
            # PowerShell Out-File may emit a UTF-8 BOM on Windows.
            return json.loads(_PATHS_FILE.read_text("utf-8-sig"))
        except Exception as exc:
            logger.warning("Failed to read llama_paths.json: %s", exc)
    return {}


_RECENT_MODELS_MAX = 20


def _push_recent(recent: object, model_path: str) -> list[str]:
    """最近使ったモデルの履歴（新しい順・重複なし）に model_path を先頭追加する。"""
    items = [str(x) for x in recent if isinstance(x, str) and x] if isinstance(recent, list) else []
    key = str(Path(model_path).resolve())
    items = [x for x in items if str(Path(x).resolve()) != key]
    return [model_path, *items][:_RECENT_MODELS_MAX]


def get_recent_model_paths() -> list[str]:
    """最近使ったモデルの絶対パス一覧（新しい順）。"""
    recent = get_llama_paths().get("recent_model_paths")
    return [x for x in recent if isinstance(x, str) and x] if isinstance(recent, list) else []


def _save_llama_paths(paths: dict) -> None:
    _PATHS_FILE.parent.mkdir(parents=True, exist_ok=True)
    _PATHS_FILE.write_text(json.dumps(paths, indent=2, ensure_ascii=False), "utf-8")


def _github_get(url: str, accept: str = "application/vnd.github+json") -> bytes:
    req = urllib_request.Request(url, headers={"Accept": accept, "User-Agent": "lm-chat"})
    try:
        with urllib_request.urlopen(req, timeout=20) as resp:
            return resp.read()
    except URLError as exc:
        raise ValueError(f"Failed to fetch llama.cpp release info: {exc}") from exc


def _github_json(url: str) -> dict | list:
    try:
        return json.loads(_github_get(url).decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse llama.cpp release info: {exc}") from exc


def _has_binary_assets(release: dict) -> bool:
    for asset in release.get("assets") or []:
        name = str(asset.get("name", "")).lower()
        if name.startswith("llama-") and name.endswith(".zip"):
            return True
    return False


def _release_from_nightly_pointer(release: dict) -> dict | None:
    """安定版リリースの nightly-tag.txt が指すビルド版（bXXXXX）リリースを取得する。"""
    pointer = next(
        (a for a in release.get("assets") or [] if str(a.get("name", "")).lower() == _NIGHTLY_TAG_ASSET),
        None,
    )
    url = pointer.get("browser_download_url") if pointer else None
    if not url:
        return None
    try:
        tag = _github_get(url, accept="application/octet-stream")[:128].decode("utf-8", "replace").strip()
        if not re.fullmatch(r"[\w.\-]+", tag):
            logger.warning("Unexpected content in %s: %r", _NIGHTLY_TAG_ASSET, tag)
            return None
        build = _github_json(f"{_GITHUB_RELEASES_URL}/tags/{tag}")
    except ValueError as exc:
        logger.warning("Failed to follow %s: %s", _NIGHTLY_TAG_ASSET, exc)
        return None
    return build if isinstance(build, dict) and _has_binary_assets(build) else None


def _fetch_latest_release() -> dict:
    """バイナリ zip を持つ最新リリースを返す。

    llama.cpp は安定版（vX.Y.Z）を latest にし、バイナリはビルド版（bXXXXX・prerelease）に
    置く体系になった。安定版にはビルド版タグを書いた nightly-tag.txt しか付かないため、
    latest にバイナリが無ければそのポインタを辿り、それも駄目なら一覧から最新のビルド版を探す。
    """
    latest = _github_json(_GITHUB_LATEST_RELEASE_URL)
    if not isinstance(latest, dict):
        raise ValueError("Failed to fetch llama.cpp release info: unexpected response")
    if _has_binary_assets(latest):
        return latest

    build = _release_from_nightly_pointer(latest)
    if build:
        return build

    releases = _github_json(f"{_GITHUB_RELEASES_URL}?per_page=30")
    for release in releases if isinstance(releases, list) else []:
        if isinstance(release, dict) and not release.get("draft") and _has_binary_assets(release):
            return release
    raise ValueError("No llama.cpp release with downloadable binaries was found")


def _asset_matches(asset: dict, required: tuple[str, ...], excluded: tuple[str, ...] = ()) -> bool:
    name = str(asset.get("name", "")).lower()
    return all(part in name for part in required) and not any(part in name for part in excluded)


def _find_asset(assets: list[dict], required: tuple[str, ...], excluded: tuple[str, ...] = ()) -> dict | None:
    matches = [asset for asset in assets if _asset_matches(asset, required, excluded)]
    if not matches:
        return None
    return sorted(matches, key=lambda asset: str(asset.get("name", "")))[0]


def _format_asset(asset: dict | None) -> dict | None:
    if not asset:
        return None
    return {
        "name": asset.get("name", ""),
        "size_bytes": asset.get("size", 0),
        "download_url": asset.get("browser_download_url", ""),
    }


def get_llama_runtime_info() -> dict:
    release = _fetch_latest_release()
    assets = release.get("assets") or []
    paths = get_llama_paths()
    installed_variant = paths.get("llama_runtime_variant", "")
    installed_tag = paths.get("llama_runtime_tag", "")

    variants = []
    for key, spec in _RUNTIME_VARIANTS.items():
        binary_asset = _find_asset(assets, spec["required"], spec.get("excluded", ()))
        runtime_asset = None
        runtime_required = spec.get("runtime_required")
        if runtime_required:
            runtime_asset = _find_asset(assets, runtime_required)
        variants.append({
            "id": key,
            "label": spec["label"],
            "description": spec["description"],
            "available": bool(binary_asset),
            "installed": installed_variant == key and installed_tag == release.get("tag_name", ""),
            "binary_asset": _format_asset(binary_asset),
            "runtime_asset": _format_asset(runtime_asset),
        })

    return {
        "tag": release.get("tag_name", ""),
        "name": release.get("name", ""),
        "html_url": release.get("html_url", ""),
        "installed_tag": installed_tag,
        "installed_variant": installed_variant,
        "llama_exe": paths.get("llama_exe", ""),
        "variants": variants,
    }


def _download_asset(asset: dict, dest: Path) -> None:
    url = asset.get("browser_download_url")
    if not url:
        raise ValueError(f"Download URL was not found for {asset.get('name', 'asset')}")
    req = urllib_request.Request(url, headers={"User-Agent": "lm-chat"})
    with urllib_request.urlopen(req, timeout=60) as resp:
        with dest.open("wb") as handle:
            shutil.copyfileobj(resp, handle)


def _extract_zip_safe(archive_path: Path, dest_dir: Path) -> None:
    with zipfile.ZipFile(archive_path) as archive:
        dest_resolved = dest_dir.resolve()
        for member in archive.infolist():
            target = (dest_dir / member.filename).resolve()
            if dest_resolved != target and dest_resolved not in target.parents:
                raise ValueError(f"Unsafe path in archive: {member.filename}")
        archive.extractall(dest_dir)


def _find_llama_server_exe(root: Path) -> Path | None:
    names = ("llama-server.exe",) if sys.platform == "win32" else ("llama-server",)
    for name in names:
        matches = list(root.rglob(name))
        if matches:
            return matches[0]
    return None


def install_llama_runtime(variant: str, include_runtime: bool = False) -> dict:
    if variant not in _RUNTIME_VARIANTS:
        raise ValueError(f"Unsupported llama runtime variant: {variant}")

    release = _fetch_latest_release()
    tag = release.get("tag_name") or "latest"
    assets = release.get("assets") or []
    spec = _RUNTIME_VARIANTS[variant]
    binary_asset = _find_asset(assets, spec["required"], spec.get("excluded", ()))
    if not binary_asset:
        raise ValueError(f"No llama.cpp release asset found for {spec['label']}")

    runtime_asset = None
    runtime_required = spec.get("runtime_required")
    if include_runtime and runtime_required:
        runtime_asset = _find_asset(assets, runtime_required)

    install_dir = _INSTALL_ROOT / f"{tag}-{variant}"
    temp_dir = _INSTALL_ROOT / f".tmp-{tag}-{variant}"
    archive_dir = temp_dir / "archives"

    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)

    try:
        binary_zip = archive_dir / str(binary_asset["name"])
        logger.info("Downloading llama.cpp runtime asset: %s", binary_asset["name"])
        _download_asset(binary_asset, binary_zip)
        _extract_zip_safe(binary_zip, temp_dir)

        if runtime_asset:
            runtime_zip = archive_dir / str(runtime_asset["name"])
            logger.info("Downloading llama.cpp runtime dependency asset: %s", runtime_asset["name"])
            _download_asset(runtime_asset, runtime_zip)
            _extract_zip_safe(runtime_zip, temp_dir)

        shutil.rmtree(archive_dir, ignore_errors=True)
        exe = _find_llama_server_exe(temp_dir)
        if not exe:
            raise ValueError("Downloaded llama.cpp archive did not contain llama-server")

        if install_dir.exists():
            current_exe = Path(get_llama_paths().get("llama_exe", ""))
            try:
                if current_exe.resolve().is_relative_to(install_dir.resolve()):
                    _kill_running()
                    time.sleep(1)
            except (OSError, ValueError):
                pass
            shutil.rmtree(install_dir)
        temp_dir.replace(install_dir)
        final_exe = install_dir / exe.relative_to(temp_dir)

        paths = get_llama_paths()
        paths["llama_exe"] = str(final_exe)
        paths["llama_runtime_variant"] = variant
        paths["llama_runtime_tag"] = tag
        paths["llama_runtime_label"] = spec["label"]
        _save_llama_paths(paths)

        return {
            "status": "installed",
            "tag": tag,
            "variant": variant,
            "label": spec["label"],
            "llama_exe": str(final_exe),
        }
    except Exception:
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise


def _is_current_runtime(directory: Path, exe: str) -> bool:
    if not exe:
        return False
    try:
        return Path(exe).resolve().is_relative_to(directory.resolve())
    except (OSError, ValueError):
        return False


def _installed_runtime_dirs() -> list[Path]:
    # "." 始まりはインストール途中（.tmp-）の作業フォルダ
    if not _INSTALL_ROOT.is_dir():
        return []
    return [entry for entry in _INSTALL_ROOT.iterdir() if entry.is_dir() and not entry.name.startswith(".")]


def _describe_runtime_dir(directory: Path, current_exe: str) -> dict:
    name = directory.name
    variant = next((key for key in _RUNTIME_VARIANTS if name.endswith(f"-{key}")), "")
    return {
        "id": name,
        "tag": name[: -len(variant) - 1] if variant else name,
        "variant": variant,
        "label": _RUNTIME_VARIANTS[variant]["label"] if variant else "",
        "size_bytes": sum(f.stat().st_size for f in directory.rglob("*") if f.is_file()),
        "in_use": _is_current_runtime(directory, current_exe),
    }


def list_installed_runtimes() -> list[dict]:
    """ダウンロード済みの llama.cpp 一覧（ビルド番号の新しい順）。"""
    current_exe = get_llama_paths().get("llama_exe", "")
    items = [_describe_runtime_dir(entry, current_exe) for entry in _installed_runtime_dirs()]

    def sort_key(item: dict) -> tuple[int, str]:
        match = re.match(r"b(\d+)", item["tag"])
        return (int(match.group(1)) if match else 0, item["id"])

    return sorted(items, key=sort_key, reverse=True)


def delete_installed_runtime(runtime_id: str) -> None:
    """ダウンロード済みの llama.cpp を 1 つ削除する。

    存在しなければ LookupError、使用中なら RuntimeError。
    """
    # 実在するフォルダ名との照合に限定し、任意パスの削除を防ぐ
    target = next((entry for entry in _installed_runtime_dirs() if entry.name == runtime_id), None)
    if target is None:
        raise LookupError(f"指定された llama.cpp が見つかりません: {runtime_id}")
    if _is_current_runtime(target, get_llama_paths().get("llama_exe", "")):
        raise RuntimeError("現在使用中の llama.cpp は削除できません")

    # 先に実行ファイルだけを消す。更新前の版でサーバーが動作中だと Windows ではここで失敗するため、
    # 一部のファイルだけ消えた壊れた状態にならない。
    try:
        exe = _find_llama_server_exe(target)
        if exe:
            exe.unlink()
    except OSError as exc:
        raise RuntimeError(
            "ファイルが使用中のため削除できません。モデルをイジェクトしてから再試行してください"
        ) from exc
    try:
        shutil.rmtree(target)
    except OSError as exc:
        logger.warning("Failed to fully remove %s: %s", target, exc)
        raise RuntimeError("一部のファイルを削除できませんでした。もう一度削除してください") from exc


def _get_tracked_pid(paths: dict | None = None) -> int | None:
    current = paths if paths is not None else get_llama_paths()
    raw_pid = current.get("llama_server_pid")
    try:
        pid = int(raw_pid)
    except (TypeError, ValueError):
        return None
    return pid if pid > 0 else None


def is_ready() -> bool:
    try:
        with urllib_request.urlopen(f"{LLAMA_SERVER_BASE_URL}/health", timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def _pid_is_llama_server(pid: int) -> bool | None:
    """PID が llama-server のものか確認する。psutil がなく判定できない場合は None。"""
    try:
        import psutil
    except ImportError:
        return None
    try:
        name = psutil.Process(pid).name()
    except psutil.NoSuchProcess:
        return False
    except Exception:
        return None
    return "llama-server" in name.lower()


def _kill_running() -> None:
    paths = get_llama_paths()
    tracked_pid = _get_tracked_pid(paths)

    if tracked_pid:
        # PID が OS に再利用されている場合に無関係なプロセスを殺さないよう、名前を検証する
        verdict = _pid_is_llama_server(tracked_pid)
        if verdict is False:
            logger.info("Tracked PID %s is not llama-server anymore; clearing stale PID.", tracked_pid)
            paths["llama_server_pid"] = None
            _save_llama_paths(paths)
        elif sys.platform == "win32":
            result = subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(tracked_pid)],
                capture_output=True,
                text=True,
            )
            logger.info("taskkill /PID result: %s %s", result.returncode, result.stdout.strip())
            # 失敗時(既に終了している等)も stale PID を残さない
            paths["llama_server_pid"] = None
            _save_llama_paths(paths)
            if result.returncode == 0:
                return
        else:
            try:
                os.kill(tracked_pid, 9)
                logger.info("Killed tracked llama-server PID %s", tracked_pid)
                paths["llama_server_pid"] = None
                _save_llama_paths(paths)
                return
            except OSError:
                logger.warning("Tracked llama-server PID %s was not running", tracked_pid)
                paths["llama_server_pid"] = None
                _save_llama_paths(paths)

    if is_ready():
        logger.warning(
            "A llama-server is already responding at %s, but this app has no tracked PID. "
            "Skipping global termination to avoid affecting another app.",
            LLAMA_SERVER_BASE_URL,
        )
        return

    logger.info("No tracked llama-server PID found; nothing to kill.")


def get_model_props() -> dict:
    """Fetch model metadata from llama-server /props."""
    try:
        with urllib_request.urlopen(f"{LLAMA_SERVER_BASE_URL}/props", timeout=2) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return {}


def get_llama_server_version(paths: dict | None = None, props: dict | None = None) -> str:
    current = paths if paths is not None else get_llama_paths()
    metadata = props if props is not None else {}

    for key in ("version", "build", "build_number"):
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, int):
            return str(value)

    exe = current.get("llama_exe", "")
    if not exe:
        return ""

    parent_name = Path(exe).parent.name
    match = re.search(r"(b\d{3,})", parent_name, re.IGNORECASE)
    return match.group(1) if match else ""


def switch_model(model_path: str, ctx_size: int = 32768, n_gpu_layers: int = -1) -> None:
    paths = get_llama_paths()
    exe = paths.get("llama_exe", "")

    if not exe or not Path(exe).exists():
        raise ValueError(f"llama-server was not found: {exe}")
    if not Path(model_path).exists():
        raise ValueError(f"Model file was not found: {model_path}")

    model_dir = Path(model_path).parent
    mmproj_candidates = [candidate for candidate in model_dir.glob("*.gguf") if "mmproj" in candidate.name.lower()]
    effective_mmproj = str(mmproj_candidates[0]) if mmproj_candidates else ""
    llama_port = LLAMA_SERVER_BASE_URL.rsplit(":", 1)[-1]

    logger.info("Stopping tracked llama-server before model switch...")
    _kill_running()
    time.sleep(2)

    cmd = [
        exe,
        "--model", model_path,
        "--host", "127.0.0.1",
        "--port", llama_port,
        "--ctx-size", str(ctx_size),
        "--n-gpu-layers", str(n_gpu_layers),
        "--flash-attn", "on",
        "--parallel", "1",
    ]
    if effective_mmproj:
        cmd += ["--mmproj", effective_mmproj]

    logger.info("Starting llama-server for %s on %s", Path(model_path).name, LLAMA_SERVER_BASE_URL)
    kwargs: dict = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "stdin": subprocess.DEVNULL}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

    proc = subprocess.Popen(cmd, **kwargs)

    llama_logger = logging.getLogger("llama_server")
    for stream, level in ((proc.stdout, logging.DEBUG), (proc.stderr, logging.INFO)):
        def _drain(s=stream, lv=level):
            for raw in s:
                line = raw.decode("utf-8", errors="replace").rstrip()
                if line:
                    llama_logger.log(lv, line)
        threading.Thread(target=_drain, daemon=True).start()
    time.sleep(1)
    if proc.poll() is not None:
        raise ValueError(
            f"llama-server failed to start on {LLAMA_SERVER_BASE_URL}. "
            "Port conflict or another startup error is likely."
        )

    paths["active_model_path"] = model_path
    paths["recent_model_paths"] = _push_recent(paths.get("recent_model_paths"), model_path)
    paths["mmproj_path"] = effective_mmproj
    paths["llama_server_pid"] = proc.pid
    paths["llama_server_base_url"] = LLAMA_SERVER_BASE_URL
    _save_llama_paths(paths)


def eject_model() -> None:
    """Stop llama-server and release the loaded model."""
    logger.info("Ejecting model by stopping tracked llama-server...")
    _kill_running()
    paths = get_llama_paths()
    paths["active_model_path"] = ""
    paths["llama_server_pid"] = None
    _save_llama_paths(paths)
    logger.info("Model ejected.")

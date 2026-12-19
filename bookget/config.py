# Configuration management for Guji Resource Manager

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict
import json


def user_config_path() -> Path:
    """Where the windowed app keeps user-editable settings."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "bookget" / "config.json"


def load_user_storage_root(config: "Config") -> bool:
    """Apply the GUI's saved output directory. GUJI_OUTPUT_DIR always wins."""
    if os.environ.get("GUJI_OUTPUT_DIR"):
        return False
    path = user_config_path()
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        # GO+ and Python+ intentionally use the same per-user config file.
        # download_dir is GO+'s key; storage.output_root is our older key.
        # Prefer download_dir so a choice made in GO+ applies here too.
        raw = (data.get("download_dir") or (data.get("storage") or {}).get("output_root")
               or data.get("output_root"))
        if raw:
            config.storage.output_root = Path(raw).expanduser()
            return True
    except (OSError, ValueError, TypeError):
        pass
    return False


def save_user_storage_root(output_root: Path) -> Path:
    """Persist the GUI's default save directory without clobbering other keys."""
    path = user_config_path()
    data = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, ValueError):
            data = {}
    data["version"] = 1
    data["download_dir"] = str(output_root)
    storage = data.get("storage") if isinstance(data.get("storage"), dict) else {}
    storage["output_root"] = str(output_root)
    data["storage"] = storage
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)
    return path


@dataclass
class DownloadConfig:
    """Configuration for download behavior."""
    concurrent_downloads: int = 4
    retry_attempts: int = 3
    retry_delay: float = 1.0
    timeout: float = 30.0
    request_delay: float = 0.5  # delay between API requests (rate limiting)
    min_image_size: int = 1024  # minimum valid image size in bytes
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


@dataclass
class StorageConfig:
    """Configuration for storage paths."""
    output_root: Path = field(default_factory=lambda: Path("./downloads"))
    cache_dir: Path = field(default_factory=lambda: Path("./.cache"))
    temp_dir: Path = field(default_factory=lambda: Path("./.temp"))

    def __post_init__(self):
        self.output_root = Path(self.output_root)
        self.cache_dir = Path(self.cache_dir)
        self.temp_dir = Path(self.temp_dir)


@dataclass
class Config:
    """Main configuration for Guji Resource Manager."""
    download: DownloadConfig = field(default_factory=DownloadConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    debug: bool = False

    # HTTP headers for requests
    default_headers: Dict[str, str] = field(default_factory=lambda: {
        "Accept": "application/json, text/html, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    })

    @classmethod
    def from_file(cls, path: Path) -> "Config":
        """Load configuration from JSON file."""
        if not path.exists():
            return cls()

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        kwargs = dict(
            download=DownloadConfig(**data.get("download", {})),
            storage=StorageConfig(**data.get("storage", {})),
            debug=data.get("debug", False),
        )
        if "default_headers" in data:
            kwargs["default_headers"] = data["default_headers"]
        return cls(**kwargs)

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        config = cls()

        if output := os.environ.get("GUJI_OUTPUT_DIR"):
            config.storage.output_root = Path(output)

        if concurrent := os.environ.get("GUJI_CONCURRENT_DOWNLOADS"):
            config.download.concurrent_downloads = int(concurrent)

        if os.environ.get("GUJI_DEBUG"):
            config.debug = True

        return config

    def ensure_dirs(self):
        """Create necessary directories."""
        self.storage.output_root.mkdir(parents=True, exist_ok=True)
        self.storage.cache_dir.mkdir(parents=True, exist_ok=True)
        self.storage.temp_dir.mkdir(parents=True, exist_ok=True)

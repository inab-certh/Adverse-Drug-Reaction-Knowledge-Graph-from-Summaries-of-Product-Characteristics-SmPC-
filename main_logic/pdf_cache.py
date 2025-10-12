import hashlib
import pathlib
from typing import List

from config import CACHE_DIR

# Ensure the cache directory exists at import time so subsequent calls do not fail
CACHE_DIR.mkdir(exist_ok=True)


def get_pdf_cache_path(pdf_path: pathlib.Path) -> pathlib.Path:
    """
    Generate a unique cache file path for a cropped PDF.

    The cache key is derived from:
      - original filename
      - file size (bytes)
      - file last modification time (mtime)

    This ensures the cache invalidates automatically if the source PDF changes.

    Parameters
    ----------
    pdf_path : pathlib.Path
        Path to the source PDF.

    Returns
    -------
    pathlib.Path
        Destination path inside CACHE_DIR for the cached cropped PDF.
    """
    stat = pdf_path.stat()
    file_info = f"{pdf_path.name}_{stat.st_size}_{stat.st_mtime}"
    file_hash = hashlib.md5(file_info.encode()).hexdigest()[:8]
    cache_filename = f"{pdf_path.stem}_section4.8_{file_hash}.pdf"
    return CACHE_DIR / cache_filename


def cache_stats():
    """
    Print cache statistics.

    Shows:
      - cache directory path
      - number of cached PDF files
      - total size in MB
      - up to the first 10 cached files with their sizes
    """
    if not CACHE_DIR.exists():
        print("No cache directory found.")
        return

    cache_files = list(CACHE_DIR.glob("*.pdf"))
    total_size = sum(f.stat().st_size for f in cache_files)

    print("\nCACHE STATISTICS")
    print(f"Directory: {CACHE_DIR}")
    print(f"Files: {len(cache_files)}")
    print(f"Total size: {total_size / (1024*1024):.1f} MB")

    if cache_files:
        print("\nCached files (first 10):")
        for f in cache_files[:10]:
            size_mb = f.stat().st_size / (1024*1024)
            print(f"  - {f.name} ({size_mb:.1f} MB)")

        if len(cache_files) > 10:
            print(f"  ... and {len(cache_files) - 10} more files")


def clear_cache(confirm: bool = False):
    """
    Delete all cropped PDF files from the cache directory.

    Parameters
    ----------
    confirm : bool
        Safety switch. Set to True to actually delete files.
        If False, the function will only print an instruction message.
    """
    if not confirm:
        print("Use clear_cache(confirm=True) to confirm deletion.")
        return

    if not CACHE_DIR.exists():
        print("No cache directory to clear.")
        return

    cache_files = list(CACHE_DIR.glob("*.pdf"))
    for f in cache_files:
        f.unlink()

    print(f"Cache cleared: {len(cache_files)} files removed.")

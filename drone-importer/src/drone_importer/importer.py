"""
Main importer script for drone images.

Usage:
    uv run python -m drone_importer.importer /path/to/images

Or import and use programmatically:
    from drone_importer import import_images_from_directory
"""

import argparse
import sys
from pathlib import Path
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from .utils.exif import parse_image_metadata, parse_dji_xmp_metadata
from .utils.database import DatabaseConfig, init_database, insert_drone_image


def import_single_image(
    image_path: Path,
    config: DatabaseConfig,
    verbose: bool = False
) -> tuple[bool, str]:
    """
    Import a single image to the database.
    
    Returns:
        Tuple of (success, message)
    """
    try:
        # Parse metadata
        metadata = parse_image_metadata(image_path)
        
        # Try to get DJI-specific metadata
        dji_data = parse_dji_xmp_metadata(image_path)
        if dji_data and verbose:
            print(f"  DJI metadata: {dji_data}")
        
        # Read image data
        image_data = image_path.read_bytes()
        
        # Insert into database
        row_id = insert_drone_image(metadata, image_data, config)
        
        gps_info = ""
        if metadata.gps:
            gps_info = f" @ ({metadata.gps.latitude:.6f}, {metadata.gps.longitude:.6f})"
        
        return True, f"✓ {image_path.name} -> id={row_id}{gps_info}"
    
    except Exception as e:
        return False, f"✗ {image_path.name}: {e}"


def import_images_from_directory(
    directory: Path,
    config: Optional[DatabaseConfig] = None,
    extensions: tuple[str, ...] = (".jpg", ".jpeg", ".JPG", ".JPEG"),
    parallel: bool = True,
    max_workers: int = 4,
    verbose: bool = False,
) -> tuple[int, int]:
    """
    Import all images from a directory to the PostGIS database.
    
    Args:
        directory: Path to directory containing images
        config: Database configuration
        extensions: File extensions to process
        parallel: Whether to use parallel processing
        max_workers: Number of parallel workers
        verbose: Print detailed output
        
    Returns:
        Tuple of (success_count, failure_count)
    """
    if config is None:
        config = DatabaseConfig()
    
    directory = Path(directory)
    if not directory.exists():
        raise ValueError(f"Directory does not exist: {directory}")
    
    # Find all images
    images = []
    for ext in extensions:
        images.extend(directory.glob(f"*{ext}"))
    
    images = sorted(images)
    
    if not images:
        print(f"No images found in {directory}")
        return 0, 0
    
    print(f"Found {len(images)} images in {directory}")
    
    success_count = 0
    failure_count = 0
    
    if parallel:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(import_single_image, img, config, verbose): img
                for img in images
            }
            
            for future in as_completed(futures):
                success, message = future.result()
                print(message)
                if success:
                    success_count += 1
                else:
                    failure_count += 1
    else:
        for image_path in images:
            success, message = import_single_image(image_path, config, verbose)
            print(message)
            if success:
                success_count += 1
            else:
                failure_count += 1
    
    print(f"\nImport complete: {success_count} succeeded, {failure_count} failed")
    return success_count, failure_count


def main():
    parser = argparse.ArgumentParser(
        description="Import drone images with GPS EXIF data to PostGIS"
    )
    parser.add_argument(
        "directory",
        type=Path,
        help="Directory containing drone images"
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize the database tables before importing"
    )
    parser.add_argument(
        "--host",
        default="localhost",
        help="Database host (default: localhost)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5432,
        help="Database port (default: 5432)"
    )
    parser.add_argument(
        "--database",
        default="drone_map",
        help="Database name (default: drone_map)"
    )
    parser.add_argument(
        "--user",
        default="drone",
        help="Database user (default: drone)"
    )
    parser.add_argument(
        "--password",
        default="drone",
        help="Database password (default: drone)"
    )
    parser.add_argument(
        "--no-parallel",
        action="store_true",
        help="Disable parallel processing"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Number of parallel workers (default: 4)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output"
    )
    
    args = parser.parse_args()
    
    config = DatabaseConfig(
        host=args.host,
        port=args.port,
        database=args.database,
        user=args.user,
        password=args.password,
    )
    
    if args.init_db:
        print("Initializing database...")
        init_database(config)
    
    success, failed = import_images_from_directory(
        args.directory,
        config=config,
        parallel=not args.no_parallel,
        max_workers=args.workers,
        verbose=args.verbose,
    )
    
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()


# Drone Image Importer

Import DJI drone images with GPS EXIF data to PostGIS.

## Installation

```bash
cd drone-importer
uv sync
```

## Usage

### Initialize Database

First, make sure PostGIS is running (via docker-compose from root):

```bash
docker compose up -d
```

Then initialize the database schema:

```bash
uv run python -m drone_importer.importer --init-db /path/to/images
```

### Import Images

```bash
# Basic import
uv run python -m drone_importer.importer ../data/test_church_100

# With verbose output
uv run python -m drone_importer.importer -v ../data/test_church_100

# Using the script entry point
uv run drone-import ../data/test_church_100
```

### Options

```
usage: importer.py [-h] [--init-db] [--host HOST] [--port PORT]
                   [--database DATABASE] [--user USER] [--password PASSWORD]
                   [--no-parallel] [--workers WORKERS] [-v]
                   directory

Import drone images with GPS EXIF data to PostGIS

positional arguments:
  directory            Directory containing drone images

optional arguments:
  --init-db            Initialize the database tables before importing
  --host HOST          Database host (default: localhost)
  --port PORT          Database port (default: 5432)
  --database DATABASE  Database name (default: drone_map)
  --user USER          Database user (default: drone)
  --password PASSWORD  Database password (default: drone)
  --no-parallel        Disable parallel processing
  --workers WORKERS    Number of parallel workers (default: 4)
  -v, --verbose        Verbose output
```

## Programmatic Usage

```python
from drone_importer import (
    parse_image_metadata,
    parse_dji_xmp_metadata,
    init_database,
    insert_drone_image,
    DatabaseConfig,
)

# Parse image metadata
metadata = parse_image_metadata("path/to/image.jpg")
print(f"GPS: {metadata.gps}")
print(f"Size: {metadata.width}x{metadata.height}")

# Parse DJI-specific XMP data
dji_data = parse_dji_xmp_metadata("path/to/image.jpg")
print(f"Gimbal pitch: {dji_data.get('GimbalPitchDegree')}")

# Insert to database
config = DatabaseConfig()
init_database(config)

with open("path/to/image.jpg", "rb") as f:
    image_data = f.read()
    
row_id = insert_drone_image(metadata, image_data, config)
print(f"Inserted as ID: {row_id}")
```

## Database Schema

The importer creates a `drone_images` table with:

| Column | Type | Description |
|--------|------|-------------|
| id | SERIAL | Primary key |
| filename | TEXT | Original filename |
| file_hash | TEXT | SHA-256 hash (unique) |
| format | TEXT | Image format (jpg, etc.) |
| byte_size | INTEGER | File size in bytes |
| width | INTEGER | Image width in pixels |
| height | INTEGER | Image height in pixels |
| location | GEOMETRY(POINTZ) | PostGIS point with lat/lon/alt |
| latitude | DOUBLE PRECISION | Latitude in degrees |
| longitude | DOUBLE PRECISION | Longitude in degrees |
| altitude | DOUBLE PRECISION | Altitude in meters |
| camera_make | TEXT | Camera manufacturer |
| camera_model | TEXT | Camera model |
| capture_datetime | TIMESTAMP | When photo was taken |
| image_data | BYTEA | Raw JPEG data |
| created_at | TIMESTAMPTZ | Import timestamp |
| updated_at | TIMESTAMPTZ | Last update timestamp |


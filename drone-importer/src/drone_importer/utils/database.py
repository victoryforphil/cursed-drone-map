"""
Database utilities for PostGIS connection and operations.
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
import asyncpg
import psycopg2
from psycopg2.extras import execute_values

from .exif import ImageMetadata, GPSCoordinates


def parse_exif_datetime(dt_str: Optional[str]) -> Optional[datetime]:
    """
    Parse EXIF datetime format (YYYY:MM:DD HH:MM:SS) to Python datetime.
    
    EXIF uses colons in the date portion, which PostgreSQL doesn't accept.
    """
    if not dt_str:
        return None
    try:
        # EXIF format: "2025:09:19 17:26:16"
        return datetime.strptime(dt_str, "%Y:%m:%d %H:%M:%S")
    except ValueError:
        # Try standard format as fallback
        try:
            return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None


@dataclass
class DatabaseConfig:
    """PostGIS database configuration."""
    host: str = "localhost"
    port: int = 5432
    database: str = "drone_map"
    user: str = "drone"
    password: str = "drone"
    
    @property
    def connection_string(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"
    
    @property
    def dsn(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "user": self.user,
            "password": self.password,
        }


# SQL to create the drone_images table
CREATE_IMAGES_TABLE_SQL = """
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS drone_images (
    id SERIAL PRIMARY KEY,
    
    -- File metadata
    filename TEXT NOT NULL,
    file_hash TEXT UNIQUE NOT NULL,
    format TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    
    -- Geographic data (PostGIS geometry)
    location GEOMETRY(POINTZ, 4326),
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    altitude DOUBLE PRECISION,
    
    -- Camera/capture metadata
    camera_make TEXT,
    camera_model TEXT,
    capture_datetime TIMESTAMP,
    
    -- Image blob
    image_data BYTEA,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create spatial index for efficient geographic queries
CREATE INDEX IF NOT EXISTS idx_drone_images_location 
    ON drone_images USING GIST (location);

-- Create index on file hash for deduplication
CREATE INDEX IF NOT EXISTS idx_drone_images_hash 
    ON drone_images (file_hash);
"""


def init_database(config: Optional[DatabaseConfig] = None) -> None:
    """
    Initialize the database with required tables and extensions.
    
    Args:
        config: Database configuration. Uses defaults if not provided.
    """
    if config is None:
        config = DatabaseConfig()
    
    conn = psycopg2.connect(**config.dsn)
    conn.autocommit = True
    
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_IMAGES_TABLE_SQL)
        print("✓ Database initialized successfully")
    finally:
        conn.close()


def insert_drone_image(
    metadata: ImageMetadata,
    image_data: bytes,
    config: Optional[DatabaseConfig] = None
) -> int:
    """
    Insert a drone image into the database.
    
    Args:
        metadata: Parsed image metadata
        image_data: Raw JPEG bytes
        config: Database configuration
        
    Returns:
        The ID of the inserted row
    """
    if config is None:
        config = DatabaseConfig()
    
    conn = psycopg2.connect(**config.dsn)
    
    try:
        with conn.cursor() as cur:
            # Build the location geometry if GPS data is available
            location_wkt = None
            latitude = None
            longitude = None
            altitude = None
            
            if metadata.gps:
                latitude = metadata.gps.latitude
                longitude = metadata.gps.longitude
                altitude = metadata.gps.altitude
                location_wkt = metadata.gps.to_wkt_point()
            
            # Parse EXIF datetime format
            capture_dt = parse_exif_datetime(metadata.capture_datetime)
            
            cur.execute("""
                INSERT INTO drone_images (
                    filename, file_hash, format, byte_size, width, height,
                    location, latitude, longitude, altitude,
                    camera_make, camera_model, capture_datetime,
                    image_data
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    ST_GeomFromText(%s, 4326), %s, %s, %s,
                    %s, %s, %s,
                    %s
                )
                ON CONFLICT (file_hash) DO UPDATE SET
                    updated_at = CURRENT_TIMESTAMP
                RETURNING id
            """, (
                metadata.filepath.name,
                metadata.file_hash,
                metadata.format,
                metadata.byte_size,
                metadata.width,
                metadata.height,
                location_wkt,
                latitude,
                longitude,
                altitude,
                metadata.camera_make,
                metadata.camera_model,
                capture_dt,
                psycopg2.Binary(image_data),
            ))
            
            row_id = cur.fetchone()[0]
            conn.commit()
            return row_id
    finally:
        conn.close()


async def insert_drone_image_async(
    metadata: ImageMetadata,
    image_data: bytes,
    config: Optional[DatabaseConfig] = None
) -> int:
    """
    Insert a drone image into the database asynchronously.
    
    Args:
        metadata: Parsed image metadata
        image_data: Raw JPEG bytes
        config: Database configuration
        
    Returns:
        The ID of the inserted row
    """
    if config is None:
        config = DatabaseConfig()
    
    conn = await asyncpg.connect(config.connection_string)
    
    try:
        # Build the location geometry if GPS data is available
        location_wkt = None
        latitude = None
        longitude = None
        altitude = None
        
        if metadata.gps:
            latitude = metadata.gps.latitude
            longitude = metadata.gps.longitude
            altitude = metadata.gps.altitude
            location_wkt = metadata.gps.to_wkt_point()
        
        # Parse EXIF datetime format
        capture_dt = parse_exif_datetime(metadata.capture_datetime)
        
        row_id = await conn.fetchval("""
            INSERT INTO drone_images (
                filename, file_hash, format, byte_size, width, height,
                location, latitude, longitude, altitude,
                camera_make, camera_model, capture_datetime,
                image_data
            ) VALUES (
                $1, $2, $3, $4, $5, $6,
                ST_GeomFromText($7, 4326), $8, $9, $10,
                $11, $12, $13,
                $14
            )
            ON CONFLICT (file_hash) DO UPDATE SET
                updated_at = CURRENT_TIMESTAMP
            RETURNING id
        """,
            metadata.filepath.name,
            metadata.file_hash,
            metadata.format,
            metadata.byte_size,
            metadata.width,
            metadata.height,
            location_wkt,
            latitude,
            longitude,
            altitude,
            metadata.camera_make,
            metadata.camera_model,
            capture_dt,
            image_data,
        )
        
        return row_id
    finally:
        await conn.close()


def get_all_images_with_location(config: Optional[DatabaseConfig] = None) -> list[dict]:
    """
    Fetch all images that have GPS coordinates.
    
    Returns a list of dicts with id, filename, latitude, longitude, altitude.
    """
    if config is None:
        config = DatabaseConfig()
    
    conn = psycopg2.connect(**config.dsn)
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 
                    id, filename, latitude, longitude, altitude,
                    width, height, byte_size, format,
                    camera_make, camera_model, capture_datetime
                FROM drone_images
                WHERE location IS NOT NULL
                ORDER BY id
            """)
            
            columns = [
                'id', 'filename', 'latitude', 'longitude', 'altitude',
                'width', 'height', 'byte_size', 'format',
                'camera_make', 'camera_model', 'capture_datetime'
            ]
            
            return [dict(zip(columns, row)) for row in cur.fetchall()]
    finally:
        conn.close()


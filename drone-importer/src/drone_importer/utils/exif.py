"""
EXIF and DJI metadata parsing utilities for drone images.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
import hashlib


@dataclass
class GPSCoordinates:
    """GPS coordinates with latitude, longitude, and optional altitude."""
    latitude: float
    longitude: float
    altitude: Optional[float] = None

    def to_wkt_point(self) -> str:
        """Convert to WKT POINT format for PostGIS."""
        if self.altitude is not None:
            return f"POINT Z({self.longitude} {self.latitude} {self.altitude})"
        return f"POINT({self.longitude} {self.latitude})"


@dataclass
class ImageMetadata:
    """Complete metadata extracted from a drone image."""
    filepath: Path
    width: int
    height: int
    byte_size: int
    file_hash: str
    format: str
    gps: Optional[GPSCoordinates] = None
    
    # DJI-specific metadata
    camera_make: Optional[str] = None
    camera_model: Optional[str] = None
    capture_datetime: Optional[str] = None
    gimbal_pitch: Optional[float] = None
    gimbal_yaw: Optional[float] = None
    gimbal_roll: Optional[float] = None
    flight_altitude: Optional[float] = None


def _get_exif_data(image: Image.Image) -> dict:
    """Extract raw EXIF data from an image."""
    exif = image._getexif()
    if not exif:
        return {}
    
    exif_data = {}
    for tag_id, value in exif.items():
        tag = TAGS.get(tag_id, tag_id)
        exif_data[tag] = value
    return exif_data


def _parse_gps_info(gps_info: dict) -> Optional[GPSCoordinates]:
    """Parse GPS info from EXIF data into coordinates."""
    if not gps_info:
        return None
    
    # Decode GPS tags
    gps_data = {}
    for tag_id, value in gps_info.items():
        tag = GPSTAGS.get(tag_id, tag_id)
        gps_data[tag] = value
    
    try:
        # Extract latitude
        lat = gps_data.get("GPSLatitude")
        lat_ref = gps_data.get("GPSLatitudeRef", "N")
        
        # Extract longitude
        lon = gps_data.get("GPSLongitude")
        lon_ref = gps_data.get("GPSLongitudeRef", "E")
        
        if not lat or not lon:
            return None
        
        # Convert to decimal degrees
        latitude = _dms_to_decimal(lat)
        if lat_ref == "S":
            latitude = -latitude
            
        longitude = _dms_to_decimal(lon)
        if lon_ref == "W":
            longitude = -longitude
        
        # Extract altitude if available
        altitude = None
        if "GPSAltitude" in gps_data:
            alt = gps_data["GPSAltitude"]
            altitude = float(alt) if not hasattr(alt, 'numerator') else alt.numerator / alt.denominator
            if gps_data.get("GPSAltitudeRef", 0) == 1:  # Below sea level
                altitude = -altitude
        
        return GPSCoordinates(
            latitude=latitude,
            longitude=longitude,
            altitude=altitude
        )
    except (KeyError, TypeError, ZeroDivisionError):
        return None


def _dms_to_decimal(dms) -> float:
    """Convert degrees, minutes, seconds to decimal degrees."""
    degrees = float(dms[0]) if not hasattr(dms[0], 'numerator') else dms[0].numerator / dms[0].denominator
    minutes = float(dms[1]) if not hasattr(dms[1], 'numerator') else dms[1].numerator / dms[1].denominator
    seconds = float(dms[2]) if not hasattr(dms[2], 'numerator') else dms[2].numerator / dms[2].denominator
    return degrees + (minutes / 60.0) + (seconds / 3600.0)


def compute_file_hash(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def parse_image_metadata(filepath: Path) -> ImageMetadata:
    """
    Parse complete metadata from a drone image.
    
    Args:
        filepath: Path to the image file
        
    Returns:
        ImageMetadata with all extracted information
    """
    filepath = Path(filepath)
    
    with Image.open(filepath) as img:
        width, height = img.size
        img_format = img.format or filepath.suffix.lstrip(".").upper()
        
        exif_data = _get_exif_data(img)
        
        # Parse GPS data
        gps_info = exif_data.get("GPSInfo", {})
        gps = _parse_gps_info(gps_info)
        
        # Get file stats
        byte_size = filepath.stat().st_size
        file_hash = compute_file_hash(filepath)
        
        # Extract camera info
        camera_make = exif_data.get("Make")
        camera_model = exif_data.get("Model")
        capture_datetime = exif_data.get("DateTimeOriginal") or exif_data.get("DateTime")
        
        return ImageMetadata(
            filepath=filepath,
            width=width,
            height=height,
            byte_size=byte_size,
            file_hash=file_hash,
            format=img_format.lower(),
            gps=gps,
            camera_make=camera_make,
            camera_model=camera_model,
            capture_datetime=capture_datetime,
        )


def parse_dji_xmp_metadata(filepath: Path) -> dict:
    """
    Parse DJI-specific XMP metadata from drone images.
    
    DJI embeds additional flight data in XMP format including:
    - Gimbal orientation (pitch, yaw, roll)
    - Relative altitude
    - Flight speed
    - etc.
    
    Returns a dict with DJI-specific metadata.
    """
    import re
    
    filepath = Path(filepath)
    dji_data = {}
    
    # Read raw file bytes to find XMP data
    with open(filepath, "rb") as f:
        content = f.read()
    
    # Look for DJI XMP namespace data
    xmp_patterns = {
        "RelativeAltitude": r'drone-dji:RelativeAltitude="([^"]+)"',
        "GimbalRollDegree": r'drone-dji:GimbalRollDegree="([^"]+)"',
        "GimbalYawDegree": r'drone-dji:GimbalYawDegree="([^"]+)"',
        "GimbalPitchDegree": r'drone-dji:GimbalPitchDegree="([^"]+)"',
        "FlightRollDegree": r'drone-dji:FlightRollDegree="([^"]+)"',
        "FlightYawDegree": r'drone-dji:FlightYawDegree="([^"]+)"',
        "FlightPitchDegree": r'drone-dji:FlightPitchDegree="([^"]+)"',
        "FlightXSpeed": r'drone-dji:FlightXSpeed="([^"]+)"',
        "FlightYSpeed": r'drone-dji:FlightYSpeed="([^"]+)"',
        "FlightZSpeed": r'drone-dji:FlightZSpeed="([^"]+)"',
    }
    
    content_str = content.decode("latin-1", errors="ignore")
    
    for key, pattern in xmp_patterns.items():
        match = re.search(pattern, content_str)
        if match:
            try:
                dji_data[key] = float(match.group(1))
            except ValueError:
                dji_data[key] = match.group(1)
    
    return dji_data


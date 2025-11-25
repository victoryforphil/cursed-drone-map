# GIS Viewer

A Next.js + MapBox viewer for drone images stored in PostGIS.

## Features

- 🗺️ Satellite map view with MapBox
- 📍 Interactive markers showing image capture locations
- 🖼️ Image preview panel with metadata
- 📊 Stats bar showing image counts and storage

## Setup

### 1. Install Dependencies

```bash
cd gis-viewer
npm install
```

### 2. Configure Environment

Copy the example environment file and add your MapBox token:

```bash
cp env.example .env.local
```

Edit `.env.local` and add your MapBox access token:
- Get one at: https://account.mapbox.com/access-tokens/

```env
NEXT_PUBLIC_MAPBOX_TOKEN=pk.your_token_here
```

### 3. Start PostGIS

From the project root:

```bash
docker compose up -d
```

### 4. Import Images

Use the drone-importer to add images to the database:

```bash
cd ../drone-importer
uv run python -m drone_importer.importer --init-db ../data/test_church_100
```

### 5. Run Development Server

```bash
npm run dev
```

Visit http://localhost:3000

## Tech Stack

- **Next.js 15** - React framework with App Router
- **TypeScript** - Type safety
- **Tailwind CSS v4** - Styling
- **shadcn/ui** - UI components
- **MapBox GL** - Interactive maps
- **PostGIS** - Spatial database

## API Routes

### `GET /api/images`

Returns all images with GPS coordinates and stats.

```json
{
  "images": [
    {
      "id": 1,
      "filename": "0001.jpg",
      "latitude": 37.123456,
      "longitude": -122.123456,
      "altitude": 50.0,
      "width": 4000,
      "height": 3000,
      "byte_size": 5242880,
      "format": "jpeg"
    }
  ],
  "stats": {
    "total": 100,
    "with_gps": 98,
    "total_bytes": 524288000
  }
}
```

### `GET /api/images/[id]`

Returns metadata for a single image.

### `GET /api/images/[id]?data=true`

Returns the raw JPEG image data.

"use client";

import { useEffect, useState, useCallback } from "react";
import { MapView } from "@/components/MapView";
import { ImagePanel } from "@/components/ImagePanel";
import { StatsBar } from "@/components/StatsBar";
import type { DroneImage } from "@/lib/db";

interface ApiResponse {
  images: DroneImage[];
  stats: {
    total: number;
    with_gps: number;
    total_bytes: number;
  };
}

export default function Home() {
  const [images, setImages] = useState<DroneImage[]>([]);
  const [stats, setStats] = useState({ total: 0, with_gps: 0, total_bytes: 0 });
  const [selectedImage, setSelectedImage] = useState<DroneImage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchImages() {
      try {
        const response = await fetch("/api/images");
        if (!response.ok) throw new Error("Failed to fetch images");
        const data: ApiResponse = await response.json();
        setImages(data.images);
        setStats(data.stats);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unknown error");
      } finally {
        setLoading(false);
      }
    }

    fetchImages();
  }, []);

  const handleImageSelect = useCallback((image: DroneImage) => {
    setSelectedImage(image);
  }, []);

  const handleClosePanel = useCallback(() => {
    setSelectedImage(null);
  }, []);

  return (
    <main className="h-screen flex flex-col bg-zinc-950 text-white">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-4 bg-zinc-900 border-b border-zinc-800">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center">
            <svg
              className="w-5 h-5 text-white"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M9 20l-5.447-2.724A1 1 0 013 16.382V5.618a1 1 0 011.447-.894L9 7m0 13l6-3m-6 3V7m6 10l4.553 2.276A1 1 0 0021 18.382V7.618a1 1 0 00-.553-.894L15 4m0 13V4m0 0L9 7"
              />
            </svg>
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight font-mono">
              GIS VIEWER
            </h1>
            <p className="text-xs text-zinc-500">Drone Image Explorer</p>
          </div>
        </div>
      </header>

      {/* Stats Bar */}
      <StatsBar
        total={stats.total}
        withGps={stats.with_gps}
        totalBytes={stats.total_bytes}
      />

      {/* Map Container */}
      <div className="flex-1 relative">
        {loading ? (
          <div className="absolute inset-0 flex items-center justify-center bg-zinc-900">
            <div className="flex flex-col items-center gap-3">
              <div className="w-10 h-10 border-4 border-cyan-500 border-t-transparent rounded-full animate-spin" />
              <p className="text-zinc-400 text-sm">Loading images...</p>
            </div>
          </div>
        ) : error ? (
          <div className="absolute inset-0 flex items-center justify-center bg-zinc-900">
            <div className="text-center">
              <p className="text-red-400 mb-2">Error loading images</p>
              <p className="text-zinc-500 text-sm">{error}</p>
            </div>
          </div>
        ) : (
          <>
            <MapView
              images={images}
              onImageSelect={handleImageSelect}
              selectedImageId={selectedImage?.id}
            />
            <ImagePanel image={selectedImage} onClose={handleClosePanel} />
          </>
        )}
      </div>
    </main>
  );
}

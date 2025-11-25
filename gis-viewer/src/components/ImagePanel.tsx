"use client";

import { useState } from "react";
import { X, MapPin, Camera, Calendar, HardDrive, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { DroneImage } from "@/lib/db";

interface ImagePanelProps {
  image: DroneImage | null;
  onClose: () => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ImagePanel({ image, onClose }: ImagePanelProps) {
  const [imageLoading, setImageLoading] = useState(true);

  if (!image) return null;

  return (
    <Card className="absolute right-4 top-4 w-[520px] z-50 bg-zinc-900/95 border-zinc-700 backdrop-blur-sm shadow-2xl">
      <CardHeader className="pb-3 flex flex-row items-center justify-between">
        <CardTitle className="text-xl text-zinc-100 font-mono truncate flex-1">
          {image.filename}
        </CardTitle>
        <Button
          variant="ghost"
          size="icon"
          onClick={onClose}
          className="text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 h-9 w-9"
        >
          <X className="h-5 w-5" />
        </Button>
      </CardHeader>
      <CardContent className="space-y-5">
        {/* Image Preview - Larger */}
        <div className="relative aspect-[4/3] bg-zinc-800 rounded-lg overflow-hidden">
          {imageLoading && (
            <div className="absolute inset-0 flex items-center justify-center">
              <Loader2 className="h-8 w-8 text-zinc-500 animate-spin" />
            </div>
          )}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            key={image.id}
            src={`/api/images/${image.id}?data=true`}
            alt={image.filename}
            className={`absolute inset-0 w-full h-full object-cover transition-opacity duration-300 ${
              imageLoading ? "opacity-0" : "opacity-100"
            }`}
            onLoad={() => setImageLoading(false)}
            onError={() => setImageLoading(false)}
          />
        </div>

        {/* Metadata Grid */}
        <div className="grid grid-cols-2 gap-4 text-sm">
          {/* GPS Coordinates */}
          <div className="col-span-2 flex items-center gap-2 text-cyan-400">
            <MapPin className="h-5 w-5" />
            <span className="font-mono text-base">
              {image.latitude?.toFixed(6)}, {image.longitude?.toFixed(6)}
            </span>
          </div>

          {/* Altitude */}
          {image.altitude && (
            <div className="text-zinc-400">
              <span className="text-zinc-500">Altitude:</span>{" "}
              <span className="text-zinc-200 text-base">{image.altitude.toFixed(1)}m</span>
            </div>
          )}

          {/* Dimensions */}
          <div className="text-zinc-400">
            <span className="text-zinc-500">Resolution:</span>{" "}
            <span className="text-zinc-200 text-base">
              {image.width} × {image.height}
            </span>
          </div>

          {/* File Size */}
          <div className="flex items-center gap-2 text-zinc-400">
            <HardDrive className="h-4 w-4" />
            <span className="text-zinc-200 text-base">{formatBytes(image.byte_size)}</span>
          </div>

          {/* Camera */}
          {(image.camera_make || image.camera_model) && (
            <div className="flex items-center gap-2 text-zinc-400">
              <Camera className="h-4 w-4" />
              <span className="text-zinc-200 text-base truncate">
                {image.camera_make} {image.camera_model}
              </span>
            </div>
          )}

          {/* Capture Time */}
          {image.capture_datetime && (
            <div className="col-span-2 flex items-center gap-2 text-zinc-400">
              <Calendar className="h-4 w-4" />
              <span className="text-zinc-200 text-base">{image.capture_datetime}</span>
            </div>
          )}
        </div>

        {/* Format Badge */}
        <div className="flex justify-end">
          <span className="px-3 py-1 bg-zinc-800 text-zinc-400 rounded text-sm font-mono uppercase">
            {image.format}
          </span>
        </div>
      </CardContent>
    </Card>
  );
}

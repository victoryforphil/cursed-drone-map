"use client";

import { Images, MapPin, HardDrive } from "lucide-react";

interface StatsBarProps {
  total: number;
  withGps: number;
  totalBytes: number;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function StatsBar({ total, withGps, totalBytes }: StatsBarProps) {
  return (
    <div className="flex items-center gap-6 px-6 py-3 bg-zinc-900/80 backdrop-blur-sm border-b border-zinc-800">
      <div className="flex items-center gap-2 text-zinc-300">
        <Images className="h-4 w-4 text-cyan-500" />
        <span className="font-mono">{total}</span>
        <span className="text-zinc-500 text-sm">images</span>
      </div>
      
      <div className="flex items-center gap-2 text-zinc-300">
        <MapPin className="h-4 w-4 text-emerald-500" />
        <span className="font-mono">{withGps}</span>
        <span className="text-zinc-500 text-sm">with GPS</span>
      </div>
      
      <div className="flex items-center gap-2 text-zinc-300">
        <HardDrive className="h-4 w-4 text-amber-500" />
        <span className="font-mono">{formatBytes(totalBytes)}</span>
        <span className="text-zinc-500 text-sm">total</span>
      </div>
    </div>
  );
}


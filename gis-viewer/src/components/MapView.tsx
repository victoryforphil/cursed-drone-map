"use client";

import { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import type { DroneImage } from "@/lib/db";

interface MapViewProps {
  images: DroneImage[];
  onImageSelect?: (image: DroneImage) => void;
  selectedImageId?: number | null;
}

// Batch size for progressive loading
const LOAD_BATCH_SIZE = 10;
const LOAD_DELAY_MS = 100;

export function MapView({
  images,
  onImageSelect,
  selectedImageId,
}: MapViewProps) {
  const mapContainer = useRef<HTMLDivElement>(null);
  const map = useRef<mapboxgl.Map | null>(null);
  const markersRef = useRef<Map<number, { marker: mapboxgl.Marker; inner: HTMLDivElement }>>(new Map());
  const [mapLoaded, setMapLoaded] = useState(false);
  const onImageSelectRef = useRef(onImageSelect);
  const loadingRef = useRef(false);
  
  // Keep callback ref updated
  useEffect(() => {
    onImageSelectRef.current = onImageSelect;
  }, [onImageSelect]);

  // Initialize map
  useEffect(() => {
    if (!mapContainer.current || map.current) return;

    mapboxgl.accessToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN || "";

    map.current = new mapboxgl.Map({
      container: mapContainer.current,
      style: "mapbox://styles/victoryforphil/cm5xshpj600eg01slhyzb1atu",
      center: [-122.4, 37.8],
      zoom: 12,
      pitch: 45,
    });

    map.current.addControl(new mapboxgl.NavigationControl(), "top-right");
    map.current.addControl(new mapboxgl.ScaleControl(), "bottom-left");

    map.current.on("load", () => {
      setMapLoaded(true);
    });

    return () => {
      map.current?.remove();
      map.current = null;
    };
  }, []);

  // Add markers progressively in batches
  useEffect(() => {
    if (!map.current || !mapLoaded || images.length === 0 || loadingRef.current) return;

    loadingRef.current = true;

    // Clear existing markers
    markersRef.current.forEach(({ marker }) => marker.remove());
    markersRef.current.clear();

    // Calculate bounds first
    const bounds = new mapboxgl.LngLatBounds();
    images.forEach((image) => {
      if (image.latitude && image.longitude) {
        bounds.extend([image.longitude, image.latitude]);
      }
    });

    // Fit map to bounds immediately
    if (!bounds.isEmpty() && map.current) {
      map.current.fitBounds(bounds, { padding: 80, maxZoom: 17 });
    }

    // Load markers in batches
    const loadBatch = (startIndex: number) => {
      if (!map.current) return;
      
      const endIndex = Math.min(startIndex + LOAD_BATCH_SIZE, images.length);
      
      for (let i = startIndex; i < endIndex; i++) {
        const image = images[i];
        if (!image.latitude || !image.longitude) continue;

        // Outer wrapper - Mapbox controls this for positioning
        const wrapper = document.createElement("div");
        wrapper.style.cssText = `
          width: 48px;
          height: 48px;
          cursor: pointer;
        `;

        // Inner element - we control this for visual effects
        const inner = document.createElement("div");
        inner.className = "drone-marker-inner";
        inner.style.cssText = `
          width: 100%;
          height: 100%;
          border: 1.5px solid rgba(255,255,255,0.9);
          border-radius: 4px;
          box-shadow: 0 1px 4px rgba(0,0,0,0.4), 0 0 0 1px rgba(0,0,0,0.1);
          transition: transform 0.15s ease-out, box-shadow 0.15s ease-out, border-color 0.15s;
          overflow: hidden;
          background: #18181b;
          transform-origin: center center;
          display: flex;
          align-items: center;
          justify-content: center;
        `;

        // Loading placeholder
        const placeholder = document.createElement("div");
        placeholder.style.cssText = `
          width: 16px;
          height: 16px;
          border: 2px solid #6b7280;
          border-top-color: #9ca3af;
          border-radius: 50%;
          animation: spin 1s linear infinite;
        `;
        inner.appendChild(placeholder);

        // Add keyframe animation for spinner
        if (!document.getElementById("marker-spinner-style")) {
          const style = document.createElement("style");
          style.id = "marker-spinner-style";
          style.textContent = `@keyframes spin { to { transform: rotate(360deg); } }`;
          document.head.appendChild(style);
        }

        wrapper.appendChild(inner);

        wrapper.addEventListener("mouseenter", () => {
          inner.style.transform = "scale(1.4)";
          inner.style.boxShadow = "0 4px 16px rgba(0,0,0,0.5), 0 0 0 1px rgba(255,255,255,0.2)";
          inner.style.zIndex = "100";
        });
        
        wrapper.addEventListener("mouseleave", () => {
          const isSelected = selectedImageId === image.id;
          if (!isSelected) {
            inner.style.transform = "scale(1)";
            inner.style.boxShadow = "0 1px 4px rgba(0,0,0,0.4), 0 0 0 1px rgba(0,0,0,0.1)";
            inner.style.zIndex = "1";
          }
        });

        wrapper.addEventListener("click", (e) => {
          e.stopPropagation();
          onImageSelectRef.current?.(image);
        });

        const marker = new mapboxgl.Marker({ element: wrapper, anchor: "center" })
          .setLngLat([image.longitude, image.latitude])
          .addTo(map.current!);

        markersRef.current.set(image.id, { marker, inner });

        // Lazy load the image after marker is added
        requestIdleCallback(() => {
          const img = document.createElement("img");
          img.src = `/api/images/${image.id}?data=true`;
          img.style.cssText = `
            width: 100%;
            height: 100%;
            object-fit: cover;
            pointer-events: none;
            opacity: 0;
            transition: opacity 0.3s;
          `;
          img.onload = () => {
            inner.innerHTML = "";
            inner.appendChild(img);
            requestAnimationFrame(() => {
              img.style.opacity = "1";
            });
          };
        }, { timeout: 2000 });
      }

      // Schedule next batch
      if (endIndex < images.length) {
        setTimeout(() => loadBatch(endIndex), LOAD_DELAY_MS);
      } else {
        loadingRef.current = false;
      }
    };

    // Start loading
    loadBatch(0);

    return () => {
      loadingRef.current = false;
    };
  }, [images, mapLoaded, selectedImageId]);

  // Highlight selected marker (separate effect)
  useEffect(() => {
    markersRef.current.forEach(({ inner }, id) => {
      if (id === selectedImageId) {
        inner.style.transform = "scale(1.5)";
        inner.style.borderColor = "#22d3ee";
        inner.style.boxShadow = "0 4px 20px rgba(34, 211, 238, 0.4), 0 0 0 1px rgba(34, 211, 238, 0.3)";
        inner.style.zIndex = "1000";
      } else {
        inner.style.transform = "scale(1)";
        inner.style.borderColor = "rgba(255,255,255,0.9)";
        inner.style.boxShadow = "0 1px 4px rgba(0,0,0,0.4), 0 0 0 1px rgba(0,0,0,0.1)";
        inner.style.zIndex = "1";
      }
    });
  }, [selectedImageId]);

  return (
    <div
      ref={mapContainer}
      className="w-full h-full rounded-lg overflow-hidden"
      style={{ minHeight: "400px" }}
    />
  );
}

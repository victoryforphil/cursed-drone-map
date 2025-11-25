import { NextResponse } from "next/server";
import { getAllImagesWithLocation, getImageStats } from "@/lib/db";

export async function GET() {
  try {
    const [images, stats] = await Promise.all([
      getAllImagesWithLocation(),
      getImageStats(),
    ]);

    return NextResponse.json({
      images,
      stats,
    });
  } catch (error) {
    console.error("Failed to fetch images:", error);
    return NextResponse.json(
      { error: "Failed to fetch images" },
      { status: 500 }
    );
  }
}


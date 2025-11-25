import { NextRequest, NextResponse } from "next/server";
import { getImageById, getImageData } from "@/lib/db";

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const imageId = parseInt(id, 10);

    if (isNaN(imageId)) {
      return NextResponse.json({ error: "Invalid image ID" }, { status: 400 });
    }

    // Check if requesting image data or metadata
    const { searchParams } = new URL(request.url);
    const wantData = searchParams.get("data") === "true";

    if (wantData) {
      const imageData = await getImageData(imageId);
      if (!imageData) {
        return NextResponse.json({ error: "Image not found" }, { status: 404 });
      }

      return new NextResponse(imageData, {
        headers: {
          "Content-Type": "image/jpeg",
          "Cache-Control": "public, max-age=31536000",
        },
      });
    }

    const image = await getImageById(imageId);
    if (!image) {
      return NextResponse.json({ error: "Image not found" }, { status: 404 });
    }

    return NextResponse.json(image);
  } catch (error) {
    console.error("Failed to fetch image:", error);
    return NextResponse.json(
      { error: "Failed to fetch image" },
      { status: 500 }
    );
  }
}


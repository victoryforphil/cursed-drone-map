import glob
import os
import torch
import numpy as np
from vggt.models.vggt import VGGT
from vggt.utils.load_fn import load_and_preprocess_images
from vggt.utils.pose_enc import pose_encoding_to_extri_intri


def predict_vggt_for_folder(image_folder: str, skip_n: int = 1) -> dict:
    """
    Run VGGT inference on images in a folder.
    
    Args:
        image_folder: Path to folder containing images
        skip_n: Use every nth image (1 = use all, 2 = use every other, etc.)
    
    Returns:
        dict with predictions ready for viser visualization
    """
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")
    
    # Determine dtype based on device
    if device == "cuda":
        dtype = torch.bfloat16 if torch.cuda.get_device_capability()[0] >= 8 else torch.float16
    else:
        dtype = torch.float32

    # Load image paths
    image_extensions = ['*.jpg', '*.JPG', '*.jpeg', '*.JPEG', '*.png', '*.PNG']
    image_paths = []
    for ext in image_extensions:
        image_paths.extend(glob.glob(os.path.join(image_folder, ext)))
    image_paths = sorted(image_paths)
    
    # Apply skip
    image_paths = image_paths[::skip_n]
    print(f"Found {len(image_paths)} images (after skipping every {skip_n})")
    
    if len(image_paths) == 0:
        raise ValueError(f"No images found in {image_folder}")

    # Initialize the model
    print("Loading VGGT model...")
    model = VGGT.from_pretrained("facebook/VGGT-1B").to(device)
    model.eval()

    # Load and preprocess images
    print("Preprocessing images...")
    images = load_and_preprocess_images(image_paths).to(device)
    print(f"Preprocessed images shape: {images.shape}")

    # Run inference
    print("Running inference...")
    with torch.no_grad():
        with torch.cuda.amp.autocast(dtype=dtype, enabled=(device == "cuda")):
            predictions = model(images)

    # Convert pose encoding to extrinsic and intrinsic matrices
    print("Converting pose encodings...")
    extrinsic, intrinsic = pose_encoding_to_extri_intri(
        predictions["pose_enc"], images.shape[-2:]
    )
    predictions["extrinsic"] = extrinsic
    predictions["intrinsic"] = intrinsic

    # Convert tensors to numpy and remove batch dimension
    print("Processing outputs...")
    for key in predictions.keys():
        if isinstance(predictions[key], torch.Tensor):
            predictions[key] = predictions[key].cpu().numpy().squeeze(0)

    return predictions

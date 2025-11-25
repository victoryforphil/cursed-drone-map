"""Rerun visualization for VGGT point cloud results."""

import numpy as np
import rerun as rr
import rerun.blueprint as rrb
from tqdm.auto import tqdm


def visualize_with_rerun(
    pred_dict: dict,
    conf_threshold: float = 25.0,
    use_point_map: bool = False,
    spawn: bool = True,
):
    """
    Visualize VGGT predictions using Rerun.
    
    Args:
        pred_dict: Predictions from VGGT model containing:
            - images: (S, 3, H, W) input images
            - world_points: (S, H, W, 3) predicted 3D points
            - world_points_conf: (S, H, W) confidence scores
            - depth: (S, H, W, 1) depth maps
            - depth_conf: (S, H, W) depth confidence
            - extrinsic: (S, 3, 4) camera extrinsics
            - intrinsic: (S, 3, 3) camera intrinsics
        conf_threshold: Percentage of low-confidence points to filter (0-100)
        use_point_map: Use world_points directly vs depth-based unprojection
        spawn: Whether to spawn the Rerun viewer
    """
    from vggt.utils.geometry import closed_form_inverse_se3, unproject_depth_map_to_point_map

    # Initialize Rerun
    rr.init("vggt_pointcloud", spawn=spawn)

    # Unpack predictions
    images = pred_dict["images"]  # (S, 3, H, W)
    world_points_map = pred_dict["world_points"]  # (S, H, W, 3)
    conf_map = pred_dict["world_points_conf"]  # (S, H, W)
    depth_map = pred_dict["depth"]  # (S, H, W, 1)
    depth_conf = pred_dict["depth_conf"]  # (S, H, W)
    extrinsics_cam = pred_dict["extrinsic"]  # (S, 3, 4)
    intrinsics_cam = pred_dict["intrinsic"]  # (S, 3, 3)

    S, _, H, W = images.shape

    # Choose point source
    if use_point_map:
        world_points = world_points_map
        conf = conf_map
        print("Using direct point map")
    else:
        world_points = unproject_depth_map_to_point_map(depth_map, extrinsics_cam, intrinsics_cam)
        conf = depth_conf
        print("Using depth-based unprojection")

    # Convert images from (S, 3, H, W) to (S, H, W, 3)
    colors = images.transpose(0, 2, 3, 1)

    # Compute camera-to-world transforms
    cam_to_world_mat = closed_form_inverse_se3(extrinsics_cam)  # (S, 4, 4)

    # Log the full point cloud (all frames combined)
    print("Logging combined point cloud...")
    points_all = world_points.reshape(-1, 3)
    colors_all = (colors.reshape(-1, 3) * 255).astype(np.uint8)
    conf_all = conf.reshape(-1)

    # Apply confidence threshold
    threshold_val = np.percentile(conf_all, conf_threshold)
    mask = (conf_all >= threshold_val) & (conf_all > 1e-5)

    rr.log(
        "world/points",
        rr.Points3D(
            positions=points_all[mask],
            colors=colors_all[mask],
            radii=0.002,
        ),
    )

    # Log per-frame data with timeline
    print("Logging per-frame data...")
    for frame_idx in tqdm(range(S), desc="Processing frames"):
        rr.set_time_sequence("frame", frame_idx)

        # Get camera transform for this frame
        cam2world = cam_to_world_mat[frame_idx]  # (4, 4)
        
        # Extract rotation and translation
        rotation_matrix = cam2world[:3, :3]
        translation = cam2world[:3, 3]

        # Log camera pose as a transform
        rr.log(
            f"world/cameras/camera_{frame_idx:03d}",
            rr.Transform3D(
                translation=translation,
                mat3x3=rotation_matrix,
            ),
        )

        # Log camera frustum/pinhole
        fx = intrinsics_cam[frame_idx, 0, 0]
        fy = intrinsics_cam[frame_idx, 1, 1]
        cx = intrinsics_cam[frame_idx, 0, 2]
        cy = intrinsics_cam[frame_idx, 1, 2]

        rr.log(
            f"world/cameras/camera_{frame_idx:03d}/image",
            rr.Pinhole(
                resolution=[W, H],
                focal_length=[fx, fy],
                principal_point=[cx, cy],
                camera_xyz=rr.ViewCoordinates.RDF,  # OpenCV convention
            ),
        )

        # Log the image for this camera
        img = (images[frame_idx].transpose(1, 2, 0) * 255).astype(np.uint8)
        rr.log(
            f"world/cameras/camera_{frame_idx:03d}/image/rgb",
            rr.Image(img),
        )

        # Log depth map
        depth = depth_map[frame_idx].squeeze(-1)
        rr.log(
            f"world/cameras/camera_{frame_idx:03d}/image/depth",
            rr.DepthImage(depth),
        )

        # Log confidence as a scalar for this frame
        avg_conf = np.mean(conf[frame_idx])
        rr.log("metrics/avg_confidence", rr.Scalar(avg_conf))

        # Log per-frame points
        frame_points = world_points[frame_idx].reshape(-1, 3)
        frame_colors = (colors[frame_idx].reshape(-1, 3) * 255).astype(np.uint8)
        frame_conf = conf[frame_idx].reshape(-1)
        
        frame_mask = (frame_conf >= threshold_val) & (frame_conf > 1e-5)
        
        rr.log(
            f"world/cameras/camera_{frame_idx:03d}/points",
            rr.Points3D(
                positions=frame_points[frame_mask],
                colors=frame_colors[frame_mask],
                radii=0.001,
            ),
        )

    # Set up a nice default blueprint
    blueprint = rrb.Blueprint(
        rrb.Horizontal(
            rrb.Spatial3DView(
                name="3D Scene",
                origin="world",
            ),
            rrb.Vertical(
                rrb.Spatial2DView(
                    name="Camera View",
                    origin="world/cameras",
                ),
                rrb.TimeSeriesView(
                    name="Confidence",
                    origin="metrics",
                ),
            ),
            column_shares=[2, 1],
        ),
    )
    rr.send_blueprint(blueprint)

    print("\n🎉 Rerun visualization complete!")
    print("Use the timeline to scrub through frames")
    print("Press Space to play/pause animation\n")


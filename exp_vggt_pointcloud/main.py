import argparse
import time
from typing import List

import numpy as np
import viser
import viser.transforms as viser_tf
from tqdm.auto import tqdm

from pointcloud.vggt import predict_vggt_for_folder


def visualize_pointcloud_viser(
    pred_dict: dict,
    port: int = 8080,
    init_conf_threshold: float = 50.0,
    use_point_map: bool = False,
):
    """
    Visualize predicted 3D points and camera poses with viser.
    
    Args:
        pred_dict: Predictions from VGGT model
        port: Port for viser server
        init_conf_threshold: Initial percentage of low-confidence points to filter
        use_point_map: Use world_points directly vs depth-based unprojection
    """
    from vggt.utils.geometry import closed_form_inverse_se3, unproject_depth_map_to_point_map

    print(f"Starting viser server on port {port}")
    server = viser.ViserServer(host="0.0.0.0", port=port)
    server.gui.configure_theme(titlebar_content=None, control_layout="collapsible")

    # Unpack predictions
    images = pred_dict["images"]  # (S, 3, H, W)
    world_points_map = pred_dict["world_points"]  # (S, H, W, 3)
    conf_map = pred_dict["world_points_conf"]  # (S, H, W)
    depth_map = pred_dict["depth"]  # (S, H, W, 1)
    depth_conf = pred_dict["depth_conf"]  # (S, H, W)
    extrinsics_cam = pred_dict["extrinsic"]  # (S, 3, 4)
    intrinsics_cam = pred_dict["intrinsic"]  # (S, 3, 3)

    # Choose point source
    if use_point_map:
        world_points = world_points_map
        conf = conf_map
    else:
        world_points = unproject_depth_map_to_point_map(depth_map, extrinsics_cam, intrinsics_cam)
        conf = depth_conf

    # Convert images from (S, 3, H, W) to (S, H, W, 3) for colors
    colors = images.transpose(0, 2, 3, 1)
    S, H, W, _ = world_points.shape

    # Flatten for point cloud
    points = world_points.reshape(-1, 3)
    colors_flat = (colors.reshape(-1, 3) * 255).astype(np.uint8)
    conf_flat = conf.reshape(-1)

    # Compute camera poses (world from camera)
    cam_to_world_mat = closed_form_inverse_se3(extrinsics_cam)
    cam_to_world = cam_to_world_mat[:, :3, :]

    # Center the scene
    scene_center = np.mean(points, axis=0)
    points_centered = points - scene_center
    cam_to_world[..., -1] -= scene_center

    # Frame indices for filtering
    frame_indices = np.repeat(np.arange(S), H * W)

    # GUI controls
    gui_show_frames = server.gui.add_checkbox("Show Cameras", initial_value=True)
    gui_points_conf = server.gui.add_slider(
        "Confidence Percent", min=0, max=100, step=0.1, initial_value=init_conf_threshold
    )
    gui_frame_selector = server.gui.add_dropdown(
        "Show Points from Frames", options=["All"] + [str(i) for i in range(S)], initial_value="All"
    )

    # Initial point cloud
    init_threshold_val = np.percentile(conf_flat, init_conf_threshold)
    init_conf_mask = (conf_flat >= init_threshold_val) & (conf_flat > 0.1)
    point_cloud = server.scene.add_point_cloud(
        name="viser_pcd",
        points=points_centered[init_conf_mask],
        colors=colors_flat[init_conf_mask],
        point_size=0.001,
        point_shape="circle",
    )

    frames: List[viser.FrameHandle] = []
    frustums: List[viser.CameraFrustumHandle] = []

    def visualize_frames(extrinsics: np.ndarray, images_: np.ndarray):
        for f in frames:
            f.remove()
        frames.clear()
        for fr in frustums:
            fr.remove()
        frustums.clear()

        def attach_callback(frustum: viser.CameraFrustumHandle, frame: viser.FrameHandle):
            @frustum.on_click
            def _(_):
                for client in server.get_clients().values():
                    client.camera.wxyz = frame.wxyz
                    client.camera.position = frame.position

        for img_id in tqdm(range(S), desc="Adding cameras"):
            cam2world_3x4 = extrinsics[img_id]
            T_world_camera = viser_tf.SE3.from_matrix(cam2world_3x4)

            frame_axis = server.scene.add_frame(
                f"frame_{img_id}",
                wxyz=T_world_camera.rotation().wxyz,
                position=T_world_camera.translation(),
                axes_length=0.05,
                axes_radius=0.002,
                origin_radius=0.002,
            )
            frames.append(frame_axis)

            img = images_[img_id]
            img = (img.transpose(1, 2, 0) * 255).astype(np.uint8)
            h, w = img.shape[:2]
            fy = 1.1 * h
            fov = 2 * np.arctan2(h / 2, fy)

            frustum_cam = server.scene.add_camera_frustum(
                f"frame_{img_id}/frustum", fov=fov, aspect=w / h, scale=0.05, image=img, line_width=1.0
            )
            frustums.append(frustum_cam)
            attach_callback(frustum_cam, frame_axis)

    def update_point_cloud():
        current_percentage = gui_points_conf.value
        threshold_val = np.percentile(conf_flat, current_percentage)
        conf_mask = (conf_flat >= threshold_val) & (conf_flat > 1e-5)

        if gui_frame_selector.value == "All":
            frame_mask = np.ones_like(conf_mask, dtype=bool)
        else:
            selected_idx = int(gui_frame_selector.value)
            frame_mask = frame_indices == selected_idx

        combined_mask = conf_mask & frame_mask
        point_cloud.points = points_centered[combined_mask]
        point_cloud.colors = colors_flat[combined_mask]

    @gui_points_conf.on_update
    def _(_):
        update_point_cloud()

    @gui_frame_selector.on_update
    def _(_):
        update_point_cloud()

    @gui_show_frames.on_update
    def _(_):
        for f in frames:
            f.visible = gui_show_frames.value
        for fr in frustums:
            fr.visible = gui_show_frames.value

    visualize_frames(cam_to_world, images)

    print(f"\n🎉 Viser running at http://localhost:{port}")
    print("Press Ctrl+C to exit\n")
    
    while True:
        time.sleep(0.01)


def main():
    parser = argparse.ArgumentParser(description="VGGT Point Cloud Viewer")
    parser.add_argument(
        "--image_folder",
        type=str,
        default="../data/test_church_100",
        help="Path to folder containing images",
    )
    parser.add_argument(
        "--skip_n",
        type=int,
        default=1,
        help="Use every nth image (1=all, 2=every other, etc.)",
    )
    parser.add_argument("--port", type=int, default=8080, help="Viser server port")
    parser.add_argument(
        "--conf_threshold",
        type=float,
        default=25.0,
        help="Initial confidence threshold percentage",
    )
    parser.add_argument(
        "--use_point_map",
        action="store_true",
        help="Use point map instead of depth-based points",
    )
    parser.add_argument(
        "--viz",
        type=str,
        choices=["viser", "rerun"],
        default="viser",
        help="Visualization backend: 'viser' (web-based) or 'rerun' (native app)",
    )
    args = parser.parse_args()

    # Run inference
    predictions = predict_vggt_for_folder(args.image_folder, skip_n=args.skip_n)

    # Visualize with chosen backend
    if args.viz == "rerun":
        from pointcloud.rerun_viz import visualize_with_rerun
        visualize_with_rerun(
            predictions,
            conf_threshold=args.conf_threshold,
            use_point_map=args.use_point_map,
        )
    else:
        visualize_pointcloud_viser(
            predictions,
            port=args.port,
            init_conf_threshold=args.conf_threshold,
            use_point_map=args.use_point_map,
        )


if __name__ == "__main__":
    main()

"""
Analysis Tools for Neural Style Transfer Experiments
Generate visualizations and analysis for the report
"""

import json
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')   # Use non-interactive backend
import numpy as np
from PIL import Image
import os
import glob

def plot_loss_curves(loss_data, output_path="loss_analysis.png"):
    """
    Plot loss curves in two stages: first 500 iterations and the rest.

    Args:
        loss_data: Dictionary with 'iteration', 'total_loss', 'content_loss', 'style_loss'
        output_path: Path to save the plot
    """
    iterations = np.array(loss_data['iteration'])
    total_loss = np.array(loss_data['total_loss'])
    content_loss = np.array(loss_data['content_loss'])
    style_loss = np.array(loss_data['style_loss'])

    # Split indices (split at iteration 500)
    split_val = 500
    mask_early = iterations <= split_val
    mask_late = iterations > split_val

    # Create figure: 3 rows (Total, Content, Style) x 2 columns (Early Stage, Late Stage)
    fig, axes = plt.subplots(3, 2, figsize=(16, 18))
    fig.suptitle('Loss Function Analysis: Initial Phase (0-500) vs. Convergence Phase (500+)',
                 fontsize=20, fontweight='bold', y=0.96)

    loss_types = [
        ('Total Loss', total_loss, 'b'),
        ('Content Loss', content_loss, 'g'),
        ('Style Loss', style_loss, 'r')
    ]

    for row, (name, data, color) in enumerate(loss_types):
        # --- Column 0: Early Stage (0-500) ---
        axes[row, 0].plot(iterations[mask_early], data[mask_early], f'{color}-', linewidth=2)
        axes[row, 0].set_title(f'{name} (Iterations 0-500)', fontsize=14, fontweight='bold')
        axes[row, 0].set_ylabel('Loss Value')
        axes[row, 0].grid(True, alpha=0.3, linestyle='--')

        # --- Column 1: Late Stage (500+) ---
        if np.any(mask_late):
            axes[row, 1].plot(iterations[mask_late], data[mask_late], f'{color}-', linewidth=2)
            axes[row, 1].set_title(f'{name} (Iterations 500+)', fontsize=14, fontweight='bold')
            # Adjust Y-axis to focus on the late stage scale
            y_min, y_max = data[mask_late].min(), data[mask_late].max()
            padding = (y_max - y_min) * 0.1
            axes[row, 1].set_ylim(y_min - padding, y_max + padding)
        else:
            axes[row, 1].text(0.5, 0.5, 'No data > 500 iterations',
                             ha='center', va='center', transform=axes[row, 1].transAxes)

        axes[row, 1].grid(True, alpha=0.3, linestyle='--')

        # X-axis label only for bottom row
        if row == 2:
            axes[row, 0].set_xlabel('Iteration')
            axes[row, 1].set_xlabel('Iteration')

    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Split-view loss curves saved to: {output_path}")
    plt.close()

    # Print convergence analysis
    print("\n=== Convergence Analysis ===")
    print(f"Initial Total Loss: {total_loss[0]:.2e}")
    print(f"Final Total Loss: {total_loss[-1]:.2e}")
    print(f"Loss Reduction: {(1 - total_loss[-1]/total_loss[0])*100:.2f}%")

    # Check last 10% for convergence
    last_10_percent = int(len(iterations) * 0.1)
    if last_10_percent > 0:
        recent_losses = total_loss[-last_10_percent:]
        loss_std = np.std(recent_losses)
        loss_mean = np.mean(recent_losses)
        variation = (loss_std / loss_mean) * 100 if loss_mean != 0 else 0
        print(f"Loss variation in last 10%: {variation:.2f}%")

        if variation < 5:
            print("Status: ✓ Converged (stable)")
        elif variation < 15:
            print("Status: ~ Nearly converged")
        else:
            print("Status: ✗ Still optimizing")
    else:
        print("Status: Not enough data for convergence analysis")

def create_iteration_gif(result_dir, output_gif="iteration_progress.gif", duration=1000/25):
    """
    Create animated GIF showing optimization progress

    Args:
        result_dir: Directory containing iteration images
        output_gif: Output GIF file path
        duration: Duration per frame in milliseconds
    """
    # Find iteration images and sort them numerically by the iteration number
    iteration_files = glob.glob(os.path.join(result_dir, "iteration_*.jpg"))
    iteration_files.sort(key=lambda x: int(os.path.basename(x).replace("iteration_", "").replace(".jpg", "")))

    if not iteration_files:
        print(f"✗ No iteration images found in {result_dir}")
        return

    print(f"Found {len(iteration_files)} iteration images")

    # Load images and add text labels
    frames = []
    for img_path in iteration_files:
        img = Image.open(img_path)
        # Extract iteration number from filename
        filename = os.path.basename(img_path)
        iter_num = filename.replace("iteration_", "").replace(".jpg", "")

        # Add text overlay (optional, requires PIL ImageDraw)
        frames.append(img)

    # Add final result
    final_path = os.path.join(result_dir, "final_result.jpg")
    if os.path.exists(final_path):
        frames.append(Image.open(final_path))

    # Save as GIF
    if frames:
        frames[0].save(
            output_gif,
            save_all=True,
            append_images=frames[1:],
            duration=duration,
            loop=0,
            optimize=False
        )
        print(f"✓ Animation saved to: {output_gif} ({len(frames)} frames)")

def create_weight_comparison(experiment_dirs, labels, output_path="weight_comparison.png"):
    """
    Create comparison grid of different weight configurations

    Args:
        experiment_dirs: List of result directories
        labels: List of labels for each experiment
        output_path: Output image path
    """
    n_exp = len(experiment_dirs)
    fig, axes = plt.subplots(1, n_exp + 2, figsize=(5*(n_exp+2), 5))

    # Show content image
    content_path = os.path.join(experiment_dirs[0], "content.jpg")
    if os.path.exists(content_path):
        img = Image.open(content_path)
        axes[0].imshow(img)
        axes[0].set_title('Content Image', fontsize=12, fontweight='bold')
        axes[0].axis('off')

    # Show style image
    style_path = os.path.join(experiment_dirs[0], "style.jpg")
    if os.path.exists(style_path):
        img = Image.open(style_path)
        axes[1].imshow(img)
        axes[1].set_title('Style Image', fontsize=12, fontweight='bold')
        axes[1].axis('off')

    # Show results with different weights
    for idx, (exp_dir, label) in enumerate(zip(experiment_dirs, labels)):
        result_path = os.path.join(exp_dir, "final_result.jpg")
        if os.path.exists(result_path):
            img = Image.open(result_path)
            axes[idx + 2].imshow(img)
            axes[idx + 2].set_title(label, fontsize=12, fontweight='bold')
            axes[idx + 2].axis('off')

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Weight comparison saved to: {output_path}")
    plt.close()

def create_progress_montage(result_dir, output_path="progress_montage.png"):
    """
    Create a montage showing progress at key iterations
    """
    iteration_files = sorted(glob.glob(os.path.join(result_dir, "iteration_*.jpg")))

    # Select key frames (first, middle points, last)
    if len(iteration_files) > 6:
        indices = [0, len(iteration_files)//5, 2*len(iteration_files)//5,
                  3*len(iteration_files)//5, 4*len(iteration_files)//5, -1]
        selected_files = [iteration_files[i] for i in indices]
    else:
        selected_files = iteration_files

    n_images = len(selected_files)
    fig, axes = plt.subplots(2, (n_images + 1) // 2, figsize=(20, 8))
    axes = axes.flatten()

    for idx, img_path in enumerate(selected_files):
        img = Image.open(img_path)
        axes[idx].imshow(img)

        # Extract iteration number
        filename = os.path.basename(img_path)
        iter_num = filename.replace("iteration_", "").replace(".jpg", "")
        axes[idx].set_title(f'Iteration {iter_num}', fontsize=11, fontweight='bold')
        axes[idx].axis('off')

    # Hide unused subplots
    for idx in range(n_images, len(axes)):
        axes[idx].axis('off')

    plt.suptitle('Optimization Progress Over Time', fontsize=14, fontweight='bold', y=0.98)
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Progress montage saved to: {output_path}")
    plt.close()

if __name__ == "__main__":
    import sys

    print("=" * 60)
    print("Neural Style Transfer Analysis Tools")
    print("=" * 60)

    if len(sys.argv) < 2:
        print("\nUsage:")
        print("  python analysis_tools.py loss <loss_json> [output.png]")
        print("  python analysis_tools.py gif <result_dir> [output.gif]")
        print("  python analysis_tools.py montage <result_dir> [output.png]")
        print("\nExample:")
        print("  python analysis_tools.py loss results/loss_history.json")
        print("  python analysis_tools.py gif results/")
    else:
        cmd = sys.argv[1]

        if cmd == "loss" and len(sys.argv) >= 3:
            json_path = sys.argv[2]
            output = sys.argv[3] if len(sys.argv) > 3 else "loss_analysis.png"

            with open(json_path, 'r') as f:
                data = json.load(f)
            plot_loss_curves(data, output)

        elif cmd == "gif" and len(sys.argv) >= 3:
            result_dir = sys.argv[2]
            output = sys.argv[3] if len(sys.argv) > 3 else "iteration_progress.gif"
            create_iteration_gif(result_dir, output)

        elif cmd == "montage" and len(sys.argv) >= 3:
            result_dir = sys.argv[2]
            output = sys.argv[3] if len(sys.argv) > 3 else "progress_montage.png"
            create_progress_montage(result_dir, output)

        else:
            print(f"Unknown command or missing arguments: {' '.join(sys.argv[1:])}")

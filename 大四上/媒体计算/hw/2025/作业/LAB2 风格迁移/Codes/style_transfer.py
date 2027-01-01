"""
Neural Style Transfer Project
Based on Jittor Framework
Reference: Image Style Transfer Using Convolutional Neural Networks (CVPR 2016)
"""

import jittor as jt
from jittor import nn
from jittor.models import vgg16
import numpy as np
from PIL import Image
import os
import config

# Use GPU if available
jt.flags.use_cuda = 1 if jt.has_cuda else 0

# Enable aggressive memory management
jt.flags.lazy_execution = 0


def load_image(image_path, max_size=512):
    """
    Load and preprocess image

    Args:
        image_path: Path to image file
        max_size: Maximum image size

    Returns:
        Preprocessed image tensor (1, 3, H, W)
    """
    image = Image.open(image_path).convert('RGB')

    # Resize image
    size = min(max_size, max(image.size))
    if max(image.size) > max_size:
        scale = max_size / max(image.size)
        new_size = tuple(int(dim * scale) for dim in image.size)
        image = image.resize(new_size, Image.LANCZOS)

    # Convert to numpy array and normalize
    image_array = np.array(image).astype(np.float32) / 255.0
    image_array = image_array.transpose(2, 0, 1)                # (H, W, C) -> (C, H, W)
    image_tensor = jt.array(image_array[np.newaxis, :, :, :])   # Add batch dimension

    # VGG preprocessing: ImageNet mean and std
    mean = jt.array([0.485, 0.456, 0.406]).reshape(1, 3, 1, 1)
    std = jt.array([0.229, 0.224, 0.225]).reshape(1, 3, 1, 1)
    image_tensor = (image_tensor - mean) / std

    return image_tensor


def save_image(tensor, save_path):
    """
    Save image tensor to file

    Args:
        tensor: Image tensor (1, 3, H, W)
        save_path: Path to save image
    """
    if tensor.requires_grad:
        tensor = tensor.detach()

    # Denormalize
    mean = jt.array([0.485, 0.456, 0.406]).reshape(1, 3, 1, 1)
    std = jt.array([0.229, 0.224, 0.225]).reshape(1, 3, 1, 1)
    tensor = tensor * std + mean
    tensor = jt.clamp(tensor, 0, 1)

    # Convert to numpy and save
    image_array = tensor.squeeze(0).numpy().transpose(1, 2, 0)
    image_array = (image_array * 255).astype(np.uint8)
    image = Image.fromarray(image_array)
    image.save(save_path)
    print(f"Image saved to: {save_path}")


class VGGFeatureExtractor(nn.Module):
    """VGG feature extractor for style transfer"""

    def __init__(self, content_layers, style_layers):
        super(VGGFeatureExtractor, self).__init__()

        vgg = vgg16(pretrained=True)
        self.features = vgg.features

        # Freeze VGG parameters
        for param in self.features.parameters():
            param.requires_grad = False

        self.content_layers = content_layers
        self.style_layers = style_layers
        self.all_layers = sorted(set(content_layers + style_layers))

        print("VGG16 model loaded successfully!")
        print(f"Content layers: {content_layers}")
        print(f"Style layers: {style_layers}")

    def execute(self, x):
        """Extract features from specified layers"""
        features = {}
        for i, layer in enumerate(self.features.children()):
            x = layer(x)
            if i in self.all_layers:
                features[i] = x
        return features


def gram_matrix(feature):
    """
    Compute Gram matrix for style representation

    Args:
        feature: Feature tensor (1, C, H, W)

    Returns:
        gram: Gram matrix (C, C)
    """
    batch_size, n_c, n_h, n_w = feature.shape
    feature_reshaped = feature.view(n_c, n_h * n_w)
    gram = jt.matmul(feature_reshaped, feature_reshaped.transpose(1, 0))
    gram = gram / (n_h * n_w)   # Normalize by spatial dimensions only
    return gram


class StyleTransferLoss(nn.Module):
    """Style transfer loss combining content and style losses"""

    def __init__(self, feature_extractor, content_layers, style_layers,
                 content_weight=1.0, style_weight=1e6):
        super(StyleTransferLoss, self).__init__()
        self.feature_extractor = feature_extractor
        self.content_layers = content_layers
        self.style_layers = style_layers
        self.content_weight = content_weight
        self.style_weight = style_weight
        self.target_content_features = None
        self.target_style_grams = None

    def set_targets(self, content_img, style_img):
        """Extract and store target features"""
        with jt.no_grad():
            content_features = self.feature_extractor(content_img)
            self.target_content_features = {
                layer: feat.detach().clone() for layer, feat in content_features.items()
                if layer in self.content_layers
            }

            style_features = self.feature_extractor(style_img)
            self.target_style_grams = {
                layer: gram_matrix(feat).detach().clone()
                for layer, feat in style_features.items()
                if layer in self.style_layers
            }

            del content_features, style_features
            jt.sync_all()
            jt.gc()

    def execute(self, generated_img):
        """Compute total loss"""
        generated_features = self.feature_extractor(generated_img)

        # Content loss (MSE)
        content_loss = jt.array([0.0])
        for layer in self.content_layers:
            content_loss += jt.mean((generated_features[layer] -
                                    self.target_content_features[layer]) ** 2)

        # Style loss (weighted sum of Gram matrix MSE)
        style_loss = jt.array([0.0])
        style_layer_weights = {1: 1.0, 6: 1.0, 11: 1.0, 20: 1.0, 29: 1.0}

        for layer in self.style_layers:
            generated_gram = gram_matrix(generated_features[layer])
            target_gram = self.target_style_grams[layer]
            layer_weight = style_layer_weights.get(layer, 1.0)
            layer_style_loss = jt.mean((generated_gram - target_gram) ** 2)
            style_loss += layer_weight * layer_style_loss

        style_loss = style_loss / len(self.style_layers)
        total_loss = self.content_weight * content_loss + self.style_weight * style_loss

        return total_loss, content_loss, style_loss


def get_lr_schedule(iteration, total_iterations, initial_lr, min_lr, schedule_type="cosine"):
    """
    Calculate learning rate for current iteration (simulated annealing)

    Args:
        iteration: Current iteration
        total_iterations: Total iterations
        initial_lr: Initial learning rate
        min_lr: Minimum learning rate
        schedule_type: Schedule type ("cosine", "exponential", "linear")

    Returns:
        current_lr: Current learning rate
    """
    progress = iteration / total_iterations

    if schedule_type == "cosine":
        import math
        current_lr = min_lr + (initial_lr - min_lr) * (1 + math.cos(math.pi * progress)) / 2
    elif schedule_type == "exponential":
        decay_rate = min_lr / initial_lr
        current_lr = initial_lr * (decay_rate ** progress)
    elif schedule_type == "linear":
        current_lr = initial_lr - (initial_lr - min_lr) * progress
    else:
        current_lr = initial_lr

    return current_lr


def style_transfer(content_path, style_path, output_dir="results",
                   num_iterations=500, learning_rate=0.01,
                   content_weight=1.0, style_weight=1e6,
                   max_size=512, init_method="content", save_intervals=None,
                   print_frequency=50, use_lr_schedule=True,
                   lr_decay_type="cosine", min_learning_rate=0.001):
    """
    Perform neural style transfer

    Args:
        content_path: Path to content image
        style_path: Path to style image
        output_dir: Output directory
        num_iterations: Number of iterations
        learning_rate: Initial learning rate
        content_weight: Content loss weight
        style_weight: Style loss weight
        max_size: Maximum image size
        init_method: Initialization method ("content" or "noise")
        save_intervals: List of iterations to save intermediate results
        print_frequency: Progress print frequency
        use_lr_schedule: Whether to use learning rate scheduling
        lr_decay_type: Learning rate decay type
        min_learning_rate: Minimum learning rate

    Returns:
        result_img: Result image tensor
    """
    os.makedirs(output_dir, exist_ok=True)

    if save_intervals is None:
        save_intervals = [0, 100, 200, 400, 600, 800, num_iterations-1]

    print("=" * 60)
    print("Starting Style Transfer")
    print("=" * 60)

    # Step 1: Load images
    print("\nStep 1: Loading images")
    content_img = load_image(content_path, max_size=max_size)
    style_img = load_image(style_path, max_size=max_size)
    print(f"  Content image shape: {content_img.shape}")
    print(f"  Style image shape: {style_img.shape}")

    with jt.no_grad():
        save_image(content_img.detach().clone(), os.path.join(output_dir, "content.jpg"))
        save_image(style_img.detach().clone(), os.path.join(output_dir, "style.jpg"))

    # Step 2: Initialize result image
    print(f"\nStep 2: Initializing result image (method: {init_method})")
    if init_method == "content":
        result_img = content_img.clone()
    else:
        result_img = jt.randn(content_img.shape) * 0.1

    result_img.requires_grad = True
    print(f"  Result image shape: {result_img.shape}")

    # Step 3: Create models
    print("\nStep 3: Creating models")
    content_layers = [21]
    style_layers = [1, 6, 11, 20, 29]

    feature_extractor = VGGFeatureExtractor(content_layers, style_layers)
    loss_fn = StyleTransferLoss(feature_extractor, content_layers, style_layers,
                               content_weight, style_weight)
    loss_fn.set_targets(content_img, style_img)

    # Step 4: Create optimizer
    print("\nStep 4: Creating optimizer")
    optimizer = jt.optim.Adam([result_img], lr=learning_rate)
    initial_lr = learning_rate
    print(f"  Optimizer: Adam")
    print(f"  Initial learning rate: {learning_rate}")
    if use_lr_schedule:
        print(f"  LR schedule: {lr_decay_type} decay")
        print(f"  Minimum learning rate: {min_learning_rate}")

    # Step 5: Iterative optimization
    print(f"\nStep 5: Starting optimization ({num_iterations} iterations)")
    print("-" * 60)

    # Initialize loss history tracking
    loss_history = {
        'iteration': [],
        'total_loss': [],
        'content_loss': [],
        'style_loss': []
    }

    for iteration in range(num_iterations):
        # Update learning rate
        if use_lr_schedule:
            current_lr = get_lr_schedule(
                iteration, num_iterations, initial_lr,
                min_learning_rate, lr_decay_type
            )
            for param_group in optimizer.param_groups:
                param_group['lr'] = current_lr
        else:
            current_lr = learning_rate

        # Compute loss and optimize
        total_loss, content_loss, style_loss = loss_fn(result_img)
        optimizer.step(total_loss)

        # Get loss values
        jt.sync_all()
        total_val = float(total_loss.data[0])
        content_val = float(content_loss.data[0])
        style_val = float(style_loss.data[0])
        del total_loss, content_loss, style_loss

        # Record loss history
        loss_history['iteration'].append(iteration)
        loss_history['total_loss'].append(total_val)
        loss_history['content_loss'].append(content_val)
        loss_history['style_loss'].append(style_val)

        # Periodic memory cleanup
        clean_interval = max(num_iterations // 10, 10)
        if iteration > 0 and iteration % clean_interval == 0:
            jt.sync_all()
            jt.clean_graph()
            jt.gc()

        # Print progress
        if iteration % print_frequency == 0 or iteration == num_iterations - 1:
            print(f"Iter {iteration:4d}/{num_iterations}: "
                  f"Loss={total_val:.2f}, "
                  f"LR={current_lr:.6f}")

        # Save intermediate results
        if iteration in save_intervals:
            save_path = os.path.join(output_dir, f"iteration_{iteration:04d}.jpg")
            with jt.no_grad():
                save_image(result_img.detach().clone(), save_path)
            jt.sync_all()
            jt.clean_graph()
            jt.gc()

    # Step 6: Save final result
    print("\nStep 6: Saving final result")
    final_path = os.path.join(output_dir, "final_result.jpg")
    with jt.no_grad():
        save_image(result_img.detach().clone(), final_path)

    # Save loss history for analysis
    import json
    loss_path = os.path.join(output_dir, "loss_history.json")
    with open(loss_path, 'w') as f:
        json.dump(loss_history, f, indent=2)
    print(f"Loss history saved to: {loss_path}")

    print("\n" + "=" * 60)
    print("Style transfer completed!")
    print(f"Results saved in: {output_dir}")
    print("=" * 60)

    # Final cleanup
    result_copy = result_img.detach().clone()
    del result_img, feature_extractor, loss_fn, optimizer
    jt.sync_all()
    jt.gc()

    return result_copy


if __name__ == "__main__":
    print("Loading parameters from config...")
    print(f"  Content image: {config.CONTENT_IMAGE}")
    print(f"  Style image: {config.STYLE_IMAGE}")
    print(f"  Output directory: {config.OUTPUT_DIR}")
    print(f"  Iterations: {config.NUM_ITERATIONS}")
    print(f"  Learning rate: {config.LEARNING_RATE}")
    print(f"  Content weight: {config.CONTENT_WEIGHT}")
    print(f"  Style weight: {config.STYLE_WEIGHT}")
    print(f"  Image size: {config.MAX_SIZE}")
    print(f"  Init method: {config.INIT_METHOD}")
    print(f"  Save intervals: {config.SAVE_INTERVALS}")
    print(f"  Print frequency: every {config.PRINT_FREQUENCY} iterations")
    print(f"  LR schedule: {config.USE_LR_SCHEDULE}")
    if config.USE_LR_SCHEDULE:
        print(f"  Decay type: {config.LR_DECAY_TYPE}")
        print(f"  Min learning rate: {config.MIN_LEARNING_RATE}")
    print()

    result = style_transfer(
        content_path=config.CONTENT_IMAGE,
        style_path=config.STYLE_IMAGE,
        output_dir=config.OUTPUT_DIR,
        num_iterations=config.NUM_ITERATIONS,
        learning_rate=config.LEARNING_RATE,
        content_weight=config.CONTENT_WEIGHT,
        style_weight=config.STYLE_WEIGHT,
        max_size=config.MAX_SIZE,
        init_method=config.INIT_METHOD,
        save_intervals=config.SAVE_INTERVALS,
        print_frequency=config.PRINT_FREQUENCY,
        use_lr_schedule=config.USE_LR_SCHEDULE,
        lr_decay_type=config.LR_DECAY_TYPE,
        min_learning_rate=config.MIN_LEARNING_RATE
    )

"""
Style Transfer Configuration File
Modify this file to adjust various parameters
"""

# ============================================
# File Path Configuration
# ============================================

# Content image path
CONTENT_IMAGE = "Images/image4.jpg"

# Style image path
STYLE_IMAGE = "Images/style4.jpg"

# Output directory
OUTPUT_DIR = "results"


# ============================================
# Model Configuration
# ============================================

# VGG layers for content representation (conv4_2)
CONTENT_LAYERS = [21]

# VGG layers for style representation
# Layer indices: 1=conv1_1, 6=conv2_1, 11=conv3_1, 20=conv4_1, 29=conv5_1
STYLE_LAYERS = [1, 6, 11, 20, 29]

# Weights for each style layer (adjust to emphasize different scale textures)
STYLE_LAYER_WEIGHTS = {
    1: 1.0,   # conv1_1 - fine-grained texture
    6: 1.0,   # conv2_1 - medium texture
    11: 1.0,  # conv3_1 - larger texture
    20: 1.0,  # conv4_1 - even larger texture
    29: 1.0   # conv5_1 - coarsest texture
}


# ============================================
# Optimization Parameters
# ============================================

# Number of iterations
NUM_ITERATIONS = 20000

# Learning rate (recommended: 0.001-0.1)
LEARNING_RATE = 0.015

# Learning rate scheduling (simulated annealing)
USE_LR_SCHEDULE = True
LR_DECAY_TYPE = "cosine"    # Options: "cosine", "exponential", "linear", "step"
MIN_LEARNING_RATE = 0.001

# Content loss weight (recommended: 1.0-10.0)
CONTENT_WEIGHT = 5.0

# Style loss weight (recommended: 1e5-1e7)
STYLE_WEIGHT = 1e6


# ============================================
# Image Processing Parameters
# ============================================

# Maximum image size (pixels)
MAX_SIZE = 512

# Initialization method
# "content": start from content image (recommended, preserves structure)
# "noise": start from random noise (more freedom but may distort)
INIT_METHOD = "content"


# ============================================
# Output Configuration
# ============================================

# Save intervals for intermediate results (every 1/10 of total iterations)
SAVE_INTERVALS = [0] + [int(NUM_ITERATIONS * i / 10) for i in range(1, 10)]

# Progress print frequency (every N iterations)
PRINT_FREQUENCY = 100

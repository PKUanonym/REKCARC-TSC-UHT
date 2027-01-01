from PIL import Image

# Set the distance to shift the red channel
shift_distance = 5

# Set the input and output file paths
input_path = "input.png"

# output_path = "output_anaglyph " + "_${shift_distance}" + ".png"
output_path  = "output_anaglyph" + f"_{shift_distance}.png" if shift_distance else "output_anaglyph.png"

# Load the input image
image = Image.open(input_path)

# Split the image into RGB channels
r, g, b = image.split()

# Create the left eye image (red channel only) and apply left shift
r_shifted = Image.new("L", r.size, 0)
r_shifted.paste(r, (-shift_distance, 0))  # Shift the red channel to the left
left_eye = Image.merge("RGB", (r_shifted, Image.new("L", r.size, 0), Image.new("L", r.size, 0)))

# Create the right eye image (green and blue channels only)
right_eye = Image.merge("RGB", (Image.new("L", r.size, 0), g, b))

# Combine the left and right eye images to create the anaglyph
anaglyph = Image.merge("RGB", (r_shifted, g, b))

# Save the result
anaglyph.save(output_path)
print(f"Anaglyph image saved to {output_path}")

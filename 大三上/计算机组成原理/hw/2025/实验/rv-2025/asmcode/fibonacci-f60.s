# Calculate the 60th Fibonacci number and store the result in 8 bytes starting at address 0x80400000.
# During computation, two 32-bit registers may be used to hold 64-bit integers.

addi s1, zero, 1    # s1 = 1 (lower 32 bits of F1)
addi s2, zero, 0    # s2 = 0 (upper 32 bits of F1)
addi s3, zero, 1    # s3 = 1 (lower 32 bits of F2)
addi s4, zero, 0    # s4 = 0 (upper 32 bits of F2)
addi t0, zero, 58   # t0 = 60 - 2 (counter)
li s5, 0x80400000   # s5 = target address

loop:
add t1, s1, s3      # Add lower 32 bits
sltu t2, t1, s1     # Check for overflow in the lower 32 bits
add t3, s2, s4      # Add upper 32 bits
add t3, t3, t2      # Plus the carry

# Update F1 and F2
add s1, zero, s3
add s2, zero, s4
add s3, zero, t1
add s4, zero, t3

addi t0, t0, -1     # Counter -= 1
bne t0, zero, loop

# Save the results (Little-Endian)
sw s3, 0(s5)        # Save the lower 32 bits
sw s4, 4(s5)        # Save the upper 32 bits

jr ra

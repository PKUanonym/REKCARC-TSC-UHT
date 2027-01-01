# Calculate the first 10 Fibonacci numbers (with the first two terms being 1).
# Store the results in 10 words starting at address 0x80400000.

addi t0, zero, 1    # t0 = 1
addi t1, zero, 1    # t1 = 1
addi t2, zero, 10   # t2 = 10, counter
li t3, 0x80400000   # t3 = target address
addi t4, zero, 4    # t4 = 4 (1 word = 4 bytes, 32-bit system)

sw t0, 0(t3)        # Save F1 to 0x80400000
add t3, t3, t4      # Target address += 1 word
addi t2, t2, -1     # Counter -= 1
sw t1, 0(t3)        # Save F2 to 0x80400004
add t3, t3, t4      # Target address += 1 word
addi t2, t2, -1     # Counter -= 1

loop:
add t5, t0, t1      # F3 = F1 + F2
sw t5, 0(t3)        # Save F3 to 0x80400008
add t3, t3, t4      # Target address += 1 word
add t0, zero, t1
add t1, zero, t5
addi t2, t2, -1     # Counter -= 1
bne t2, zero, loop

jr ra

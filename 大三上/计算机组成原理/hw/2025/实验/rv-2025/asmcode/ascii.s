# Output ASCII visible characters (0x21 to 0x7E) from the terminal.

add a1, zero, ra

addi t2, zero, 0x21     # t2 = 0x21, the first character
addi t3, zero, 0x7F     # t3 = 0x7E + 1, the last character

loop:
add a0, zero, t2        # a0 = the current character (t2)
jal ra, WRITE_SERIAL
addi t2, t2, 1          # t2 = the next character
bne t2, t3, loop

jr a1

WRITE_SERIAL:
    # Serial port address = 0x10000000
    li t0, 0x10000000

.TESTW:
    # Poll serial port status (0x10000005)
    lb t1, 5(t0)
    # Determine if it is writable
    andi t1, t1, 0x20
    beq t1, zero, .TESTW

.WSERIAL:
    # Output the lowest byte of a0 to the terminal (0x10000000)
    sb a0, 0(t0)
    jr ra

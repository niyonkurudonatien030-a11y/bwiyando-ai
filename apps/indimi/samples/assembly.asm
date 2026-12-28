; NASM, 64-bit Linux. Prints the message with the "write" system call.
; The squares are written as text, because printing a number in
; assembly means converting it to characters yourself.
section .data
    text    db "Muraho!", 10, "1", 10, "4", 10, "9", 10
            db "16", 10, "25", 10, "Sum: 55", 10
    length  equ $ - text

section .text
    global _start

_start:
    mov rax, 1          ; system call 1 = write
    mov rdi, 1          ; to standard output
    mov rsi, text       ; from this address
    mov rdx, length     ; this many bytes
    syscall

    mov rax, 60         ; system call 60 = exit
    xor rdi, rdi        ; exit code 0
    syscall

; Test ROM: sends SGB MLT_REQ (2 players) on Game Boy Color, then records joypad IDs
; and the buttons of both players into WRAM $C000.
INCLUDE "hardware.inc"

SECTION "header", ROM0[$100]
    nop
    jp Start
    ds $150 - @, 0

SECTION "main", ROM0[$150]
Start:
    di
    ld sp, $DFFF
    ; clear results
    ld hl, $C000
    ld b, 16
    xor a
.clear
    ld [hl+], a
    dec b
    jr nz, .clear

    ld hl, MltReq
    call SendPacket

    ; result[0] = joypad id now, result[1] = id after a P15 low->high pulse
    ld a, $30
    ldh [rP1], a
    ldh a, [rP1]
    and $0F
    ld [$C000], a
    ld a, $10
    ldh [rP1], a
    ld a, $30
    ldh [rP1], a
    ldh a, [rP1]
    and $0F
    ld [$C001], a

    ; Read the buttons and d-pad of both players: [$C002..$C005]
    ld hl, $C002
    ld b, 2
.players
    ld a, $20            ; P14 low: d-pad
    ldh [rP1], a
    ldh a, [rP1]
    ldh a, [rP1]
    and $0F
    ld [hl+], a
    ld a, $10            ; P15 low: buttons
    ldh [rP1], a
    ldh a, [rP1]
    ldh a, [rP1]
    and $0F
    ld [hl+], a
    ld a, $30            ; P15 rising edge: SGB switches to the next player
    ldh [rP1], a
    dec b
    jr nz, .players
    ld a, $AA
    ld [$C00F], a        ; done marker
.loop
    jr .loop

; Send one 16 byte SGB packet at [hl]
SendPacket:
    xor a
    ldh [rP1], a         ; reset pulse
    ld a, $30
    ldh [rP1], a
    ld b, 16
.byte
    ld c, 8
    ld d, [hl]
    inc hl
.bit
    ld a, $10            ; "1" bit: P14 low
    bit 0, d
    jr nz, .write
    ld a, $20            ; "0" bit: P15 low
.write
    ldh [rP1], a
    ld a, $30
    ldh [rP1], a
    srl d
    dec c
    jr nz, .bit
    dec b
    jr nz, .byte
    ld a, $20            ; stop bit (0)
    ldh [rP1], a
    ld a, $30
    ldh [rP1], a
    ret

MltReq:
    db $89, $01
    ds 14, 0

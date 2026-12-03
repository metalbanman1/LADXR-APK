; Extra item buttons
; ==================
; Lets up to 6 extra buttons (X, Y, L1, R1, L2, R2) each use an item, on top of A and B.
;
; How the game sees the extra buttons:
;  * With the "SameBoy (Extra Buttons)" RetroArch core (or a Super Game Boy), the game asks for
;    2 controllers with the SGB MLT_REQ command. Controller 1's X/Y/L/R/L2/R2 then arrive as
;    controller 2's A/B/Left/Right/Up/Down.
;  * Everywhere else: hold Select and press A/B/Left/Right/Up/Down instead. Tapping Select on
;    its own still opens the map (and the status screen on the pause screen).
;
; How an extra button uses an item:
;  The game only knows how to use the items in the B ($DB00) and A ($DB01) slots. When an extra
;  button is pressed, its item is "borrowed" into one of those slots (swapped with the inventory
;  slot it sits in) and that game button is pressed for as long as the extra button is held.
;  The borrowed item is swapped back as soon as A/B need their own item again, or when the
;  game leaves normal gameplay (pause screen, map, saving...), so the inventory layout never changes.
;
; Binding: on the pause screen, highlight an item and press the extra button (or Select+button).
; Bindings are remembered in cartridge RAM ($BF00), shared by all save files.
;
; Lives in bank $37 at $6000 (unused in the original game). Entered once per frame from
; ReadJoypadState through the FarCall37 trampoline in bank 0.

wCtlInit        := $DE20  ; CTL_MAGIC1 when initialized
wP2Raw          := $DE21  ; extra buttons held (controller 2 layout: R1=$01 L1=$02 L2=$04 R2=$08 X=$10 Y=$20)
wP2Pressed      := $DE22  ; extra buttons pressed this frame
w2P             := $DE23  ; 1 when a second controller answers
wMltTimer       := $DE24  ; frames until MLT_REQ is sent again
wBorrowA        := $DE25  ; inventory index ($DB00+n) the item in the A slot was borrowed from, 0 = none
wBorrowB        := $DE26  ; same for the B slot
wOwnerA         := $DE27  ; extra button (index+1) currently holding the A slot, 0 = none
wOwnerB         := $DE28  ; same for the B slot
wTmpIdx         := $DE29
wHudDisplay     := $DE2A  ; 2 items shown in the HUD instead of B/A: [Y binding, X binding]
wSelState       := $DE2C  ; bit0: select held, bit1: select was used for a combo
wP2Prev         := $DE2D
wStatusToggle   := $DE2E  ; pause screen: keep the status panel open after a select tap
wCtlInit2       := $DE2F  ; CTL_MAGIC2 when initialized
wBind           := $DE30  ; 6 bytes: item bound to X, Y, L1, R1, L2, R2
wTouchHeavy     := $DE36  ; set by the bank 2 collision code while Link pushes against a heavy rock
wLiftTimer      := $DE37
wTapTimer       := $DE38  ; double tap detection
wTapDir         := $DE39

sBindMagic      := $BF00
sBind           := $BF01

CTL_MAGIC1      := $C3
CTL_MAGIC2      := $5A
EXTRA_COUNT     := 6

rP1             := $FF00
hPressedMask    := $FFCB
hJoypad         := $FFCC
hJingleReg      := $FFF2
wGameplayType   := $DB95
wGameplaySub    := $DB96
wInvSelection   := $DBA3
wSlotB          := $DB00
wSlotA          := $DB01

ControlsEntry:
    jp   ControlsReadJoypad

; Called instead of the joypad reading part of ReadJoypadState (00:2852).
ControlsReadJoypad:
    ld   a, [wCtlInit]
    cp   CTL_MAGIC1
    jr   nz, .init
    ld   a, [wCtlInit2]
    cp   CTL_MAGIC2
    jr   z, .initDone
.init:
    call LoadBindings
.initDone:
    call ReadPads           ; c = controller 1
    ; Same as the original: hJoypadState = newly pressed, hPressedButtonsMask = held
    ldh  a, [hPressedMask]
    xor  c
    and  c
    ldh  [hJoypad], a
    ld   a, c
    ldh  [hPressedMask], a
    ; Extra buttons pressed this frame
    ld   a, [wP2Raw]
    ld   c, a
    ld   a, [wP2Prev]
    xor  c
    and  c
    ld   [wP2Pressed], a
    ld   a, c
    ld   [wP2Prev], a

#IF ITEM_BUTTONS
    call MltKeepAlive
    call UpdateHud
#ENDIF

    ld   a, [wGameplayType]
    cp   $0B                ; GAMEPLAY_WORLD
    jp   z, WorldLogic

    ; Outside of normal gameplay: put borrowed items back
    call RestoreA
    call RestoreB
    xor  a
    ld   [wOwnerA], a
    ld   [wOwnerB], a
#IF ITEM_BUTTONS
    ld   a, [wGameplayType]
    cp   $0C                ; GAMEPLAY_INVENTORY
    jp   z, PauseLogic
#ENDIF
    xor  a
    ld   [wSelState], a
    ld   [wStatusToggle], a
    ret

; Reads controller 1 into c, and the extra buttons (controller 2) into wP2Raw.
ReadPads:
    ; Make sure controller 1 is selected (in 2 controller mode the selection alternates)
    ld   a, $30
    ldh  [rP1], a
    ldh  a, [rP1]
    ldh  a, [rP1]
    and  $0F
    cp   $0F
    jr   z, .synced
    ld   a, $10
    ldh  [rP1], a
    ld   a, $30
    ldh  [rP1], a
.synced:
    call ReadOnePad
    ld   c, a
    ; Reading ends with a P15 rising edge, which selects the next controller in 2 controller mode.
    ldh  a, [rP1]
    ldh  a, [rP1]
    and  $0F
    cp   $0E
    jr   nz, .single
    push bc
    call ReadOnePad         ; and back to controller 1
    pop  bc
    ld   [wP2Raw], a
    ld   a, $01
    ld   [w2P], a
    ret
.single:
    ; Lost the second controller (e.g. a save state was loaded)? Ask for it again right away.
    ld   a, [w2P]
    and  a
    jr   z, .wasSingle
    ld   a, $01
    ld   [wMltTimer], a
.wasSingle:
    xor  a
    ld   [wP2Raw], a
    ld   [w2P], a
    ret

; Returns the state of the currently selected controller in a: d-pad in the low nibble,
; buttons in the high nibble, 1 = pressed. Ends with P1=$30.
ReadOnePad:
    ld   a, $20
    ldh  [rP1], a
    ldh  a, [rP1]
    ldh  a, [rP1]
    cpl
    and  $0F
    ld   b, a
    ld   a, $10
    ldh  [rP1], a
    ldh  a, [rP1]
    ldh  a, [rP1]
    ldh  a, [rP1]
    ldh  a, [rP1]
    ldh  a, [rP1]
    ldh  a, [rP1]
    swap a
    cpl
    and  $F0
    or   b
    ld   b, a
    ld   a, $30
    ldh  [rP1], a
    ld   a, b
    ret

; While no second controller answers, ask for one about once a second.
MltKeepAlive:
    ld   a, [w2P]
    and  a
    ret  nz
    ld   hl, wMltTimer
    dec  [hl]
    ret  nz
    ld   [hl], 60
    ld   hl, MltReqPacket
    ; fall through

; Sends the 16 byte SGB packet at hl through the joypad register.
SendSgbPacket:
    xor  a
    ldh  [rP1], a
    ld   a, $30
    ldh  [rP1], a
    ld   b, 16
.byte:
    ld   e, [hl]
    inc  hl
    ld   d, 8
.bit:
    ld   a, $10
    srl  e
    jr   c, .write
    ld   a, $20
.write:
    ldh  [rP1], a
    ld   a, $30
    ldh  [rP1], a
    dec  d
    jr   nz, .bit
    dec  b
    jr   nz, .byte
    ld   a, $20             ; stop bit
    ldh  [rP1], a
    ld   a, $30
    ldh  [rP1], a
    ret

MltReqPacket:
    db   $89, $01, $00, $00, $00, $00, $00, $00, $00, $00, $00, $00, $00, $00, $00, $00

UpdateHud:
    ld   a, [wBind + 1]     ; Y on the left (where B is)
    ld   [wHudDisplay], a
    ld   a, [wBind + 0]     ; X on the right (where A is)
    ld   [wHudDisplay + 1], a
    ret

; Controller 2 bit for each extra button, in wBind order: X, Y, L1, R1, L2, R2
ExtraMasks:
    db   $10, $20, $02, $01, $04, $08

; Select + A/B/d-pad stand in for the extra buttons when there is no second controller.
; Select on its own acts on release instead of press.
SelectCombos:
    ld   a, [w2P]
    and  a
    jr   z, .noSecondController
    xor  a                  ; z: no select tap
    ret
.noSecondController:
    ldh  a, [hPressedMask]
    and  $40
    jr   z, .released
    ; Select held: A/B/d-pad become extra buttons
    ldh  a, [hPressedMask]
    and  $3F
    ld   [wP2Raw], a
    ldh  a, [hJoypad]
    and  $3F
    ld   [wP2Pressed], a
    ld   c, $01
    jr   z, .noCombo
    ld   c, $03
.noCombo:
    ld   a, [wSelState]
    or   c
    ld   [wSelState], a
    ; Hide everything but Start from the game while select is held
    ldh  a, [hPressedMask]
    and  $80
    ldh  [hPressedMask], a
    ldh  a, [hJoypad]
    and  $80
    ldh  [hJoypad], a
    xor  a                  ; z: no select tap
    ret
.released:
    ld   a, [wSelState]
    ld   b, a
    xor  a
    ld   [wSelState], a
    ld   a, b
    cp   $01                ; held without combo: a tap
    jr   nz, .noTap
    ldh  a, [hJoypad]
    or   $40
    ldh  [hJoypad], a
    ldh  a, [hPressedMask]
    or   $40
    ldh  [hPressedMask], a
    or   a                  ; nz: select tap delivered
    ret
.noTap:
    xor  a
    ret

WorldLogic:
#IF ITEM_BUTTONS
    call BindingWorldLogic
#ENDIF
#IF QUICK_DOUBLE_TAP
    call DoubleTap
#ENDIF
#IF QUICK_LIFT
    call QuickLift
#ENDIF
#IF QUICK_RESTOCK
    call QuickRestock
#ENDIF
    ret

BindingWorldLogic:
    xor  a
    ld   [wStatusToggle], a
    call SelectCombos

    ; A and B use their own item again
    ldh  a, [hJoypad]
    and  $10
    jr   z, .noA
    call RestoreA
    xor  a
    ld   [wOwnerA], a
.noA:
    ldh  a, [hJoypad]
    and  $20
    jr   z, .noB
    call RestoreB
    xor  a
    ld   [wOwnerB], a
.noB:

    ; Keep the game button held while the extra button that pressed it is held
    ld   a, [wOwnerA]
    and  a
    jr   z, .ownerADone
    call OwnerHeld
    jr   nz, .holdA
    xor  a
    ld   [wOwnerA], a
    jr   .ownerADone
.holdA:
    ldh  a, [hPressedMask]
    or   $10
    ldh  [hPressedMask], a
.ownerADone:
    ld   a, [wOwnerB]
    and  a
    jr   z, .ownerBDone
    call OwnerHeld
    jr   nz, .holdB
    xor  a
    ld   [wOwnerB], a
    jr   .ownerBDone
.holdB:
    ldh  a, [hPressedMask]
    or   $20
    ldh  [hPressedMask], a
.ownerBDone:

    ; Newly pressed extra buttons
    ld   e, $00
.loop:
    ld   hl, ExtraMasks
    ld   d, $00
    add  hl, de
    ld   a, [wP2Pressed]
    and  [hl]
    jr   z, .next
    push de
    ld   a, e
    call PressExtra
    pop  de
.next:
    inc  e
    ld   a, e
    cp   EXTRA_COUNT
    jr   nz, .loop
    ret

; Uses item b right now (one frame press) through whichever of the A/B slots is free,
; preferring the slot that does not hold the sword. Returns nz if the item was used.
QuickUse:
    ld   a, [wSlotA]
    cp   b
    jr   z, .pressA
    ld   a, [wSlotB]
    cp   b
    jr   z, .pressB
    ld   a, [wSlotA]
    cp   $01                ; INVENTORY_SWORD
    jr   z, .bFirst
    call .tryA
    ret  nz
    jr   .tryB
.bFirst:
    call .tryB
    ret  nz
.tryA:
    ldh  a, [hPressedMask]
    and  $10
    jr   nz, .fail
    ld   a, [wOwnerA]
    and  a
    jr   nz, .fail
    push bc
    call RestoreA
    pop  bc
    ld   hl, wSlotA
    call Borrow
    ret  z
    ld   [wBorrowA], a
.pressA:
    ld   c, $10
    jr   .press
.tryB:
    ldh  a, [hPressedMask]
    and  $20
    jr   nz, .fail
    ld   a, [wOwnerB]
    and  a
    jr   nz, .fail
    push bc
    call RestoreB
    pop  bc
    ld   hl, wSlotB
    call Borrow
    ret  z
    ld   [wBorrowB], a
.pressB:
    ld   c, $20
.press:
    ldh  a, [hJoypad]
    or   c
    ldh  [hJoypad], a
    ldh  a, [hPressedMask]
    or   c
    ldh  [hPressedMask], a
    or   $FF                ; nz
    ret
.fail:
    xor  a
    ret

; Double tap a direction: dash with the Pegasus boots, or jump with Roc's feather while holding the shield.
TAP_HOLD_MAX    := $10      ; frames the first tap may be held
TAP_WAIT_MAX    := $20      ; until the second tap must come
DoubleTap:
    ld   a, [wTapTimer]
    and  a
    jr   nz, .running
    ; Start on a single direction press
    ldh  a, [hJoypad]
    and  $0F
    ret  z
    call IsSingleDirection
    ret  nz
    ld   [wTapDir], a
    ld   a, $01
    ld   [wTapTimer], a
    ret
.running:
    cp   TAP_HOLD_MAX
    jr   nc, .waiting
    ; first tap still held?
    ld   b, a
    ldh  a, [hPressedMask]
    and  $0F
    jr   z, .released
    ld   c, a
    ld   a, [wTapDir]
    cp   c
    jr   nz, .reset
    ld   a, b
    inc  a
    ld   [wTapTimer], a
    cp   TAP_HOLD_MAX
    ret  nz
    jr   .reset             ; held too long
.released:
    ld   a, TAP_HOLD_MAX
    ld   [wTapTimer], a
    ret
.waiting:
    ld   b, a
    ldh  a, [hJoypad]
    and  $0F
    jr   z, .wait
    ld   c, a
    ld   a, [wTapDir]
    cp   c
    jr   nz, .reset
    xor  a
    ld   [wTapTimer], a
    jr   .trigger
.wait:
    ld   a, b
    inc  a
    ld   [wTapTimer], a
    cp   TAP_WAIT_MAX
    ret  nz
.reset:
    xor  a
    ld   [wTapTimer], a
    ret
.trigger:
#IF QUICK_JUMP
    ; Holding the shield? Then jump.
    ld   a, [wSlotA]
    cp   $04                ; INVENTORY_SHIELD
    jr   nz, .shieldNotA
    ldh  a, [hPressedMask]
    and  $10
    jr   nz, .jump
.shieldNotA:
    ld   a, [wSlotB]
    cp   $04
    jr   nz, .noJump
    ldh  a, [hPressedMask]
    and  $20
    jr   z, .noJump
.jump:
    ld   b, $0A             ; INVENTORY_ROCS_FEATHER
    jp   QuickUse
.noJump:
#ENDIF
#IF QUICK_DASH
    ld   a, [$C14A]         ; wIsRunningWithPegasusBoots
    and  a
    ret  nz
    ld   b, $08             ; INVENTORY_PEGASUS_BOOTS
    call QuickUse
    ret  z
    ; Fully charged: the boots start running this frame
    ld   a, $1F             ; MAX_PEGASUS_BOOTS_CHARGE - 1
    ld   [$C14B], a         ; wPegasusBootsChargeMeter
#ENDIF
    ret

; a = d-pad bits. z if exactly one direction.
IsSingleDirection:
    cp   $01
    ret  z
    cp   $02
    ret  z
    cp   $04
    ret  z
    cp   $08
    ret

; Pushing against a heavy rock for a moment lifts it, if you own the power bracelet.
QuickLift:
    ld   a, [wTouchHeavy]
    and  a
    jr   z, .notTouching
    xor  a
    ld   [wTouchHeavy], a
    ld   a, [$DB43]         ; wPowerBraceletLevel
    and  a
    ret  z
    ld   a, [wLiftTimer]
    inc  a
    ld   [wLiftTimer], a
    cp   $08
    ret  c
    xor  a
    ld   [wLiftTimer], a
    ld   b, $03             ; INVENTORY_POWER_BRACELET
    jp   QuickUse
.notTouching:
    ld   [wLiftTimer], a
    ret

; Using an empty item buys one with rupees: arrow 1, bomb 5, magic powder 5.
QuickRestock:
    ldh  a, [hJoypad]
    and  $10
    jr   z, .notA
    ld   a, [wSlotA]
    call .restock
.notA:
    ldh  a, [hJoypad]
    and  $20
    ret  z
    ld   a, [wSlotB]
.restock:
    cp   $02                ; INVENTORY_BOMBS
    jr   nz, .notBombs
    ld   hl, $DB4D          ; wBombCount
    ld   c, $05
    jr   .buy
.notBombs:
    cp   $05                ; INVENTORY_BOW
    jr   nz, .notBow
    ld   hl, $DB45          ; wArrowCount
    ld   c, $01
    jr   .buy
.notBow:
    cp   $0C                ; INVENTORY_MAGIC_POWDER
    ret  nz
    ld   a, [$DB4B]         ; wHasToadstool
    and  a
    ret  nz
    ld   hl, $DB4C          ; wMagicPowderCount
    ld   c, $05
.buy:
    ld   a, [hl]
    and  a
    ret  nz                 ; not empty
    ; Enough rupees (BCD, cost < 10)?
    ld   a, [$DB5D]         ; wRupeeCountHigh
    and  a
    jr   nz, .afford
    ld   a, [$DB5E]         ; wRupeeCountLow
    cp   c
    ret  c
.afford:
    ld   [hl], $01
    ld   a, [$DB92]         ; wSubstractRupeeBufferLow
    add  c
    ld   [$DB92], a
    ret

; a = owner (extra index + 1). Returns nz if that extra button is still held.
OwnerHeld:
    dec  a
    ld   e, a
    ld   d, $00
    ld   hl, ExtraMasks
    add  hl, de
    ld   a, [wP2Raw]
    and  [hl]
    ret

; a = extra button index. Uses its item through the A or B slot.
PressExtra:
    ld   [wTmpIdx], a
    ld   e, a
    ld   d, $00
    ld   hl, wBind
    add  hl, de
    ld   a, [hl]
    and  a
    ret  z                  ; nothing bound
    ld   b, a
    ; Already in one of the slots?
    ld   a, [wSlotA]
    cp   b
    jr   z, .pressA
    ld   a, [wSlotB]
    cp   b
    jr   z, .pressB
    ; Borrow into the A slot, unless A is busy
    ldh  a, [hPressedMask]
    and  $10
    jr   nz, .tryB
    ld   a, [wOwnerA]
    and  a
    jr   nz, .tryB
    push bc
    call RestoreA
    pop  bc
    ld   hl, wSlotA
    call Borrow
    ret  z                  ; item not in the inventory
    ld   [wBorrowA], a
.pressA:
    ld   a, [wTmpIdx]
    inc  a
    ld   [wOwnerA], a
    ld   c, $10
    jr   .press
.tryB:
    ldh  a, [hPressedMask]
    and  $20
    ret  nz
    ld   a, [wOwnerB]
    and  a
    ret  nz
    push bc
    call RestoreB
    pop  bc
    ld   hl, wSlotB
    call Borrow
    ret  z
    ld   [wBorrowB], a
.pressB:
    ld   a, [wTmpIdx]
    inc  a
    ld   [wOwnerB], a
    ld   c, $20
.press:
    ldh  a, [hJoypad]
    or   c
    ldh  [hJoypad], a
    ldh  a, [hPressedMask]
    or   c
    ldh  [hPressedMask], a
    ret

; Swap item b from the inventory ($DB02-$DB0F) into the slot at hl.
; Returns nz and a = inventory index it came from, or z if the item is not owned.
Borrow:
    ld   d, h
    ld   e, l
    ld   hl, $DB02
    ld   c, $02
.find:
    ld   a, [hl]
    cp   b
    jr   z, .found
    inc  hl
    inc  c
    ld   a, c
    cp   $10
    jr   nz, .find
    xor  a
    ret
.found:
    ld   a, [de]
    ld   [hl], a
    ld   a, b
    ld   [de], a
    ld   a, c
    and  a
    ret

RestoreA:
    ld   a, [wBorrowA]
    and  a
    ret  z
    ld   hl, wSlotA
    call SwapBack
    xor  a
    ld   [wBorrowA], a
    ret

RestoreB:
    ld   a, [wBorrowB]
    and  a
    ret  z
    ld   hl, wSlotB
    call SwapBack
    xor  a
    ld   [wBorrowB], a
    ret

; Swap the slot at hl with inventory index a.
SwapBack:
    ld   e, a
    ld   d, $DB
    ld   a, [de]
    ld   b, [hl]
    ld   [hl], a
    ld   a, b
    ld   [de], a
    ret

PauseLogic:
    call SelectCombos
    jr   z, .noTap
    ; A select tap toggles the status panel (normally shown while select is held)
    ld   a, [wStatusToggle]
    xor  $01
    ld   [wStatusToggle], a
    jr   nz, .noTap
    ; closing: don't deliver the select press, just stop holding it
    ldh  a, [hJoypad]
    and  $BF
    ldh  [hJoypad], a
    ldh  a, [hPressedMask]
    and  $BF
    ldh  [hPressedMask], a
.noTap:
    ld   a, [wStatusToggle]
    and  a
    jr   z, .noStatus
    ldh  a, [hPressedMask]
    or   $40
    ldh  [hPressedMask], a
.noStatus:
    ld   a, [wGameplaySub]
    cp   $08                ; GAMEPLAY_INVENTORY_INTERACTIVE
    ret  nz
    ld   a, [wP2Pressed]
    and  a
    ret  z
    ld   c, a
    ; Item under the cursor
    ld   a, [wInvSelection]
    ld   e, a
    ld   d, $00
    ld   hl, $DB02
    add  hl, de
    ld   b, [hl]
    ld   hl, wBind
    ld   de, ExtraMasks
    ld   a, EXTRA_COUNT
.loop:
    push af
    ld   a, [de]
    and  c
    jr   z, .next
    ; Pressing the ocarina's button on the ocarina again selects the next learned song
    ld   a, b
    cp   $09                ; INVENTORY_OCARINA
    jr   nz, .bind
    cp   [hl]
    jr   nz, .bind
    call NextSong
    jr   .next
.bind:
    ld   [hl], b
.next:
    inc  hl
    inc  de
    pop  af
    dec  a
    jr   nz, .loop
    ld   a, $13             ; JINGLE_VALIDATE
    ldh  [hJingleReg], a
    call SaveBindings
    jp   UpdateHud

; Select the next song in wOcarinaSongFlags (bit 2: Ballad = song 0, bit 1: Mambo = 1, bit 0: Frog = 2)
NextSong:
    push bc
    push de
    push hl
    ld   a, [$DB49]         ; wOcarinaSongFlags
    and  $07
    jr   z, .done
    ld   c, a
    ld   a, [$DB4A]         ; wSelectedSongIndex
    ld   b, a
    ld   e, 3
.try:
    inc  b
    ld   a, b
    cp   3
    jr   c, .inRange
    ld   b, 0
.inRange:
    push de
    ld   e, b
    ld   d, $00
    ld   hl, SongFlagBits
    add  hl, de
    pop  de
    ld   a, [hl]
    and  c
    jr   nz, .found
    dec  e
    jr   nz, .try
    jr   .done
.found:
    ld   a, b
    ld   [$DB4A], a
.done:
    pop  hl
    pop  de
    pop  bc
    ret

SongFlagBits:
    db   $04, $02, $01

LoadBindings:
    call $27D0              ; EnableSRAM
    ld   a, [sBindMagic]
    cp   CTL_MAGIC1
    jr   z, .load
    ld   hl, sBindMagic
    ld   a, CTL_MAGIC1
    ldi  [hl], a
    xor  a
    ld   b, EXTRA_COUNT
.clear:
    ldi  [hl], a
    dec  b
    jr   nz, .clear
.load:
    ld   hl, sBind
    ld   de, wBind
    ld   b, EXTRA_COUNT
.copy:
    ldi  a, [hl]
    ld   [de], a
    inc  de
    dec  b
    jr   nz, .copy
    xor  a
    ld   [wP2Raw], a
    ld   [wP2Pressed], a
    ld   [wP2Prev], a
    ld   [w2P], a
    ld   [wBorrowA], a
    ld   [wBorrowB], a
    ld   [wOwnerA], a
    ld   [wOwnerB], a
    ld   [wSelState], a
    ld   [wStatusToggle], a
    inc  a
    ld   [wMltTimer], a
    ld   a, CTL_MAGIC1
    ld   [wCtlInit], a
    ld   a, CTL_MAGIC2
    ld   [wCtlInit2], a
    ret

SaveBindings:
    call $27D0              ; EnableSRAM
    ld   hl, wBind
    ld   de, sBind
    ld   b, EXTRA_COUNT
.copy:
    ldi  a, [hl]
    ld   [de], a
    inc  de
    dec  b
    jr   nz, .copy
    ret

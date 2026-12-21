# Box student interface - design draft (SIMULATION/DESIGN ONLY, no firmware yet)

Display 480x320, no touch, 6 buttons. **Button roles are pending your decision (Option A or B)**; nothing here is final.

## State machine
```
BOOT -> CONTENT_CHECK -> STUDENT_SELECT -> [PIN_ENTRY] -> SUBJECT -> MODULE -> EXERCISE_LIST
  -> QUESTION (image? audio) -> ANSWER_SELECTED -> FEEDBACK (audio) -> next QUESTION | MODULE_SUMMARY -> MODULE
ERROR states: NO_CONTENT, CORRUPT_CONTENT (falls back to previous slot), SD_MISSING
Any state: BACK -> previous state;  long-press BACK on menus -> STUDENT_SELECT
```

## Layout sketch (480x320)
- Header 40 px: student name, subject icon, battery. Footer 36 px: button hints.
- Question area ~150 px (large font, image left/right if present); options 4 rows x ~32 px, selected row highlighted.

## Constraints to settle on the real display
Arabic shaping (firmware vs pre-shaped export), font size legibility, partial-redraw strategy, audio streaming vs SPI bus sharing.

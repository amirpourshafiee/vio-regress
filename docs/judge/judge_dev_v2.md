# Judge (PROMPT_V2) vs human_v1, dev split

n = 85 windows from 11 sequences, 3 repeats, judge label = majority of repeats (1 windows not unanimous).

- kappa 0.376 (95 % CI resampling sequences 0.228 to 0.514)
- raw agreement 0.541; always-the-most-common-human-label baseline 0.376

| source | n | kappa | raw |
|---|---|---|---|
| injected | 27 | 0.394 | 0.593 |
| control | 23 | 0.442 | 0.609 |
| natural | 35 | 0.219 | 0.457 |

| label | human n | judge n | precision | recall |
|---|---|---|---|---|
| motion_blur | 17 | 15 | 0.73 | 0.65 |
| low_texture | 5 | 9 | 0.33 | 0.60 |
| illumination | 28 | 24 | 0.62 | 0.54 |
| handling_event | 2 | 8 | 0.12 | 0.50 |
| no_visual_cause | 32 | 29 | 0.55 | 0.50 |
| unclear | 1 | 0 | 0.00 | 0.00 |

Confusion (rows human, columns judge): motion_blur, low_texture, illumination, handling_event, no_visual_cause, unclear

     11   0   3   0   3   0
      1   3   0   0   1   0
      1   1  15   2   9   0
      0   0   1   1   0   0
      2   5   5   4  16   0
      0   0   0   1   0   0

| sequence | n | agree |
|---|---|---|
| MH_01_easy | 9 | 5 |
| MH_02_easy | 7 | 3 |
| MH_03_medium | 9 | 4 |
| MH_04_difficult | 7 | 6 |
| MH_05_difficult | 7 | 4 |
| V1_01_easy | 8 | 6 |
| V1_02_medium | 3 | 2 |
| V1_03_difficult | 4 | 1 |
| V2_01_easy | 12 | 4 |
| V2_02_medium | 9 | 4 |
| V2_03_difficult | 10 | 7 |

## Unanimous disagreements for reading (not for tuning)

- `03e582781a` human illumination, judge no_visual_cause (conf 0.6): Frames are sharp and well exposed, with rich texture from pipes and machinery throughout. The viewpoint changes smoothly as the drone approaches the pipes, with no visible blur, lighting changes, or abrupt jumps.
- `08dbf677c8` human illumination, judge no_visual_cause (conf 0.6): The frames are sharp and well exposed, with plenty of texture from the pipes and machinery. The view changes smoothly across frames, with no blur, flicker or abrupt jumps.
- `6ee79db776` human motion_blur, judge no_visual_cause (conf 0.6): Frames are sharp and well exposed with plenty of texture (boxes, fan, mattress, floor debris, panels). The view changes smoothly with no visible blur, lighting changes, or abrupt jumps.
- `a68f048374` human no_visual_cause, judge motion_blur (conf 0.6): The last two frames show heavy smearing as the drone approaches the box, with streaked edges and a close, blurry foreground. Earlier frames are sharp and well textured.
- `a914c84146` human illumination, judge no_visual_cause (conf 0.6): Frames are sharp and well exposed, with plenty of texture from pipes, tanks, railings and the background structure. The view changes smoothly as the drone moves, with no visible blur, lighting problems or sudden jumps.
- `d6f09c5098` human motion_blur, judge no_visual_cause (conf 0.583): The frames are sharp and well exposed, with plenty of structural texture such as pipes, machinery and railings. The view changes gradually as the drone moves, with no obvious blur, lighting problem, or sudden handling event.
- `4a251c3e81` human low_texture, judge motion_blur (conf 0.55): The floor texture is smeared with horizontal streaks across all frames, and the background edges look soft. The scene barely changes between frames, which fits a low-parallax view with blur.
- `748b251840` human low_texture, judge no_visual_cause (conf 0.55): Frames are sharp and well exposed, and the wooden wall, floor cable, bin and stand give enough texture to track. The view shifts smoothly across frames, with no blur, lighting changes or abrupt jumps.

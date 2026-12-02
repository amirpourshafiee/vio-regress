# Judge (PROMPT_V1) vs human_v1, dev split

n = 85 windows from 11 sequences, 3 repeats, judge label = majority of repeats (3 windows not unanimous).

- kappa 0.284 (95 % CI resampling sequences 0.153 to 0.417)
- raw agreement 0.459; always-the-most-common-human-label baseline 0.376

| source | n | kappa | raw |
|---|---|---|---|
| injected | 27 | 0.394 | 0.593 |
| control | 23 | 0.343 | 0.522 |
| natural | 35 | 0.079 | 0.314 |

| label | human n | judge n | precision | recall |
|---|---|---|---|---|
| motion_blur | 17 | 15 | 0.73 | 0.65 |
| low_texture | 5 | 15 | 0.20 | 0.60 |
| illumination | 28 | 22 | 0.64 | 0.50 |
| handling_event | 2 | 8 | 0.00 | 0.00 |
| no_visual_cause | 32 | 25 | 0.44 | 0.34 |
| unclear | 1 | 0 | 0.00 | 0.00 |

Confusion (rows human, columns judge): motion_blur, low_texture, illumination, handling_event, no_visual_cause, unclear

     11   0   3   0   3   0
      1   3   0   0   1   0
      1   1  14   2  10   0
      0   2   0   0   0   0
      2   9   5   5  11   0
      0   0   0   1   0   0

| sequence | n | agree |
|---|---|---|
| MH_01_easy | 9 | 4 |
| MH_02_easy | 7 | 3 |
| MH_03_medium | 9 | 4 |
| MH_04_difficult | 7 | 6 |
| MH_05_difficult | 7 | 3 |
| V1_01_easy | 8 | 5 |
| V1_02_medium | 3 | 1 |
| V1_03_difficult | 4 | 1 |
| V2_01_easy | 12 | 3 |
| V2_02_medium | 9 | 3 |
| V2_03_difficult | 10 | 6 |

## Unanimous disagreements for reading (not for tuning)

- `6ee79db776` human motion_blur, judge no_visual_cause (conf 0.6): The frames are sharp and well exposed, with plenty of texture from boxes, a fan, a mattress, floor debris and curtains. The viewpoint changes smoothly, with no visible blur, lighting flicker or handling jumps.
- `a68f048374` human no_visual_cause, judge motion_blur (conf 0.6): The last two frames are heavily smeared and dominated by a close white box, which suggests fast motion. The earlier frames are sharp and well textured.
- `a914c84146` human illumination, judge no_visual_cause (conf 0.6): The frames are sharp, well exposed and richly textured, with pipes, tanks, railings and ceiling lights all visible. The view shifts smoothly from frame to frame, with no obvious blur, lighting problems or sudden jumps.
- `d6f09c5098` human motion_blur, judge no_visual_cause (conf 0.6): The frames are sharp, well exposed and full of texture (pipes, machinery, railings). The view changes smoothly across frames, with no visible blur, blank areas or lighting problems.
- `03e582781a` human illumination, judge no_visual_cause (conf 0.583): Frames are sharp, well exposed and richly textured with machinery and pipes. The view changes smoothly as the drone approaches the pipes, with no visible blur, lighting problems or abrupt handling jumps.
- `08dbf677c8` human illumination, judge no_visual_cause (conf 0.583): The frames are sharp and well exposed, with plenty of texture from pipes and machinery. The view changes smoothly as the drone moves, and I see no blur, blank areas or brightness flicker.
- `748b251840` human low_texture, judge no_visual_cause (conf 0.567): Frames are sharp and evenly exposed. The wooden wall, black cable, bin and stand give plenty of texture, and the view changes smoothly with no streaking or sudden jumps.
- `d64dc6baa8` human handling_event, judge low_texture (conf 0.567): In the last row the frames are filled by a close-up, nearly uniform carpet or floor surface with little trackable structure. Some blur appears in frame 8 and the bottom row, but the lack of texture is the dominant problem.

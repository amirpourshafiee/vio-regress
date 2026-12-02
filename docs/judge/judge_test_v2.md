# Judge (PROMPT_V2) vs human_v1, test split, run once

n = 128 windows from 11 sequences, 3 repeats, judge label = majority of repeats (8 windows not unanimous).

- kappa 0.281 (95 % CI resampling sequences 0.153 to 0.408)
- raw agreement 0.469; always-the-most-common-human-label baseline 0.367

| source | n | kappa | raw |
|---|---|---|---|
| injected | 43 | 0.618 | 0.721 |
| control | 32 | 0.125 | 0.406 |
| natural | 53 | 0.033 | 0.302 |

| label | human n | judge n | precision | recall |
|---|---|---|---|---|
| motion_blur | 26 | 21 | 0.71 | 0.58 |
| low_texture | 7 | 17 | 0.24 | 0.57 |
| illumination | 42 | 28 | 0.57 | 0.38 |
| handling_event | 3 | 11 | 0.00 | 0.00 |
| no_visual_cause | 47 | 51 | 0.49 | 0.53 |
| unclear | 3 | 0 | 0.00 | 0.00 |

Confusion (rows human, columns judge): motion_blur, low_texture, illumination, handling_event, no_visual_cause, unclear

     15   1   4   3   3   0
      1   4   1   0   1   0
      4   3  16   2  17   0
      0   0   0   0   3   0
      1   9   7   5  25   0
      0   0   0   1   2   0

| sequence | n | agree |
|---|---|---|
| MH_01_easy | 13 | 7 |
| MH_02_easy | 15 | 4 |
| MH_03_medium | 13 | 5 |
| MH_04_difficult | 6 | 2 |
| MH_05_difficult | 11 | 7 |
| V1_01_easy | 14 | 9 |
| V1_02_medium | 10 | 2 |
| V1_03_difficult | 12 | 5 |
| V2_01_easy | 10 | 8 |
| V2_02_medium | 13 | 8 |
| V2_03_difficult | 11 | 3 |

## Unanimous disagreements for reading (not for tuning)

- `0895b79ca1` human handling_event, judge no_visual_cause (conf 0.6): Frames are sharp and well exposed, with a textured carpet in the foreground and visible background structures (stairs, vent, door). The view is nearly identical across all frames, with no blur, lighting change or sudden view shift.
- `0b44c11617` human motion_blur, judge no_visual_cause (conf 0.6): The frames are sharp, well exposed, and full of texture (pipes, railings, machinery). The view changes smoothly from frame to frame with no blur, lighting flicker, or sudden jumps.
- `200e6fbeba` human illumination, judge motion_blur (conf 0.6): Later frames (bottom row) show streaked, smeared edges on the tank and building, and the view shifts and rotates quickly between frames. Overall the image is soft with directional blur.
- `378a8a5566` human illumination, judge no_visual_cause (conf 0.6): The frames are sharp, well exposed and richly textured with industrial structures, and the view changes smoothly as a tank comes into frame. There is no visible blur, lighting problem, or abrupt handling event.
- `437705e7a5` human illumination, judge no_visual_cause (conf 0.6): The frames are sharp and well exposed, and the industrial scene with pipes, machinery and railings has plenty of texture to track. The view changes smoothly across frames, with no obvious blur, lighting problems or sudden jumps.
- `6f0359e633` human motion_blur, judge illumination (conf 0.6): The bright windows are strongly overexposed and washed out in nearly every frame, while the rest of the scene is dark and crushed. This leaves large regions with little usable contrast for tracking.
- `8738ef7f64` human illumination, judge no_visual_cause (conf 0.583): Frames are sharp and well exposed, with plenty of texture from tanks, pipes and railings. The view shifts steadily across the sequence, with no blur, lighting problems or sudden jumps.
- `df430faf0e` human low_texture, judge no_visual_cause (conf 0.567): Frames are sharp and reasonably exposed, with a textured wood-panel wall, a mattress, and other objects visible throughout. The view changes smoothly as the drone moves, with no blur, flicker, or abrupt jumps.

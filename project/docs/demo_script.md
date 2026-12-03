# Live demo run-sheet (about 4 minutes, slide 13)

The demo is an interactive app, `ar_viewer/demo_app.py`. It opens on a menu; number keys switch scenarios.

```powershell
.venv-win\Scripts\python ar_viewer\demo_app.py
# with the phone as a live camera (IP Webcam app on the S23, same Wi-Fi, 640x480)
.venv-win\Scripts\python ar_viewer\demo_app.py --phone http://<phone-ip>:8080/video
# fallback without Wi-Fi: a clip recorded on the phone beforehand (phone held still on a stand)
.venv-win\Scripts\python ar_viewer\demo_app.py --phone C:\path\to\s23_clip.mp4
```

Before the talk: plug the laptop in, close other programs, start the app once and press 3, 4, 5 (and 6) so the
recorded scenarios are loaded, then press M for the menu.

| Key | Scenario | What happens | What to say |
|-----|----------|--------------|-------------|
| 2 | **LIVE fast rotation** | Both trackers start now in WSL (about 6 s). At about 35 s (frame ~160) the camera spins: the baseline usually loses tracking and aborts with the real OpenCV error; ours holds and recovers. | "Both systems are running right now on this laptop's CPU. The left one is the original code. Watch frame 160." |
| 1 | **LIVE carried box** | About 45 s in (frames 240-290) a person carries a box past the camera. The baseline may follow the box and the object slides away, or crash; ours keeps the object in place. | "The original detector masks only people, so the box is tracked as background." |
| 4 / 3 | Recorded runs | The same scenes from evaluation run_1, with the pose error against ground truth printed live (baseline 34.7 cm vs ours 3 cm on the box). | Use these if a live run happens to behave well: "Live runs vary, as in our 5-run evaluation; this is the recorded run." |
| 5 | AR rendering | O / L / S toggle occlusion, lighting, shadow while it plays. | "Without occlusion the object floats on top of the person." |
| 6 | Phone camera (S23) | Live phone stream; walk in front of the object. V shows the depth map. | "No depth sensor on the phone: depth comes from Depth Anything on the laptop GPU, about 10 fps. The camera must stay still; tracking on estimated depth is future work." |

Keys: M menu, SPACE pause, `,` `.` step (recorded), R restart (also restarts a live run), J jump absorber, Q quit.
Phone mode: click to place the object, `+` `-` distance, `[` `]` camera tilt, C recalibrate (step out of view first).

Facts to keep straight when asked:
- Live runs are not deterministic (the detector runs in its own thread). In the evaluation the baseline aborted in
  4 of 5 `walking_rpy` runs and failed in 3 of 5 carried-box runs; ours crashed in 2 of 65 runs overall. If our
  system crashes on stage, say so: it is the remaining crash type in the report (§8.1). Press R to run again.
- In live mode the trackers run at about 6 frames per second because the images are read from the Windows disk
  through WSL; the same setting was used for all evaluation runs.
- Recorded scenarios use run_1 of each system (a fixed choice, not the best run).

## Phone setup (S23)

1. Install **IP Webcam** (Play Store). Settings: Video resolution 640x480. Start server; note the URL it shows.
2. Laptop and phone on the same Wi-Fi (or the laptop joins the phone's hotspot).
3. Check the stream in a browser first: `http://<phone-ip>:8080`.
4. Put the phone on a stand at about hip height, looking slightly down at a free floor area 1.5-2.5 m away.

## Fallback

If the app fails to start, play the pre-rendered videos in `results/demo/` (made by `eval/make_demo.py`).

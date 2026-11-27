#!/usr/bin/env bash
# Final evaluation of the improved system (all switches on) on all 13 sequences x 5 runs.
# Resumable. Launch detached from Windows so it survives the terminal/session that started it:
#   Start-Process -WindowStyle Hidden wsl.exe -ArgumentList '-d Ubuntu-22.04 -u cv -- bash "<project>/scripts/run_final_batch.sh" improved_v3_2'
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
SYS=${1:-improved_v3_2}
mkdir -p "$PROJ/results/$SYS"
export NGD=/home/cv/ngd/NGD-SLAM-improved NGD_EXPAND=1 NGD_LOST_LOCAL=1 NGD_LOST_HOLD=1
{
  echo "started $(date '+%F %T') build $(cd $NGD && git describe --tags --always)"
  bash "$PROJ/scripts/run_all_baseline.sh" 5 "$SYS"
  echo "finished $(date '+%F %T')"
} >> "$PROJ/results/$SYS/batch.log" 2>&1

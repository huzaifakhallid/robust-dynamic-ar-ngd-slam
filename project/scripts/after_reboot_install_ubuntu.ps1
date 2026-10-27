# Run AFTER rebooting. Installs Ubuntu 22.04 into WSL2 without the interactive user prompt.
wsl --update
wsl --install -d Ubuntu-22.04 --no-launch
ubuntu2204.exe install --root
wsl -l -v

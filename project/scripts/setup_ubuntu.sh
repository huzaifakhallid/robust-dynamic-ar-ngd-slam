#!/usr/bin/env bash
# Builds the NGD-SLAM baseline inside WSL2 Ubuntu 22.04.
# Run as root:  wsl -d Ubuntu-22.04 -u root bash /mnt/c/.../project/scripts/setup_ubuntu.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
LOG=/root/setup_ngd.log
exec > >(tee -a "$LOG") 2>&1

USER_NAME=cv
WORK=/home/$USER_NAME/ngd
NPROC=4   # WSL has ~7 GB RAM; more parallel jobs can run out of memory compiling ORB-SLAM

echo "== [1/5] System packages =="
apt-get update
apt-get install -y build-essential cmake git wget unzip pkg-config \
  libeigen3-dev libopencv-dev libboost-serialization-dev libssl-dev \
  libglew-dev libepoxy-dev libgl1-mesa-dev libwayland-dev libxkbcommon-dev wayland-protocols \
  python3 python3-pip python3-numpy python3-dev \
  python2.7-dev libpython2.7-dev || \
apt-get install -y build-essential cmake git wget unzip pkg-config \
  libeigen3-dev libopencv-dev libboost-serialization-dev libssl-dev \
  libglew-dev libepoxy-dev libgl1-mesa-dev libwayland-dev libxkbcommon-dev wayland-protocols \
  python3 python3-pip python3-numpy python3-dev
pkg-config --modversion opencv4 || true

echo "== [2/5] Normal user =="
if ! id "$USER_NAME" >/dev/null 2>&1; then
  useradd -m -s /bin/bash "$USER_NAME"
  echo "$USER_NAME:$USER_NAME" | chpasswd
  usermod -aG sudo "$USER_NAME"
fi
printf "[user]\ndefault=%s\n" "$USER_NAME" > /etc/wsl.conf
mkdir -p "$WORK"

echo "== [3/5] Pangolin v0.8 =="
if [ ! -f /usr/local/lib/libpango_core.so ]; then
  cd /tmp && rm -rf Pangolin
  git clone --depth 1 --branch v0.8 https://github.com/stevenlovegrove/Pangolin.git
  cd Pangolin && mkdir -p build && cd build
  cmake .. -DCMAKE_BUILD_TYPE=Release -DBUILD_EXAMPLES=OFF -DBUILD_TESTS=OFF -DBUILD_PANGOLIN_PYTHON=OFF
  make -j"$NPROC" && make install && ldconfig
fi

echo "== [4/5] NGD-SLAM =="
cd "$WORK"
[ -d NGD-SLAM ] || git clone https://github.com/yuhaozhang7/NGD-SLAM.git NGD-SLAM
cd NGD-SLAM
git rev-parse HEAD > "$WORK/NGD-SLAM.commit"
chmod +x build.sh
# Limit parallel jobs to avoid running out of RAM in WSL
sed -i "s/make -j[0-9]*/make -j$NPROC/g; s/make -j$/make -j$NPROC/g" build.sh || true
./build.sh

echo "== [5/5] Python eval tools =="
pip3 install --no-cache-dir evo numpy scipy matplotlib

chown -R "$USER_NAME:$USER_NAME" "/home/$USER_NAME"
ls -la "$WORK/NGD-SLAM/Examples/RGB-D/" | head
echo "SETUP_DONE"

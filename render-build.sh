#!/usr/bin/env bash
set -o errexit

# Writable directories for cargo/rustup
export CARGO_HOME=$HOME/.cargo
export RUSTUP_HOME=$HOME/.rustup
export PATH="$CARGO_HOME/bin:$PATH"

# Install Rust
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
rustup default stable

# Upgrade pip and install Python deps
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
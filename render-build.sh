#!/usr/bin/env bash
set -o errexit

# Set cargo paths so Rust can install in a writable directory
export CARGO_HOME=$HOME/.cargo
export RUSTUP_HOME=$HOME/.rustup

# Install Rust and Cargo
apt-get update && apt-get install -y cargo rustc

# Install maturin and your Python dependencies
pip install maturin
pip install -r requirements.txt

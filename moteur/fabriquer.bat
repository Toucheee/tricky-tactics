@echo off
rem Double-clic : fabrique le moteur rapide pour le PC, puis sa version pour le navigateur (static/ia/moteur.wasm).
rem Il faut Rust (https://rustup.rs), et une fois : rustup target add wasm32-unknown-unknown
cd /d "%~dp0"
cargo build --release || goto fin
cargo build --release --lib --target wasm32-unknown-unknown || goto fin
copy /y target\wasm32-unknown-unknown\release\moteur.wasm ..\static\ia\moteur.wasm
:fin
pause

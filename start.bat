@echo off
rem Mo trong cua so console rieng (khong phai tab Windows Terminal) de nut terminate dong duoc ca cua so nay
start "" conhost.exe powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"

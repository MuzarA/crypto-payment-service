@echo off
title Selenium tests
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows_demo.ps1" tests

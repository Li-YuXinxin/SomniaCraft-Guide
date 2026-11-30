
@echo off
chcp 65001 >nul
title SomniaCraft - 生成网页并上传 GitHub

cd /d "%~dp0"

echo ==========================================
echo       SomniaCraft 网页构建与 GitHub 上传
echo ==========================================
echo.

echo [1/3] 正在生成网页……
"D:\xiazai\Python313\python.exe" build.py

if errorlevel 1 (
    echo.
    echo [错误] 网页生成失败，已停止上传！
    pause
    exit /b 1
)

echo.
echo [2/3] 正在检查 Git 文件变更……
git status --short

echo.
echo [3/3] 正在上传到 GitHub……

git add .

git diff --cached --quiet
if not errorlevel 1 (
    echo.
    echo 没有新的内容需要上传。
    pause
    exit /b 0
)

git commit -m "更新 SomniaCraft 使用指南"

if errorlevel 1 (
    echo.
    echo [错误] Git 提交失败！
    pause
    exit /b 1
)

git push origin main

if errorlevel 1 (
    echo.
    echo [错误] 上传失败，请检查网络或 GitHub 登录状态。
    pause
    exit /b 1
)

echo.
echo ==========================================
echo          网页生成并上传成功！
echo ==========================================
echo.
echo GitHub Pages 网站：
echo https://li-yuxinxin.github.io/SomniaCraft-Guide/
echo.
pause

@echo off
echo Adding files...
git add .
echo Committing...
set /p commit_msg="Enter commit message (default 'Auto update'): "
if "%commit_msg%"=="" set commit_msg="Auto update"
git commit -m "%commit_msg%"
echo Pushing...
git push
echo Done.
pause
